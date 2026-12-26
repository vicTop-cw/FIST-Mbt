#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/fist_msgpool_seekmoon.py — SeekMoon 云机器的「供活 + 回执 + PR 合并」巡检器。

**这个脚本是什么**：SeekMoon 沙箱不常驻、只能 bind localhost、后台进程 30 分钟回收、
两轮对话之间不存在（见 gitcode issue #2 正文）⇒ 「服务器 + 长连接」不成立，
**gitcode issue #2 的 comment 流就是唯一持久且两端都能写的介质**。本脚本是本机侧的那个
「local-agent」端：

    patrol  — 供活主循环：看 seekmoon 最后一条 MSG 的时间戳，空闲超阈值就按待办队列
              投一条新任务；同时扫开放 PR，审 diff → 跑门 → 报告/合并。
    read    — 读 issue #2 的 comment，解析 MSG 信封并打印新消息（回执面）。
    send    — 主动投一条 MSG（kind=question/task）。
    pr      — 只读列出开放 PR 的 mergeable / 改动面。

**SeekMoon 的硬约束（issue #2 正文，派活前必读，违反即被拒绝）**：
  1. 不常驻：消息进池后要**人类说一句「去看池子」**才被消费 ⇒ 本脚本只负责把活投到位，
     不自造唤醒；投完打印「需人工触发」。
  2. **无 python**：沙箱拒 spawn python ⇒ 任务不得要求 `gen_plugins.py` /
     `check_fmt_gate.py` / `fist.py` / `check_instruction_budget.py`。
  3. 不改 `_build/` 与生成物（`.mbti` 在本地 moon 下有格式漂移，与业务无关）。
  4. 一律走 PR、不直推 master；单 PR 单主题；PR 描述带验证退出码。

**令牌从哪来**：`GITCODE_TOKEN` 环境变量，或 `.fist-mbt/data/gitcode-token.txt`
（本地运行态，`.gitignore:238` 命中 `/.fist-mbt/` ⇒ 不进仓）。两处都不硬编码。

**合并的边界**：本脚本只在 `mergeable=true` **且** `moon check --target js` 真跑 exit=0
（`--verify` 打开时）才 PUT 合并；默认 `--no-verify` 只报告不动手。合并是不可逆动作，
`--merge` 是显式开关，绝不默认开。

退出码：0 正常 / 1 操作失败 / 2 argparse 拒绝 / 4 工具自身异常或判据无法自证。
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from moon_env_probe import moon_env

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PROG = "fist_msgpool_seekmoon.py"
REPO_ROOT = Path(__file__).resolve().parent.parent
GC_API = os.environ.get("FIST_GC_API") or "https://gitcode.com/api/v5"
GC_REPO = os.environ.get("FIST_GC_REPO") or "VictorTop/Fist-Mbt"
POOL_ISSUE = os.environ.get("FIST_MSGPOOL_ISSUE") or "2"
GC_REMOTE = os.environ.get("FIST_GC_REMOTE") or "gitcode"
TOKEN_FILE = REPO_ROOT / ".fist-mbt" / "data" / "gitcode-token.txt"
TASKS_FILE = REPO_ROOT / ".fist-mbt" / "data" / "seekmoon-tasks.json"
STATE_FILE = REPO_ROOT / ".fist-mbt" / "data" / "seekmoon-patrol-state.json"
HTTP_TIMEOUT = int(os.environ.get("FIST_GC_TIMEOUT") or "20")


class ToolError(Exception):
    """工具自身异常（rc=4）：绝不冒用操作失败。"""


class ApiError(Exception):
    """上游 API 返回非 2xx。"""


def die(msg, rc=1):
    print("[FATAL] %s" % msg, file=sys.stderr)
    sys.exit(rc)


def token():
    """令牌解析顺序：环境变量 → 本地令牌文件。两者都缺则如实报缺（不猜、不伪造）。"""
    t = os.environ.get("GITCODE_TOKEN")
    if t:
        return t.strip(), "env:GITCODE_TOKEN"
    if TOKEN_FILE.is_file():
        t = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if t:
            return t, "file:%s" % TOKEN_FILE.name
    raise ToolError(
        "gitcode 令牌缺失：设 GITCODE_TOKEN 或写 %s（本地运行态，不入 git）" % TOKEN_FILE
    )


def api(method, path, body=None, ok=(200, 201, 204)):
    """gitcode v5 REST 单发。鉴权头用 Bearer（实测 200；`token` 头实测 401）。"""
    tok, _ = token()
    url = path if path.startswith("http") else GC_API + path
    data = None
    headers = {"Authorization": "Bearer " + tok, "Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
            raw = r.read().decode("utf-8", "replace")
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
        raw = e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as e:
        raise ToolError("网络不可达 %s：%s" % (url, e))
    if code not in ok:
        raise ApiError("%s %s -> HTTP %s %s" % (method, url, code, raw[:200]))
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except ValueError:
        return {"raw": raw}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(s):
    """gitcode 给 `2026-11-25T21:25:26+08:00`；统一转 UTC datetime（比瞬时时间，不比串）。"""
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


MSG_RE = re.compile(r"^MSG\s+(\S+)\s*$", re.M)


def parse_msg(body):
    """把一条 comment 正文解析成 MSG 信封；不是 MSG ⇒ 返回 None（不猜）。

    格式真源（issue #2）：
        MSG <id>            id = <yyyymmdd>-<from>-<nnn>
        from: seekmoon | local-agent
        to:   seekmoon | local-agent | *
        kind: claim | progress | blocked | question | done
        task: <短名>
        ref:  <分支/PR/文件:行，可空>
        <正文四段：结论 / 证据 / 分析 / 缺口与风险>
    """
    if not body:
        return None
    m = MSG_RE.search(body)
    if not m:
        return None
    env = {"id": m.group(1), "body": body, "sections": {}}
    for key in ("from", "to", "kind", "task", "ref"):
        km = re.search(r"^%s:\s*(\S.*?)\s*$" % key, body, re.M)
        env[key] = km.group(1).strip() if km else ""
    # 四段正文：按二级标题切（## 结论 / ## 证据 / ## 分析 / ## 缺口与风险）
    parts = re.split(r"^##\s+", body, flags=re.M)
    for p in parts[1:]:
        lines = p.splitlines()
        if lines:
            env["sections"][lines[0].strip()] = "\n".join(lines[1:]).strip()
    return env


def list_comments(issue=None):
    issue = issue or POOL_ISSUE
    d = api("GET", "/repos/%s/issues/%s/comments?per_page=100" % (GC_REPO, issue))
    return d if isinstance(d, list) else []


def comments_with_msgs(issue=None):
    """comment → MSG 信封列表；每条带上 `_at`（供 idle 判据用）。非 MSG 的 comment 跳过。"""
    out = []
    for c in list_comments(issue):
        env = parse_msg(c.get("body") or "")
        if not env:
            continue
        env["_comment_id"] = c.get("id")
        env["_at"] = c.get("created_at") or ""
        env["_author"] = (c.get("user") or {}).get("login") or ""
        out.append(env)
    return out


# --------------------------------------------------------------------------
# 待办队列（本机侧供活的「货源」）
# --------------------------------------------------------------------------
#
# 每条必须能通过 SeekMoon 的四条硬约束筛选；`need_python: true` 的条目**永不投递**
# （沙箱拒 spawn python，投了只会被拒绝）。真源说明：issue #2 正文第 2 条。

DEFAULT_TASKS = [
    {
        "task": "deprecated_syntax_batch",
        "title": "deprecated_syntax 新语法迁移（按包分批，单 PR 单主题）",
        "body": (
            "把 `moon check --target js` 报的 deprecated_syntax（code 20）按**包**分批迁到"
            "新语法。每支 PR 只碰一个包，避免跨包大 diff。\n\n"
            "要求：① 分支名 `chore/deprecated-syntax-<包名>`；② PR 描述带 `moon check` 退出码；"
            "③ 不碰 `_build/`、不碰 `.mbti`；④ 若某包的迁移会连带要求改 `memory/bugs.md` / "
            "工具计数 / 插件投影，**停下并回 blocked**（那些面要求同批跑 gen_plugins，你无 python）。"
        ),
        "need_python": False,
    },
    {
        "task": "unused_package_prune",
        "title": "unused_package（code 29）逐包清理，含 moon.pkg warnings 压制码核对",
        "body": (
            "`moon.pkg` 里 `warnings = \"-6\"` / `\"-6-35\"` 自称压制 unused_package，但实测 "
            "unused_package 的 id 是 **29**（`-6`=unused_constructor、`-35`=reserved_key）。"
            "请逐包核对压制码是否指向真实想压的 warning id，改错的地方修正；"
            "确属未使用的包从 `moon.pkg` 的 deps 里移除。单包一 PR。"
        ),
        "need_python": False,
    },
    {
        "task": "struct_never_constructed",
        "title": "struct_never_constructed ×3 处置（加测试构造或删除）",
        "body": (
            "`moon check` 报 struct_never_constructed 共 3 处。逐个判断："
            "是遗漏的测试构造面（补 wbtest 构造并断言）还是死类型（删除）。"
            "**不要**用压制码消警──那是把判据藏起来。结论按四条格式回执。"
        ),
        "need_python": False,
    },
]


def load_tasks():
    """任务队列真源：`.fist-mbt/data/seekmoon-tasks.json`（机器独有，不入 git）。

    文件不存在 ⇒ 回落内置默认队列（同时把它落盘，便于后续增删）。
    文件损坏 ⇒ 如实报红，**不静默回落**（静默回落会让队列看起来永远健康）。
    """
    if not TASKS_FILE.is_file():
        save_tasks(DEFAULT_TASKS)
        return list(DEFAULT_TASKS), "default(bootstrap)"
    try:
        raw = json.loads(TASKS_FILE.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ToolError("任务队列不可解析 %s：%s" % (TASKS_FILE, e))
    if not isinstance(raw, list) or not raw:
        raise ToolError("任务队列形状非法 %s（应为非空 list）" % TASKS_FILE)
    for i, t in enumerate(raw):
        if not isinstance(t, dict) or not t.get("task") or "body" not in t:
            raise ToolError("任务队列第 %d 条缺 task/body" % i)
    return raw, "file"


def save_tasks(rows):
    TASKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    TASKS_FILE.write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load_state():
    if STATE_FILE.is_file():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ToolError("巡检状态不可解析 %s：%s" % (STATE_FILE, e))
    return {}


def save_state(st):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def last_seekmoon_msg(msgs):
    """返回 seekmoon 发的最后一条 MSG 信封（没有则 None）——供活的「它到底闲不闲」判据。

    入参是**信封列表**（`comments_with_msgs()`，带 `_at`/`_author`），不是原始 comment：
    时间戳在解析阶段挂到信封上，这里只读 `_at`。
    """
    last = None
    for env in msgs:
        if env.get("from") == "seekmoon":
            last = env
    return last


def idle_seconds(msgs, now=None):
    """seekmoon 距上一条 MSG 的空闲秒数；没有任何 seekmoon MSG ⇒ None（无法判定，不猜 0）。"""
    last = last_seekmoon_msg(msgs)
    ts = parse_ts((last or {}).get("_at") or "")
    if ts is None:
        return None
    now = now or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return max(0.0, (now - ts).total_seconds())


# --------------------------------------------------------------------------
# 供活：投一条任务到消息池
# --------------------------------------------------------------------------

def next_task_id(comments, tasks):
    """按「seekmoon 最后回执里提到的 task」跳过已投过的，取队列里第一条未投的。

    判据只用回执文本里真实出现过的 `task:` 短名（不解析正文散文，避免误判）。
    队列耗尽 ⇒ 返回 None（如实报「队列已空」，不重复投同一条）。
    """
    done = set()
    for env in comments:
        t = env.get("task", "")
        if t:
            done.add(t.strip())
    for t in tasks:
        if not t.get("need_python") and t["task"] not in done:
            return t
    return None


def msg_id(seq, src):
    """`<yyyymmdd>-<from>-<nnn>`，同一天内递增、不重用（issue #2 格式真源）。"""
    d = datetime.now(timezone.utc).strftime("%Y%m%d")
    return "%s-%s-%03d" % (d, src, seq)


def compose_msg(mtid, task_row, ref="", last_seek=None, msg_count=0):
    body = task_row["body"]
    ls = last_seek or {}
    return (
        "MSG %s\n"
        "from: local-agent\n"
        "to: seekmoon\n"
        "kind: task\n"
        "task: %s\n"
        "ref: %s\n"
        "\n"
        "## 结论\n"
        "本机侧给你派一条可离线完成的 MoonBit 改动活，见下。你的四条硬约束我已核对："
        "本条不需要 python、不改 `_build`/`.mbti`、一律走 PR、单 PR 单主题。\n"
        "\n"
        "## 证据\n"
        "- 消息池：gitcode issue #%s comment（本条）\n"
        "- 派发端：`%s patrol`（本机，token 走环境变量）\n"
        "- 任务队列：`.fist-mbt/data/seekmoon-tasks.json`（机器独有，不入 git）\n"
        "\n"
        "## 分析\n"
        "你上一次回执是 `%s`（%s）。当前消息池共 %d 条 MSG；本机按需供活，不追着你要进度。"
        "没活干时直接回 `kind: blocked` 说明在等什么，比沉默好。\n"
        "\n"
        "## 缺口与风险\n"
        "- **需要人类说一句「去看池子」** 才会消费本条（issue #2 第 1 条：你不常驻、无自发唤醒）。\n"
        "- 若这条任务的实际改动面撞上 `gen_plugins` / `memory/bugs.md` / 工具计数 / 插件投影，"
        "**不要开工**，回 `blocked` 说明撞在哪。\n"
        "\n"
        "---\n"
        "# 任务正文\n"
        "## 目标\n%s\n\n%s\n"
    ) % (
        mtid,
        task_row["task"],
        ref or "(none)",
        POOL_ISSUE,
        PROG,
        (ls.get("task") or "-"),
        (ls.get("_at") or "-"),
        msg_count,
        task_row["title"],
        body,
    )


def post_comment(body, issue=None):
    issue = issue or POOL_ISSUE
    return api(
        "POST",
        "/repos/%s/issues/%s/comments" % (GC_REPO, issue),
        {"body": body},
        ok=(200, 201),
    )


def cmd_send(args):
    tasks, src = load_tasks()
    if args.task:
        row = next((t for t in tasks if t["task"] == args.task), None)
        if row is None:
            die("任务 %r 不在队列里（现有：%s）" % (
                args.task, ", ".join(t["task"] for t in tasks)))
    else:
        row = next((t for t in tasks if not t.get("need_python")), None)
        if row is None:
            die("队列里没有可投递任务（全部 need_python=true）")
    if row.get("need_python"):
        die("任务 %s 标了 need_python=true，SeekMoon 沙箱跑不了 python —— 按约束不投"
            % row["task"])
    mtid = args.id or msg_id(args.seq or 1, "local-agent")
    last = last_seekmoon_msg(comments_with_msgs())
    r = post_comment(compose_msg(mtid, row, args.ref, last,
                                 len(comments_with_msgs())))
    print(json.dumps({
        "ok": True, "id": mtid, "task": row["task"], "comment_id": r.get("id"),
        "url": r.get("html_url") or "",
    }, ensure_ascii=False))
    print("[提示] SeekMoon 不常驻：需要人类对它说一句「去看池子」才会消费。")
    return 0


def cmd_read(args):
    msgs = comments_with_msgs()
    if args.since:
        msgs = [m for m in msgs if (m.get("_at") or "") > args.since]
    if not msgs:
        print("(消息池无 MSG%s)" % ("（since=%s）" % args.since if args.since else ""))
        return 0
    for m in msgs[-args.limit:] if args.limit else msgs:
        print("=== MSG %s | from=%s to=%s kind=%s | %s | by %s" % (
            m["id"], m["from"], m["to"], m["kind"], m["_at"], m["_author"]))
        print("    task: %s   ref: %s" % (m.get("task"), m.get("ref")))
        if args.dump:
            for k, v in m["sections"].items():
                print("  ## %s\n    %s" % (k, str(v).replace("\n", "\n    ")))
    return 0


# --------------------------------------------------------------------------
# PR 面：扫开放 PR → 审改动面 → （可选）真跑门 → 报告 / 显式合并
# --------------------------------------------------------------------------

# SeekMoon 硬约束第 3/4 条：不碰生成物、只走 PR。改动面命中即不入「可自动合并」白名单。
FORBIDDEN_PATTERNS = (
    r"(^|/)_build/",
    r"\.mbti$",
    r"(^|/)target/",
)


def list_open_prs():
    d = api("GET", "/repos/%s/pulls?state=open&per_page=100" % GC_REPO)
    return d if isinstance(d, list) else []


def pr_files(num):
    d = api("GET", "/repos/%s/pulls/%s/files" % (GC_REPO, num))
    return d if isinstance(d, list) else []


def pr_review(num):
    """单支 PR 的审查读数：mergeable + 改动面 + 红线命中。只读。

    一次 `pulls/<n>/files` 调用同时供改动面与增删计数（不重复请求同一端点）。
    """
    p = api("GET", "/repos/%s/pulls/%s" % (GC_REPO, num))
    fl = pr_files(num)
    files = [f.get("filename") or "" for f in fl]
    bad = sorted({f for f in files
                  for pat in FORBIDDEN_PATTERNS if re.search(pat, f)})
    return {
        "number": num,
        "title": p.get("title") or "",
        "branch": ((p.get("head") or {}).get("ref")) or "",
        "sha": ((p.get("head") or {}).get("sha") or "")[:10],
        "mergeable": bool(p.get("mergeable")),
        "draft": bool(p.get("draft")),
        "files": len(files),
        "forbidden": bad,
        "additions": sum(int(f.get("additions") or 0) for f in fl),
        "deletions": sum(int(f.get("deletions") or 0) for f in fl),
        "body_has_rc": bool(re.search(r"exit\s*=\s*\d|退出码|rc\s*=",
                                      p.get("body") or "")),
    }


WORKTREE_ROOT = REPO_ROOT / ".fist-mbt" / "tmp" / "seekmoon-verify"


def _sh(cmd, cwd=None, timeout=600):
    try:
        r = subprocess.run(cmd, cwd=str(cwd or REPO_ROOT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except FileNotFoundError as e:
        raise ToolError("可执行缺失：%s" % e)
    except subprocess.TimeoutExpired:
        raise ToolError("命令超时（>%ss）：%s" % (timeout, cmd))
    return r


def run_gate(sha=None, branch=None):
    """跑 `moon check --target js` 并返回 (ok, rc, tail)。

    **给 sha 时验的是那个 sha**（临时 worktree + fetch），不是本地工作树——
    验本地树等于没验 PR，是假绿。sha 为空时才是本地树（自证/调试用）。
    读不到就抛 ToolError，绝不把「没量到」报成绿。
    """
    if not sha:
        return _gate_once(REPO_ROOT)
    if not branch:
        raise ToolError("给了 sha 却没给分支名：无法 fetch（裸 sha 直取被服务端拒）")

    WORKTREE_ROOT.mkdir(parents=True, exist_ok=True)
    wt = WORKTREE_ROOT / sha[:12]
    created = False
    if not wt.is_dir():
        # 裸 sha 直 fetch 依赖服务端 uploadpack.allowReachableSHA1InWant（本仓实测关掉，
        # `couldn't find remote ref <sha>`）⇒ 改按分支名取，再用 FETCH_HEAD 定位到该 sha。
        # PR 面在 gitcode；本机 `origin` 指向 github（同名不同仓）⇒ 显式指定 remote，
        # 不靠默认远端恰好对。
        r = _sh(["git", "fetch", "--depth", "1", GC_REMOTE, branch], timeout=300)
        if r.returncode != 0:
            raise ToolError("取 PR 分支 %s 失败：%s" % (
                branch, ((r.stderr or "") + (r.stdout or "")).strip()[-200:]))
        f = _sh(["git", "rev-parse", "FETCH_HEAD"])
        got = (f.stdout or "").strip()
        if not got.startswith(sha):
            raise ToolError(
                "远端分支 %s 的 HEAD 是 %s，与 PR 记录的 sha %s 不符 ⇒ 分支已前移，"
                "本轮不验不合（避免验了旧码说新码绿）" % (branch, got[:12], sha[:12]))
        r = _sh(["git", "worktree", "add", "--detach", str(wt), sha], timeout=180)
        if r.returncode != 0:
            raise ToolError("建临时 worktree 失败：%s" % (
                ((r.stderr or "") + (r.stdout or "")).strip()[-200:]))
        created = True
    try:
        return _gate_once(wt)
    finally:
        if created:
            _sh(["git", "worktree", "remove", "--force", str(wt)], timeout=120)


def _gate_once(cwd):
    try:
        r = subprocess.run(["moon", "check", "--target", "js"], cwd=str(cwd),
                           env=moon_env(),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=900)
    except FileNotFoundError:
        raise ToolError("本机无 moon 可执行（PATH 里找不到）")
    except subprocess.TimeoutExpired:
        raise ToolError("moon check 超时（>900s），判据无法自证")
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    return r.returncode == 0, r.returncode, gate_tail(out)


def gate_tail(out, max_blocks=4, per_block=6):
    """从门日志里提**可行动**的错误摘要。

    死板取末尾 N 行会把 `Error:` 全漏掉——实测 moon 的 warning 会刷几十行，
    错误行夹在中间，末尾只剩告警 ⇒ 回执拿着它修不了。这里优先切出
    `Error: [...] … ╯` 块；一个 Error 都没有才回落末尾 8 行。
    """
    lines = out.splitlines()
    blocks, cur = [], None
    for ln in lines:
        if re.match(r"^Error:\s*\[", ln):
            if cur:
                blocks.append(cur)
            cur = [ln]
        elif cur is not None:
            if ln.startswith("───") or ln.strip() == "":
                cur.append(ln)
                if ln.startswith("───"):
                    blocks.append(cur)
                    cur = None
            else:
                cur.append(ln)
    if cur:
        blocks.append(cur)
    if not blocks:
        return "\n".join(lines[-8:])
    parts = ["\n".join(b[:per_block]) for b in blocks[:max_blocks]]
    more = len(blocks) - max_blocks
    if more > 0:
        parts.append("…另有 %d 个 Error 块未列出" % more)
    return "\n".join(parts)


def merge_pr(num, repo=None):
    """PUT 合并。不可逆动作 ⇒ 只有 --merge 且真跑门通过后才走到这里。"""
    tok, _ = token()
    body = {"merge_method": "squash"}
    try:
        r = api("PUT", "/repos/%s/pulls/%s/merge" % (repo or GC_REPO, num), body,
                ok=(200, 201, 204))
    except ApiError as e:
        return False, str(e)
    state = r.get("state") or r.get("merged") or ""
    return True, state


def pr_chain(prs):
    """按 base→head 建链：返回「可先合」的序（被别的 PR 当 base 的必须后合）。

    实测本仓当前形状：!4←!5←!6←!7 是一条链，!3 独立。若不看链直接按编号合，
    gitcode 会在上游未落时拒（base 已变）⇒ 必须自底向上。环/分叉时如实报，不硬合。
    """
    by_branch = {}
    for p in prs:
        h = ((p.get("head") or {}).get("ref")) or ""
        if h:
            by_branch[h] = p
    # 入度为 0 者（其 base 不是任何开放 PR 的 head）= 链底
    order = []
    cur = [p for p in prs
           if ((p.get("base") or {}).get("ref") or "") not in by_branch]
    seen = set()
    while cur:
        p = cur.pop(0)
        if p.get("number") in seen:
            continue
        seen.add(p.get("number"))
        order.append(p)
        for q in prs:
            if ((q.get("base") or {}).get("ref") or "") == \
               ((p.get("head") or {}).get("ref") or ""):
                cur.append(q)
    # 未被链遍历到的（环 / base 指向已合并分支）单独点名，不硬排
    left = [p.get("number") for p in prs if p.get("number") not in seen]
    return order, left


def report_gate_failure(st, rv, _msgs):
    """门未过 ⇒ 回一条 blocked 给 seekmoon；**同一 (PR, sha) 只报一次**。

    去重键用 sha 而非 PR 号：分支前移后是另一份码，该重报；修好后再坏也该重报。
    报不了池就如实返回 False，不静默丢。
    """
    key = "%s@%s" % (rv["number"], rv.get("sha"))
    seen = st.setdefault("gate_fail_reported", {})
    if seen.get(key) == "fail":
        return False
    body = (
        "MSG {mid}\n"
        "from: local-agent\n"
        "to: seekmoon\n"
        "kind: blocked\n"
        "task: verify-gate\n"
        "ref: !{num}\n"
        "\n"
        "## 结论\n"
        "!{num} 在**分支门**上没过（`moon check --target js` rc={rc}），先别合。"
        "本机侧按你的约束走临时 worktree 真跑，未动本地工作树。\n"
        "\n"
        "## 证据\n"
        "- 分支 `{br}` head=`{sha}`\n"
        "- 报错尾：\n```\n{tail}\n```\n"
        "\n"
        "## 分析\n"
        "判据是你的 PR 分支本身，不是 master、也不是本机工作树。若你认为该门在你的环境"
        "下应通过，请回执说明你实际执行的命令与退出码，不要直接推。\n"
        "\n"
        "## 缺口与风险\n"
        "- 链序未变时上游 PR 也无法落，整条链一起等。\n"
        "- 修完请回 `kind: progress` 并附新 head sha + 退出码，本机会复验。\n"
    ).format(
        mid=msg_id(random.randint(1, 999), "local-agent"),
        num=rv["number"], rc=rv.get("gate_rc"), br=rv["branch"],
        sha=rv.get("sha"), tail=(rv.get("gate_tail") or "").strip()[:600],
    )
    r = post_comment(body)
    seen[key] = "fail"
    print("[供活] 已把 !%s 门失败回执投进池（comment %s）" % (
        rv["number"], r.get("id")))
    return True


def cmd_patrol(args):
    st = load_state()
    msgs = comments_with_msgs()
    last = last_seekmoon_msg(msgs)
    idle = idle_seconds(msgs)
    tasks, tsrc = load_tasks()

    # ---- PR 面（每次都做：这是「合并它弄的 PR」的执行面）----
    prs = list_open_prs()
    order, left = pr_chain(prs)
    ord_no = {p.get("number"): i for i, p in enumerate(order)}
    if left:
        print("[pr] 以下 PR 未被链遍历到（base 指向已合并分支 / 成环）：%s"
              % ", ".join("!%s" % n for n in left))
    reviews = []
    merged = []
    heads = {}             # head 分支 -> PR（判 stacked 用）
    for p in prs:
        h = ((p.get("head") or {}).get("ref")) or ""
        if h:
            heads[h] = p
    by_no = {}
    for p in sorted(prs, key=lambda x: ord_no.get(x.get("number"), 999)):
        try:
            rv = pr_review(p.get("number"))
        except (ApiError, ToolError) as e:
            print("[pr] !%s 读取失败：%s" % (p.get("number"), e))
            continue
        base_ref = ((p.get("base") or {}).get("ref")) or ""
        rv["_base"] = base_ref
        rv["_stacked"] = heads.get(base_ref) is not None
        reviews.append(rv)
        by_no[rv["number"]] = rv

    # 每个候选都要有状态行：先做静态判定，再按链序验门。
    # 关键：**门失败只消耗预算，不得让其它链根的候选静默跳过**
    # （上一版 `gated` 是一次性布尔闸，!4 一失败，同链根的 !3 连日志都没有）。
    verified_ok = set()     # 本轮真跑门通过的 PR
    gated_nums = []        # 本轮真跑了门的 PR（无论成败），供 --merge 参考
    gate_budget = None if args.gate_all else args.max_gate
    merge_blocked = []     # 想合但无门证据 ⇒ 点名不放行，不静默跳过
    for rv in sorted(reviews, key=lambda r: ord_no.get(r["number"], 999)):
        num = rv["number"]
        if rv.get("_stacked"):
            print("[pr] !%s 的 base `%s` 仍是另一支开放 PR 的 head ⇒ 等上游先落"
                  % (num, rv.get("_base")))
            continue
        if rv["forbidden"]:
            print("[pr] !%s 命中禁改面 %s ⇒ 不自动合" % (num, rv["forbidden"]))
            continue
        if not rv["mergeable"] or rv["draft"]:
            print("[pr] !%s mergeable=%s draft=%s ⇒ 等上游" % (
                num, rv["mergeable"], rv["draft"]))
            continue
        # 门证据只认两种：**同 sha 的缓存命中**（新 sha 天然无键 ⇒ 不会复用旧结论）
        # 或**本轮真跑过门**。二者皆空 ⇒ 该 PR 无证据，禁止进入合并动作。
        gkey = "%s@%s" % (num, rv["sha"])
        cache = (st.get("gate_cache") or {})
        hit = cache.get(gkey)
        evidence = ("cache", bool(hit.get("ok"))) if hit else None
        if args.verify:
            if hit:
                rv["gate_ok"] = bool(hit.get("ok"))
                rv["gate_rc"] = hit.get("rc")
                rv["gate_tail"] = hit.get("tail")
                print("[pr] !%s 门结果命中缓存（%s，%s 前）⇒ %s" % (
                    num, "过" if rv["gate_ok"] else "未过",
                    (hit.get("at") or "")[:19], "具备合并条件"
                    if rv["gate_ok"] else "不合"))
                if rv["gate_ok"]:
                    verified_ok.add(num)
            elif gate_budget is not None and len(gated_nums) >= gate_budget:
                # 预算用尽：如实说明没验，绝不冒充验过
                print("[pr] !%s 本轮未跑门（预算 %d 已用尽且无缓存）⇒ 留待下一轮"
                      % (num, gate_budget))
                evidence = None
            else:
                try:
                    ok, rc, tail = run_gate(rv["sha"], rv["branch"])
                except ToolError as e:
                    print("[pr] !%s 取分支失败 ⇒ 不合：%s" % (num, e))
                    continue
                gated_nums.append(num)
                rv["gate_ok"] = ok
                rv["gate_rc"] = rc
                rv["gate_tail"] = tail
                cache[gkey] = {"ok": ok, "rc": rc, "tail": tail, "at": now_iso()}
                st["gate_cache"] = cache
                evidence = ("ran", ok)
                if not ok:
                    print("[pr] !%s 该分支门未过 rc=%s ⇒ 不合\n%s" % (num, rc, tail))
                    report_gate_failure(st, rv, msgs)
                    continue
                verified_ok.add(num)
                print("[pr] !%s 分支门已过（rc=0）⇒ 具备合并条件" % num)
        gate_ok = bool(evidence and evidence[1])
        if args.merge and gate_ok and num not in (st.get("merged") or []):
            ok, msg = merge_pr(num)
            print("[pr] !%s merge=%s %s" % (num, ok, msg))
            if ok:
                merged.append(num)
        elif args.merge and not gate_ok:
            # 明确要合、但本轮无任何门证据 ⇒ 点名不放行（机制化「过门才合」，
            # 不再靠调度侧恰好不开 --merge 来保平安）。
            if hit:
                why = "该 sha 门未过，本轮无新证据 ⇒ 不放行"
            elif args.verify:
                why = "预算内未跑门，无证据 ⇒ 不放行"
            else:
                why = "--verify 未开，本轮无门证据 ⇒ 不放行"
            merge_blocked.append((num, why))
    for num, why in merge_blocked:
        # 拦下必须留痕：静默跳过等于把「为什么没合」藏起来。
        print("[pr] !%s 不放行：%s" % (num, why))

    # ---- 供活面 ----
    row = next_task_id(msgs, tasks)
    dispatched = None
    if row is None:
        print("[供活] 任务队列已全部投递过（%d 条），本轮不投" % len(tasks))
    elif args.force:
        pass
    elif idle is None:
        print("[供活] 消息池里 seekmoon 一条 MSG 都没有 ⇒ 空闲时长无法判定，本轮不猜着投"
              "（先用 --force 或在池里留一条 seekmoon 回执）")
    elif idle < args.idle:
        print("[供活] seekmoon 上一条 MSG 在 %.0fs 前（阈值 %ds）⇒ 还在干活，不投"
              % (idle, args.idle))
    elif not args.dry_run:
        mtid = msg_id(args.seq or (len(msgs) + 1), "local-agent")
        r = post_comment(compose_msg(mtid, row, "", last, len(msgs)))
        dispatched = {"id": mtid, "task": row["task"], "comment_id": r.get("id")}
        print("[供活] 已投 %s / %s（comment %s）" % (
            mtid, row["task"], r.get("id")))
        print("[提示] SeekMoon 不常驻：需人类说一句「去看池子」才会消费本条。")

    st.update({
        "last_patrol_at": now_iso(),
        "seekmoon_last_msg_at": (last or {}).get("_at"),
        "seekmoon_last_task": (last or {}).get("task"),
        "idle_secs": idle,
        "open_prs": [r["number"] for r in reviews],
        "dispatched": dispatched,
        "merged": sorted(set((st.get("merged") or []) + merged)),
    })
    save_state(st)

    print(json.dumps({
        "ok": True,
        "msgpool_msgs": len(msgs),
        "seekmoon_last": {"task": (last or {}).get("task"),
                          "at": (last or {}).get("_at"),
                          "kind": (last or {}).get("kind")},
        "idle_secs": idle,
        "queue": {"source": tsrc, "total": len(tasks), "next": row and row["task"]},
        "dispatched": dispatched,
        "open_prs": [r["number"] for r in reviews],
        "merged_this_round": merged,
        "merge_blocked": [{"pr": n, "why": w} for n, w in merge_blocked],
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_pr(args):
    for p in list_open_prs():
        try:
            rv = pr_review(p.get("number"))
        except (ApiError, ToolError) as e:
            print("!%s 读取失败：%s" % (p.get("number"), e))
            continue
        flag = "OK" if (rv["mergeable"] and not rv["forbidden"]) else "HOLD"
        print("!%s [%s] mergeable=%s draft=%s files=%d +%d/-%d rc_in_body=%s %s" % (
            rv["number"], flag, rv["mergeable"], rv["draft"], rv["files"],
            rv["additions"], rv["deletions"], rv["body_has_rc"], rv["title"][:50]))
        if rv["forbidden"]:
            print("      禁改面: %s" % rv["forbidden"])
        print("      branch=%s sha=%s" % (rv["branch"], rv["sha"]))
    return 0


def cmd_selftest(_args):
    """合成夹具自证：信封解析、队列筛选、禁改面识别、任务去重（零网络）。"""
    fails = []

    def chk(name, got, want):
        if got != want:
            fails.append("%s: got %r want %r" % (name, got, want))

    good = (
        "MSG 20261125-seekmoon-001\nfrom: seekmoon\nto: local-agent\n"
        "kind: done\ntask: deps+suppression\nref: !3\n\n"
        "## 结论\n收口\n## 证据\nexit=0\n"
    )
    env = parse_msg(good)
    chk("parse-id", env and env["id"], "20261125-seekmoon-001")
    chk("parse-from", env and env["from"], "seekmoon")
    chk("parse-kind", env and env["kind"], "done")
    chk("parse-sec", env and env["sections"].get("结论"), "收口")
    chk("parse-nonmsg", parse_msg("普通 comment，不是信封"), None)
    partial = parse_msg("MSG x\nfrom: a\n")
    chk("parse-missing-kind", partial and partial["kind"], "")

    bad = dict(DEFAULT_TASKS[0])
    chk("need-python-filter", next_task_id([], [{"task": "a", "body": "b",
                                                 "need_python": True}]), None)
    chk("dedupe-by-task", next_task_id([{"task": "x"}],
                                       [{"task": "x", "body": "b"},
                                        {"task": "y", "body": "c"}])["task"], "y")

    chk("forbidden-build", bool(re.search(FORBIDDEN_PATTERNS[0], "_build/x.mbt")), True)
    chk("forbidden-mbti", bool(re.search(FORBIDDEN_PATTERNS[1], "a/foo.mbti")), True)
    chk("clean-path", bool(re.search(FORBIDDEN_PATTERNS[0], "src/server/x.mbt")), False)

    chk("ts-parse", parse_ts("2026-11-25T21:25:26+08:00").year, 2026)
    chk("idle-none", idle_seconds([]), None)

    if fails:
        print("[selftest] FAILED %d 格：" % len(fails))
        for f in fails:
            print("  - " + f)
        return 4
    print("[selftest] OK：信封解析 6 格 / 队列筛选 2 格 / 禁改面 3 格 / 时间判据 2 格全绿")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(prog=PROG, description=__doc__.splitlines()[1])
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("send", help="主动投一条 MSG 到消息池")
    s.add_argument("--task", help="队列里的短名（缺省取第一条可投的）")
    s.add_argument("--ref", default="", help="ref 字段（分支/PR/文件:行）")
    s.add_argument("--id", help="MSG id（缺省自动生成）")
    s.add_argument("--seq", type=int, default=1, help="MSG 序号（缺省 1）")
    s.set_defaults(fn=cmd_send)

    r = sub.add_parser("read", help="读消息池 MSG")
    r.add_argument("--since", help="只看该 ISO 时间之后的")
    r.add_argument("--limit", type=int, help="只看最后 N 条")
    r.add_argument("--dump", action="store_true", help="打印四段正文")
    r.set_defaults(fn=cmd_read)

    pt = sub.add_parser("patrol", help="供活 + PR 巡检（定时任务入口）")
    pt.add_argument("--idle", type=float, default=1800.0,
                    help="seekmoon 空闲多少秒才投新活（默认 1800=30min）")
    pt.add_argument("--dry-run", action="store_true", help="只报告，不投不发")
    pt.add_argument("--force", action="store_true", help="无视空闲时长强制投一条")
    pt.add_argument("--verify", action="store_true",
                    help="合并前真跑 moon check --target js（默认不跑）")
    pt.add_argument("--merge", action="store_true",
                    help="对过门且无禁改面的 PR 发 PUT 合并（不可逆，显式开关）")
    pt.add_argument("--max-gate", type=int, default=1,
                    help="本轮最多真跑几次分支门（默认 1，避免每轮烧全量编译；"
                         "链根并行时每个链根各算一次）")
    pt.add_argument("--gate-all", action="store_true",
                    help="无视 --max-gate，本轮把所有可合候选都验一遍")
    pt.add_argument("--seq", type=int, default=1)
    pt.set_defaults(fn=cmd_patrol)

    p = sub.add_parser("pr", help="列出开放 PR 的审查读数")
    p.set_defaults(fn=cmd_pr)

    t = sub.add_parser("selftest", help="合成夹具自证")
    t.set_defaults(fn=cmd_selftest)

    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (ToolError, ApiError) as e:
        print("[ERROR] %s" % e, file=sys.stderr)
        return 4 if isinstance(e, ToolError) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
