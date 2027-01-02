#!/usr/bin/env python3
"""GitCode 仓库作跨机消息转发池（T0r66）。

双向桥：
  export  — 把 autoplan.db 全部任务导出为 pool.json 提交到 GitCode 仓库
  import  — 拉取仓库上 remote-inbox/*.json 的回执/新任务并入池（幂等 upsert）
  --watch — 每 5 分钟 pull→import→export→push，并同时同步 msg/ 目录（T0r70）：
            pull 远端消息 → 落盘本地 .fist-mbt/msg/inbox/（mcp-watcher 的 fs watch 责任区）
            → 本地 processed/.failed 回执 scoped 提交并 push（跨机闭环）

配置一律来自环境变量，不硬编码：
  GITCODE_REPO   仓库地址（https://gitcode.com/<owner>/<repo>.git，或本地路径便于测试）
  GITCODE_TOKEN  可选；https 远程时自动注入 oauth2 凭据
  FIST_DB_PATH   可选；autoplan.db 路径（默认 .Fist-Mbt/data/autoplan.db）

remote-inbox 文件格式（二者其一）：
  回执/提交：{"action":"submit","task_id":"T0r66","deliverable":"...","completed_by":"..."}
  新任务：   {"id":"Txxx","description":"...","ns":"autoplan", ...}（缺省字段用池默认补齐）
  新任务带 status 也可以直接更新既有任务：{"id":"Txxx","status":"已完成",...}
"""
import argparse
import json
import os
import shutil
import subprocess
import sqlite3
import sys
import time
from datetime import datetime, timezone
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WORKDIR = os.path.join(".fist-mbt", "tmp", "git_pool_bridge")
INBOX_DIR = "remote-inbox"
POOL_FILE = "pool.json"
KNOWN_FLAGS = ("--watch", "--once", "--db", "--interval", "--workdir")

# T0r70：消息池分区（设计真源 fist-mbt/plan/draft/2026-11-24-msg-loop-closed.md）
MSG_DIR = os.path.join(".fist-mbt", "msg")
MSG_SUBDIRS = ("inbox", "processed", ".failed")
MSG_POOL_REPO_DEFAULT = "https://gitcode.com/VictorTop/fist-msg-pool.git"
WORKDIR_MSG = os.path.join(".fist-mbt", "tmp", "git_msg_bridge")


def die(msg, rc=1):
    print("[FATAL] %s" % msg, file=sys.stderr)
    sys.exit(rc)


def sh(args, cwd=None):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("%s failed rc=%d: %s" % (" ".join(args), r.returncode, r.stderr.strip()))
    return r.stdout


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def db_path():
    p = os.environ.get("FIST_DB_PATH") or os.path.join(".Fist-Mbt", "data", "autoplan.db")
    if not os.path.exists(p):
        die("数据库不存在: %s（用 FIST_DB_PATH 指定）" % p)
    return p


def repo_url():
    repo = os.environ.get("GITCODE_REPO")
    if not repo:
        die("环境变量 GITCODE_REPO 未设置（仓库地址不硬编码）")
    return repo


def remote_with_auth(url):
    token = os.environ.get("GITCODE_TOKEN")
    if token and url.startswith("https://") and "@" not in url:
        return url.replace("https://", "https://oauth2:%s@" % token, 1)
    return url


def ensure_clone(workdir, url=None):
    """保证 workdir 是指定仓库的工作克隆，返回 (repo, url)。"""
    url = url or repo_url()
    if not os.path.isdir(workdir):
        sh(["git", "clone", remote_with_auth(url), workdir])
    else:
        sh(["git", "fetch", "origin"], cwd=workdir)
        # 空仓库 clone 后 origin/HEAD 未设；set-head 探测默认分支，失败（空仓）则跳过 reset
        if subprocess.run(["git", "remote", "set-head", "origin", "--auto"],
                          cwd=workdir, capture_output=True).returncode == 0:
            r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "origin/HEAD"],
                               cwd=workdir, capture_output=True)
            if r.returncode == 0:
                sh(["git", "reset", "--hard", "origin/HEAD"], cwd=workdir)
    sh(["git", "config", "user.name", "fist-pool-bridge"], cwd=workdir)
    sh(["git", "config", "user.email", "fist-pool-bridge@local"], cwd=workdir)
    return workdir, url


def git_push(workdir):
    sh(["git", "push", "origin", "HEAD"], cwd=workdir)


# ---- T0r70：msg/ 目录同步（pull→落盘→watcher 触发→push 回执） ----

def msg_mode():
    """git 项目=本仓 .fist-mbt/msg/；非 git 项目=伴生仓分项目区。"""
    m = os.environ.get("FIST_MSG_MODE")
    if m in ("git", "external"):
        return m
    return "git" if os.path.isdir(".git") else "external"


def msg_project():
    return os.environ.get("FIST_MSG_PROJECT") or os.path.basename(os.path.abspath(os.getcwd()))


def ensure_msg_dirs():
    for d in MSG_SUBDIRS:
        os.makedirs(os.path.join(MSG_DIR, d), exist_ok=True)


def msg_land(name, content):
    """落盘一条消息（不覆盖已有文件；已归档 processed/.failed 的不再重投）。"""
    dst = os.path.join(MSG_DIR, "inbox", name)
    if os.path.exists(dst):
        return False
    if os.path.exists(os.path.join(MSG_DIR, "processed", name)) \
            or os.path.exists(os.path.join(MSG_DIR, ".failed", name)):
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    return True


def msg_pull_git():
    """git 项目：远端 .fist-mbt/msg/inbox 的新消息落到本地工作树，供 mcp-watcher 触发。"""
    ensure_msg_dirs()
    r = subprocess.run(["git", "fetch", "origin"], capture_output=True, text=True)
    if r.returncode != 0:
        print("[msg] git fetch failed: %s" % r.stderr.strip(), file=sys.stderr)
        return []
    ref_r = subprocess.run(["git", "rev-parse", "--verify", "origin/HEAD"], capture_output=True, text=True)
    if ref_r.returncode != 0:
        print("[msg] no origin/HEAD (空仓?), skip pull")
        return []
    ref = ref_r.stdout.strip()
    ls = sh(["git", "ls-tree", "-r", "--name-only", ref, "--", MSG_DIR])
    inbox_prefix = MSG_DIR.replace("\\", "/") + "/inbox/"
    landed = 0
    for path in ls.splitlines():
        path = path.strip().replace("\\", "/")
        if not path.startswith(inbox_prefix) or not path.endswith(".json"):
            continue
        name = os.path.basename(path)
        content = sh(["git", "show", "%s:%s" % (ref, path)])
        if msg_land(name, content):
            landed += 1
    return landed


def msg_push_git():
    """git 项目：processed/.failed 回执（含 inbox 归档移动的删除面）push 回远端。

    用临时 index 基于 origin/HEAD 构造「仅含 msg 目录现状」的 commit 直接推远端分支：
    不动本地分支、不发布仓内 WIP、对远端永远 fast-forward（远端竞态被拒则下轮重试）。
    """
    ensure_msg_dirs()
    r = subprocess.run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("[msg] no origin/HEAD (空仓?), skip push")
        return False
    branch = r.stdout.strip().split("/", 1)[-1]  # "origin/main" -> "main"
    base = subprocess.run(["git", "rev-parse", "origin/HEAD"], capture_output=True, text=True).stdout.strip()
    idx = os.path.join(".fist-mbt", "tmp", "git_msg_bridge", "msg_index")
    os.makedirs(os.path.dirname(idx), exist_ok=True)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    if subprocess.run(["git", "read-tree", base], env=env, capture_output=True).returncode != 0:
        raise RuntimeError("read-tree %s failed" % base)
    subprocess.run(["git", "add", "-f", "-A", "--", MSG_DIR], env=env, capture_output=True)
    tree = subprocess.run(["git", "write-tree"], env=env, capture_output=True, text=True)
    if tree.returncode != 0:
        raise RuntimeError("write-tree failed: %s" % tree.stderr)
    tree = tree.stdout.strip()
    if tree == subprocess.run(["git", "rev-parse", "%s^{tree}" % base],
                              capture_output=True, text=True).stdout.strip():
        return False  # msg 目录无差异，无回执要发
    sha = sh(["git", "commit-tree", tree, "-p", base, "-m", "msg sync %s" % now_iso()]).strip()
    sh(["git", "push", "origin", "%s:refs/heads/%s" % (sha, branch)])
    return True


def msg_sync_external(workdir):
    """非 git 项目：伴生仓 <项目名>/{inbox,processed}/ 分项目区同步。"""
    ensure_msg_dirs()
    url = os.environ.get("FIST_MSG_POOL_REPO") or MSG_POOL_REPO_DEFAULT
    repo, _ = ensure_clone(workdir, url)
    zone = msg_project()
    landed = 0
    remote_inbox = os.path.join(repo, zone, "inbox")
    if os.path.isdir(remote_inbox):
        for name in sorted(os.listdir(remote_inbox)):
            if not name.endswith(".json"):
                continue
            with open(os.path.join(remote_inbox, name), encoding="utf-8") as f:
                if msg_land(name, f.read()):
                    landed += 1
    pushed = False
    local_processed = os.path.join(MSG_DIR, "processed")
    if os.path.isdir(local_processed):
        remote_processed = os.path.join(repo, zone, "processed")
        os.makedirs(remote_processed, exist_ok=True)
        for name in sorted(os.listdir(local_processed)):
            if not name.endswith(".json"):
                continue
            shutil.copyfile(os.path.join(local_processed, name), os.path.join(remote_processed, name))
            subprocess.run(["git", "add", os.path.join(zone, "processed")], cwd=repo, capture_output=True)
            pushed = True
    if pushed:
        sh(["git", "commit", "-m", "msg receipts %s %s" % (zone, now_iso())], cwd=repo)
        git_push(repo)
    return landed, pushed


def cmd_msg_sync(workdir):
    mode = msg_mode()
    try:
        if mode == "git":
            landed = msg_pull_git()
            pushed = msg_push_git()
            print("[msg] mode=git landed=%s receipts_pushed=%s" % (landed, pushed))
        else:
            landed, pushed = msg_sync_external(workdir)
            print("[msg] mode=external landed=%s receipts_pushed=%s" % (landed, pushed))
    except Exception as e:
        print("[msg] error: %s" % e, file=sys.stderr)


def cmd_export(db, workdir):
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY id")]
    conn.close()
    repo, _ = ensure_clone(workdir)
    os.makedirs(os.path.join(repo, INBOX_DIR), exist_ok=True)
    with open(os.path.join(repo, POOL_FILE), "w", encoding="utf-8") as f:
        json.dump({"exported_at": now_iso(), "source": db, "tasks": rows}, f, ensure_ascii=False, indent=1)
    sh(["git", "add", POOL_FILE], cwd=repo)
    if sh(["git", "status", "--porcelain"], cwd=repo).strip():
        sh(["git", "commit", "-m", "pool export %s" % now_iso()], cwd=repo)
        git_push(repo)
        print("[export] %d tasks -> %s (pushed)" % (len(rows), POOL_FILE))
    else:
        print("[export] %d tasks, no change" % len(rows))


def upsert_task(conn, t):
    """幂等 upsert：按 id 插入或更新。"""
    cur = conn.execute("SELECT id FROM tasks WHERE id=?", (t["id"],))
    if cur.fetchone():
        sets = ", ".join("%s=?" % k for k in t if k != "id")
        if not sets:
            return False
        conn.execute("UPDATE tasks SET %s, updated_at=? WHERE id=?" % sets,
                     [v for k, v in t.items() if k != "id"] + [now_iso(), t["id"]])
        return True
    cols = list(t.keys()) + ["created_at", "updated_at"]
    vals = list(t.values()) + [now_iso(), now_iso()]
    conn.execute("INSERT INTO tasks (%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))), vals)
    return True


DEFAULT_TASK = {"ns": "autoplan", "status": "待领取", "priority": "P2", "depth": 0,
                "level": 0, "split_n": 0, "importance": "normal", "cleanup_mode": "",
                "created_by": "git-pool-bridge"}


def apply_inbox_file(conn, path, stats):
    with open(path, encoding="utf-8") as f:
        item = json.load(f)
    if not isinstance(item, dict):
        raise ValueError("not an object")
    if item.get("action") == "submit":
        tid = item.get("task_id") or item.get("id")
        if not tid:
            raise ValueError("submit missing task_id")
        payload = {"status": "已完成", "deliverable": item.get("deliverable", "")}
        if item.get("completed_by"):
            payload["completed_by"] = item["completed_by"]
        payload["id"] = tid
        upsert_task(conn, payload)
        stats["submits"].append(tid)
    elif item.get("id"):
        t = dict(item)
        for k, v in DEFAULT_TASK.items():
            t.setdefault(k, v)
        upsert_task(conn, t)
        stats["tasks"].append(t["id"])
    else:
        raise ValueError("neither submit nor task object")


def cmd_import(db, workdir):
    repo, _ = ensure_clone(workdir)
    inbox = os.path.join(repo, INBOX_DIR)
    if not os.path.isdir(inbox):
        print("[import] no %s in repo, nothing to do" % INBOX_DIR)
        return
    conn = sqlite3.connect(db)
    stats = {"submits": [], "tasks": [], "bad": []}
    for name in sorted(os.listdir(inbox)):
        if not name.endswith(".json"):
            continue
        try:
            apply_inbox_file(conn, os.path.join(inbox, name), stats)
        except Exception as e:
            stats["bad"].append((name, str(e)))
    conn.commit()
    conn.close()
    print("[import] submits=%s new/updated=%s bad=%s" % (stats["submits"], stats["tasks"], stats["bad"]))


def cmd_watch(db, workdir, interval):
    while True:
        try:
            cmd_import(db, workdir)
            cmd_export(db, workdir)
            cmd_msg_sync(WORKDIR_MSG)
        except Exception as e:
            print("[watch] error: %s" % e, file=sys.stderr)
        time.sleep(interval)


def selftest():
    """合成自证：纯函数面（不碰网络/GitCode）。变异对照：KNOWN_FLAGS 完整性。"""
    ok = True
    # 1) db_path 默认构造：非空且指向 .db 库文件（FIST_DB_PATH 覆盖或 autoplan.db 默认）
    dp = db_path()
    if not (dp and dp.endswith(".db")):
        print("SELFTEST FAIL: db_path 应返回非空 .db 路径，实得 %r" % dp)
        ok = False
    # 2) die 对合成违例返回 rc=2（SystemExit）
    try:
        die("合成违例", 2)
        print("SELFTEST FAIL: die 未退出")
        ok = False
    except SystemExit as e:
        if e.code != 2:
            print("SELFTEST FAIL: die rc 应为 2，实得 %r" % (e.code,))
            ok = False
    # 3) now_iso 产出 ISO 形态（含 T 与 Z）
    ts = now_iso()
    if not ("T" in ts and ts.endswith("Z")):
        print("SELFTEST FAIL: now_iso 格式异常 %r" % ts)
        ok = False
    # 4) 变异对照：KNOWN_FLAGS 五个合法旗标齐备（缺一则 main 过滤会拒合法调用）
    for flag in ("--watch", "--once", "--db", "--interval", "--workdir"):
        if flag not in KNOWN_FLAGS:
            print("SELFTEST FAIL: KNOWN_FLAGS 缺 %s" % flag)
            ok = False
    print("SELFTEST OK" if ok else "SELFTEST FAIL")
    return 0 if ok else 1


def main(argv):
    # 电池执行面入口（run_guards case(--selftest)）——必须在未知参数过滤前截获
    # （--selftest 不在 KNOWN_FLAGS 里，走过滤会被 die 拒）
    if "--selftest" in argv:
        return selftest()
    for a in argv:
        if a.startswith("-") and a not in KNOWN_FLAGS and not a.startswith("--db=") \
                and not a.startswith("--interval=") and not a.startswith("--workdir="):
            die("未知参数 %s —— 已知：%s" % (a, " / ".join(KNOWN_FLAGS)), 2)
    ap = argparse.ArgumentParser()
    ap.add_argument("--watch", action="store_true", help="循环模式：每 interval 秒 import→export")
    ap.add_argument("--once", action="store_true", help="单轮 import→export")
    ap.add_argument("--db")
    ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--workdir")
    args, _ = ap.parse_known_args(argv)
    db = args.db or db_path()
    workdir = args.workdir or WORKDIR
    if args.watch:
        cmd_watch(db, workdir, args.interval)
        return 0
    if args.once:
        cmd_import(db, workdir)
        cmd_export(db, workdir)
        cmd_msg_sync(WORKDIR_MSG)
        return 0
    # 无旗标：默认单轮 import→export→msg 同步（与 --once 相同）
    cmd_import(db, workdir)
    cmd_export(db, workdir)
    cmd_msg_sync(WORKDIR_MSG)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
