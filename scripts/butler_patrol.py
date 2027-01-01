#!/usr/bin/env python3
"""butler_patrol —— 超级管家巡检三拍工具（只读盘点：无凭据、无状态写入）

三拍收编（P10 · fist-mbt/plan/active/2026-11-25-butler-patrol-trigger.md）：
  1) 巡检：常驻服务健康（/health，公开端点；清单从 agent_service 注册表
     推导：status='running' 且监听地址可解析端口）+ laya-inbox 尾部 + 任务池状态分布
  2) 分发待领取：列出 待领取 任务（候选分发清单，只读不派发）
  3) 验收已完成：列出 待验收 任务（候选验收清单，只读不验收）

复位口径（只读报告）：卡项 12h 无更新且无存活会话（heartbeats 无近期心跳）
才列为复位候选；有存活会话的不复位。实际复位/派发/验收动作仍归管家会话执行。

并发安全：temp/butler_patrol.lock 文件锁——触发式与轮询兜底并发唤醒只跑一份；
锁龄超过 LOCK_STALE_SECS 视为陈锁接管。

退出码：任一服务不活体 ⇒ 1，其余（含待领取/待验收/复位候选）只报告不失败。

用法：
  python scripts/butler_patrol.py                 # 标准四服务三拍
  python scripts/butler_patrol.py 18645:svc-webai # 追加清单外服务（端口:id）
  python scripts/butler_patrol.py --selftest      # 判据自证（零网络）
"""

import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # scripts/ → 仓根
DATA = ROOT / ".fist-mbt" / "data"
INBOX = DATA / "laya-inbox.jsonl"
DB = DATA / "svc-atomcode.db"
LOCK = ROOT / "temp" / "butler_patrol.lock"
SNAP = ROOT / "temp" / "butler-pool-prev.json"

# 自检夹具锚点（check_selftest_hermetic 的 T 档豁免：锚点派生 + temp 段的模块级常量；
# 内联拼的 `ROOT / "temp" / …` 按 W 档判红——保守设计）
SELFTEST_REG = ROOT / "temp" / "butler_patrol_selftest_reg.db"
SELFTEST_NO_REG = ROOT / "temp" / "__no_such_reg__.db"
SELFTEST_LOCK = ROOT / "temp" / "butler_patrol_selftest.lock"

def load_services(db_path=None):
    """巡检清单从 agent_service 注册表推导（真源：agent-services.db）。

    口径：status='running' 且 session_listen_addr 可解析出端口；
    按端口号排序。注册表读不到 / 为空 ⇒ 返回 []（fail-closed，main 报异常）。
    """
    path = Path(db_path) if db_path else (DATA / "agent-services.db")
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            rows = con.execute(
                "select service_id, session_listen_addr from agent_service "
                "where status='running'").fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return []
    out = []
    for sid, addr in rows:
        port = str(addr or "").rsplit(":", 1)[-1]
        if port.isdigit():
            out.append((port, sid))
    return sorted(out, key=lambda x: int(x[0]))

LOCK_STALE_SECS = 600      # 巡检本身的锁龄上限：超过视为上轮残留陈锁
RESET_WINDOW_HOURS = 12    # 复位口径：12h 无更新且无存活会话才复位

POOL_COLS = ("id, parent_id, project_dir, ns, priority, importance, depth, "
             "split_n, level, status, assignee, description, deliverable, "
             "created_at, updated_at, completed_by, cleanup_mode, depends_on, "
             "omega_required, created_by")


def open_pool_ro():
    """只读打开任务池库（mode=ro 不与常驻服务的写面争锁）。"""
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def health(port: str, service_id: str) -> bool:
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/health", timeout=5) as r:
            info = json.loads(r.read().decode())
        alive = info.get("alive") is True
        print(f"  [{'OK ' if alive else 'DEAD'}] {info.get('service_id', service_id)}"
              f":{port} pid={info.get('pid')}")
        return alive
    except Exception as e:
        print(f"  [DEAD] {service_id}:{port}（{e}）")
        return False


def inbox_tail(n: int = 3) -> int:
    if not INBOX.is_file():
        print("  laya-inbox.jsonl 不存在")
        return 0
    lines = INBOX.read_text(encoding="utf-8", errors="replace").splitlines()
    print(f"  共 {len(lines)} 行，尾部 {min(n, len(lines))} 行：")
    for line in lines[-n:]:
        try:
            ev = json.loads(line)
            # autoplan_decision 等事件无 service_id，补决策摘要（截 60 字）
            detail = str(ev.get("choice") or ev.get("note") or "")[:60]
            print(f"    {ev.get('at', '?')} {ev.get('type', '?')} "
                  f"{ev.get('service_id', '')} {detail}")
        except json.JSONDecodeError:
            print(f"    <非 JSON 行> {line[:80]}")
    return len(lines)


def pool_summary(con, snap_path=None) -> None:
    rows = list(con.execute(
        "select status, count(*) from tasks group by status"))
    dist = ", ".join(f"{s} {c}" for s, c in rows) or "空池"
    total = con.execute("select count(*) from tasks").fetchone()[0]
    print(f"  总数={total}（{dist}）")
    # 趋势对比：与上轮快照做差（快照落 temp/，跨轮可见进度变化）
    counts = {s: c for s, c in rows}
    if snap_path is not None:
        try:
            if Path(snap_path).is_file():
                prev = json.loads(Path(snap_path).read_text(encoding="utf-8"))
                delta = {s: counts.get(s, 0) - prev.get(s, 0)
                         for s in set(counts) | set(prev)
                         if counts.get(s, 0) != prev.get(s, 0)}
                print(f"  上轮对比："
                      f"{'；'.join(f'{k}{v:+d}' for k, v in delta.items()) or '无变化'}")
            else:
                print("  上轮对比：首拍（无上轮快照）")
            Path(snap_path).parent.mkdir(parents=True, exist_ok=True)
            Path(snap_path).write_text(
                json.dumps(counts, ensure_ascii=False), encoding="utf-8")
        except OSError as e:
            print(f"  上轮对比不可用（快照读写失败：{e}）")


def list_pending(con) -> int:
    """第二拍：待领取清单（只读，候选分发面）。"""
    rows = list(con.execute(
        "select id, ns, description from tasks "
        "where status='待领取' order by id"))
    if not rows:
        print("  无待领取任务")
        return 0
    for tid, ns, desc in rows:
        print(f"  {tid} [{ns}] {(desc or '')[:60]}")
    return len(rows)


def list_to_verify(con) -> int:
    """第三拍：待验收清单（只读，候选验收面）。"""
    rows = list(con.execute(
        "select id, ns, assignee, deliverable from tasks "
        "where status='待验收' order by id"))
    if not rows:
        print("  无待验收任务")
        return 0
    for tid, ns, assignee, deliv in rows:
        print(f"  {tid} [{ns}] {(assignee or '?')} "
              f"{(deliv or '')[:60]}")
    return len(rows)


def reset_candidates(con) -> int:
    """复位口径（只读）：12h 无更新且无存活会话才列为复位候选。"""
    rows = list(con.execute(
        "select t.id, t.status, t.assignee, t.updated_at from tasks t "
        "where t.status in ('执行中','待验收') "
        "and t.updated_at < datetime('now', ?) "
        "and not exists (select 1 from heartbeats h "
        "  where h.task_id = t.id "
        "  and h.last_seen > datetime('now', ?)) "
        "order by t.id",
        (f"-{RESET_WINDOW_HOURS} hours", f"-{RESET_WINDOW_HOURS} hours")))
    if not rows:
        print(f"  无 {RESET_WINDOW_HOURS}h 无更新且无存活会话的复位候选")
        return 0
    for tid, status, assignee, updated in rows:
        print(f"  [复位候选] {tid} {status} assignee={assignee} "
              f"updated_at={updated}")
    return len(rows)


def watchdog_scan(bugs_path=None) -> int:
    """watchdog 巡检确定性读数面（零 LLM 手搓读取，扫全部池库）。

    根因（2027-01-01 取证）：watchdog 巡检 prompt 写死早已收口的 BUG-652/657/658/659
    并让 LLM 手搓 git status / bugs.md / 单池查询 ⇒ 连续 497 发逐字复读「池面清洁」，
    却漏扫 autoplan.db（3 条待验收单 T0r158/T0r172/T0r173 无人认领）。
    本函数把读数收编为确定性代码：扫 DATA 下全部任务池库（排除 _ 前缀与测试夹具面），
    报告非终态任务与 bugs.md OPEN 抬头。退出码：有行动项 ⇒ 1，清洁 ⇒ 0。
    bugs_path 参数化 ⇒ selftest 可注入合成夹具（零真仓依赖）。
    """
    nonterm = ("待领取", "已领取", "执行中", "待验收", "拆分中", "已打回", "已暂停")
    placeholders = ",".join("?" * len(nonterm))
    rows_out = []
    scanned = 0
    for db in sorted(DATA.glob("*.db")):
        name = db.name
        if name.startswith("_") or name == "nonexistent.db":
            continue
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        except sqlite3.Error:
            continue
        try:
            tables = {r[0] for r in con.execute(
                "select name from sqlite_master where type='table'")}
            if "tasks" not in tables:
                continue
            scanned += 1
            found = list(con.execute(
                f"select status, count(*) from tasks "
                f"where status in ({placeholders}) group by status",
                nonterm))
            if found:
                rows_out.append((name, found))
        except sqlite3.Error:
            continue
        finally:
            con.close()
    print(f"== watchdog 读数面：扫描 {scanned} 份任务池库 ==")
    for name, found in rows_out:
        dist = "、".join(f"{s}×{c}" for s, c in found)
        print(f"  [行动项] {name}: {dist}")
    # bugs.md OPEN 抬头（确定性读，不靠 LLM 翻文件）
    bugs = Path(bugs_path) if bugs_path else ROOT / "memory" / "bugs.md"
    open_ids = []
    if bugs.is_file():
        cur_open = False
        for line in bugs.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("## BUG-"):
                cur_open = line.rstrip().endswith("OPEN")
                if cur_open:
                    open_ids.append(line.split()[1].rstrip("[]"))
            elif line.startswith("### ") and "FIXED" in line and cur_open:
                cur_open = False
    if open_ids:
        print(f"  [行动项] memory/bugs.md OPEN {len(open_ids)} 条: "
              f"{','.join(open_ids[:8])}{'…' if len(open_ids) > 8 else ''}")
    if not rows_out and not open_ids:
        print("  池面与账本均清洁，无行动项")
        return 0
    return 1


def acquire_lock(path) -> bool:
    """文件锁：O_EXCL 独占创建；已有锁未陈旧则让路，陈锁接管。"""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, json.dumps({"pid": os.getpid(), "ts": time.time()})
                 .encode())
        os.close(fd)
        return True
    except FileExistsError:
        try:
            age = time.time() - os.stat(path).st_mtime
        except OSError:
            age = 0
        if age <= LOCK_STALE_SECS:
            return False
        print(f"  [锁] 陈锁接管（锁龄 {age:.0f}s > {LOCK_STALE_SECS}s）")
        try:
            os.unlink(path)
        except OSError:
            pass
        return acquire_lock(path)


def release_lock(path) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def make_pool_con():
    """自证用合成库：建 tasks/heartbeats 最小形（列名与真库对表）。"""
    con = sqlite3.connect(":memory:")
    con.execute(f"create table tasks ({POOL_COLS})")
    con.execute("create table heartbeats "
                "(agent_id, task_id, last_seen, status)")
    return con


def selftest() -> None:
    """判据自证（零网络）：缺失收件箱/死端口 + 三拍读数 + 复位口径 + 文件锁。"""
    global INBOX, DATA
    saved = INBOX
    saved_data = DATA
    INBOX = DATA / "__no_such_inbox__.jsonl"
    try:
        n = inbox_tail()
        assert n == 0, f"缺失收件箱应计 0 行，实得 {n}"
        assert health("1", "svc-selftest-deadport") is False, "死端口应判 DEAD"
    finally:
        INBOX = saved

    # 三拍读数：合成库对表（待领取/待验收/复位候选）
    con = make_pool_con()
    base = dict(zip([c.strip() for c in POOL_COLS.replace(" ", "").split(",")],
                    [""] * 20))
    rows = [
        dict(base, id="T-a", status="待领取", ns="autoplan", description="派发候选一",
             updated_at="2099-01-01T00:00:00"),
        dict(base, id="T-b", status="待领取", ns="autoplan", description="派发候选二",
             updated_at="2099-01-01T00:00:00"),
        dict(base, id="T-c", status="待验收", ns="autoplan", assignee="svc-x",
             deliverable="验收候选", updated_at="2099-01-01T00:00:00"),
        dict(base, id="T-d", status="执行中", ns="autoplan", assignee="svc-y",
             updated_at="2000-01-01T00:00:00"),
        dict(base, id="T-e", status="执行中", ns="autoplan", assignee="svc-z",
             updated_at="2000-01-01T00:00:00"),
    ]
    cols = [c.strip() for c in POOL_COLS.replace(" ", "").split(",")]
    for r in rows:
        con.execute(
            f"insert into tasks ({','.join(cols)}) "
            f"values ({','.join('?' * len(cols))})",
            [r[c] for c in cols])
    # 变异对照：T-e 有近期心跳（存活会话）⇒ 不得列为复位候选；T-d 无 ⇒ 必须列
    con.execute("insert into heartbeats values ('svc-z','T-e',"
                "datetime('now'),'running')")
    assert list_pending(con) == 2, "待领取应计 2"
    assert list_to_verify(con) == 1, "待验收应计 1"
    assert reset_candidates(con) == 1, "复位候选应只计 T-d（T-e 有存活会话）"

    # 注册表推导：running 且可解析端口才进清单，按端口排序（真源对表）。
    reg = SELFTEST_REG
    reg.parent.mkdir(exist_ok=True)
    if reg.exists():
        reg.unlink()
    con2 = sqlite3.connect(str(reg))
    con2.execute("create table agent_service (service_id, status, "
                 "session_listen_addr)")
    con2.executemany("insert into agent_service values (?,?,?)", [
        ("svc-b", "running", "0.0.0.0:18641"),
        ("svc-a", "running", "127.0.0.1:18640"),
        ("svc-c", "registered", "0.0.0.0:18643"),   # 未运行 ⇒ 排除（变异格）
        ("svc-d", "running", ""),                    # 无监听地址 ⇒ 排除（变异格）
    ])
    con2.commit()
    con2.close()
    got = load_services(reg)
    assert got == [("18640", "svc-a"), ("18641", "svc-b")], f"注册表推导失真：{got}"
    got_empty = load_services(SELFTEST_NO_REG)
    assert got_empty == [], "注册表不可读应 fail-closed 返回空"
    reg.unlink()

    # 文件锁：新锁独占 / 并发让路 / 陈锁接管 / 释放归零
    lock = SELFTEST_LOCK
    release_lock(lock)
    assert acquire_lock(lock) is True, "空场应能拿锁"
    assert acquire_lock(lock) is False, "已有新锁并发应让路"
    old = time.time() - LOCK_STALE_SECS - 5
    os.utime(lock, (old, old))
    assert acquire_lock(lock) is True, "陈锁应被接管"
    release_lock(lock)
    assert not lock.exists(), "释放后锁文件应消失"
    con.close()

    # watchdog 读数面：DATA 指向 temp 合成目录（真池库不被扫描 ⇒ 零真仓依赖），
    # bugs.md 同样注入合成夹具（真 bugs.md 含 OPEN 会让「清洁」格误红）。
    # 变异对照三档：①无池库+无 OPEN bugs ⇒ 清洁 rc=0；②注入待验收池 ⇒ 行动项 rc=1；
    # ③注入 OPEN 抬头 bugs ⇒ 行动项 rc=1——只断言清洁路径证明不了它真在看（判例-29）。
    # （global DATA 已在函数首行声明）
    DATA = ROOT / "temp" / "butler_patrol_wd_selftest"
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        clean_bugs = DATA / "clean_bugs.md"
        clean_bugs.write_text("## BUG-900 [t] [low] FIXED\n- detail: x\n",
                             encoding="utf-8")
        assert watchdog_scan(bugs_path=clean_bugs) == 0, \
            "无池库+无 OPEN bugs 应判清洁 rc=0"
        wdb = DATA / "wd_selftest.db"
        wcon = sqlite3.connect(str(wdb))
        wcon.execute(f"create table tasks ({POOL_COLS})")
        wcon.execute(
            f"insert into tasks (id, ns, status, assignee, deliverable, updated_at) "
            f"values ('T-wd', 'autoplan', '待验收', 'svc-x', '验收候选', "
            f"datetime('now'))")
        wcon.commit()
        wcon.close()
        assert watchdog_scan(bugs_path=clean_bugs) == 1, \
            "注入待验收池应判行动项 rc=1"
        wdb.unlink()
        open_bugs = DATA / "open_bugs.md"
        open_bugs.write_text("## BUG-901 [t] [medium] OPEN\n- detail: y\n",
                             encoding="utf-8")
        assert watchdog_scan(bugs_path=open_bugs) == 1, \
            "注入 OPEN 抬头 bugs 应判行动项 rc=1"
    finally:
        DATA = saved_data
        import shutil
        shutil.rmtree(DATA, ignore_errors=True)
    print("selftest OK：缺失收件箱/死端口/三拍读数/复位口径/注册表推导/文件锁/"
          "watchdog 读数 7 格自证成立")


def main() -> None:
    ap = argparse.ArgumentParser(description="butler_patrol 三拍巡检工具")
    ap.add_argument("--selftest", action="store_true", help="判据自证（零网络）")
    ap.add_argument("--with-gates", action="store_true",
                    help="追加质量门巡检（fmt/电池/守卫族），红项并入退出码")
    ap.add_argument("--budget-secs", type=int, default=600,
                    help="门巡检全局预算秒（配合 --with-gates，默认 600）")
    ap.add_argument("--watchdog", action="store_true",
                    help="watchdog 巡检确定性读数面（扫全部池库+bugs OPEN，退出码 0=清洁/1=有行动项）")
    ap.add_argument("extra", nargs="*",
                    help="追加清单外服务（端口:id，如 18645:svc-webai）")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.watchdog:
        sys.exit(watchdog_scan())
    extra = [x.split(":") for x in a.extra if ":" in x]
    if not acquire_lock(LOCK):
        print("== 巡检跳过：另一份巡检在跑（文件锁持有中）==")
        return
    try:
        print("== 1) 巡检：服务健康 ==")
        services = load_services()
        if not services:
            print("  [DEAD] agent_service 注册表读不到任何 running 服务 ⇒ fail-closed")
        # 逐个必查：all() 生成器短路会漏检首个挂掉之后的成员（首轮实证）
        results = [health(p, s) for p, s in services + extra]
        ok = all(results)
        print("== 1) 巡检：laya-inbox ==")
        inbox_tail()
        con = open_pool_ro()
        try:
            print("== 1) 巡检：任务池 svc-atomcode ==")
            pool_summary(con, SNAP)
            print("== 2) 分发待领取 ==")
            list_pending(con)
            print("== 3) 验收已完成（待验收单）==")
            list_to_verify(con)
            print(f"== 复位候选（{RESET_WINDOW_HOURS}h 无更新且无存活会话）==")
            reset_candidates(con)
        finally:
            con.close()
        # T0r781：把巡检覆盖面扩到质量门（fmt/电池/守卫族）。默认关闭 ⇒ 零回归；
        # 红项并入退出码（"巡检"不该只报服务活不活，门红了同样是不可交付）。
        if a.with_gates:
            print("== 4) 质量门巡检：fmt / 电池 / 守卫族 ==")
            import run_butler_inspect as butler_inspect
            gates = butler_inspect.inspect(
                ["fmt", "battery", "guards"], a.budget_secs, 180)
            c = gates["counts"]
            print(f"  门 {c['gates']}｜passed {c['passed']}｜failed {c['failed']}"
                  f"｜cannot_verify {c['cannot_verify']}｜timeout {c['timeout']}"
                  f"｜skipped {c['skipped']}（skipped 不算绿）")
            for f in gates["findings"]:
                print(f"  [{f['risk']['level']}] {f['gate']} rc={f['rc']}"
                      f" → 复现：{f['reproduce']}")
            ok = ok and gates["ok"]
    finally:
        release_lock(LOCK)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
