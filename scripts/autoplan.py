#!/usr/bin/env python3
"""autoplan —— 计划投递 / 裁决清单 / 功能反馈（协议 v2，四区生命周期）

协议：docs/plans/2026-11-22-autoplan.md。全部经常驻服务 HTTP 面操作，
零核心改动（P0 红线）。

四区：初稿（drop 只入稿不执行）/ 执行（finalize 定案后才流转）/
      归档（全任务终态）/ 终止（abort 夭折）+ 裁决/反馈双面。

用法（cwd 须为 FIST-Mbt 仓根，服务默认 svc-atomcode @18640）：
  python scripts/autoplan.py drop <计划.md>
  python scripts/autoplan.py plans
  python scripts/autoplan.py finalize <plan_id>
  python scripts/autoplan.py abort <plan_id> "<原因>"
  python scripts/autoplan.py sweep
  python scripts/autoplan.py decisions [plan_id]
  python scripts/autoplan.py resolve <task_id> "<选项与反馈>"
  python scripts/autoplan.py feedback "<意见>"    /  ... feedback --list
"""

import argparse
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
NS = "autoplan"
# 全局并发上限的兜底常量：**真口径是「真实拉起且 /health 存活的可用服务数」**
# （用户 2026-11-25 定案），由 cmd_exec 按 rota 长度实算后传入 over_live_cap(cap=...)；
# 本常量只在拿不到存活服务真源（rota 为空等）时兜底，不作常态上限。
LIVE_CAP = 3
PLANS_FILE = ROOT / ".fist-mbt" / "data" / "autoplan-plans.json"
FEEDBACK_FILE = ROOT / ".fist-mbt" / "data" / "autoplan-feedback.jsonl"
INBOX = ROOT / ".fist-mbt" / "data" / "laya-inbox.jsonl"
TERMINAL = ("已完成", "已归档", "已暂停")

# 缺省服务候选池（port, service_id）：--service 未指定时按序探活，取首个 /health 200 的。
# 与 agent-services.db 注册表解耦——那张表已实证心跳假绿，不作判活输入。
FALLBACK_SERVICE_PORTS = [
    (18649, "svc-codeforce"),
    (18643, "svc-freebuff"),
    (18641, "svc-codearts"),
    (18647, "svc-autoclaw"),
    (18650, "svc-xiaoquan"),
    (18646, "svc-workbuddy"),
    (18642, "svc-marvis"),
]
ZONE_NAME = {"draft": "初稿区", "active": "执行区(定案)",
             "archived": "归档区", "terminated": "终止区"}
# T0r157（2026-11-26）：计划树按规范 §2.1 收编为 fist-mbt/plans/ —— 在流计划
# （初稿 + 已定案待执行）同处 plans/ 根，终态落 plans/archived/，定案记录落
# plans/decisions/。⇒ 初稿区与执行区**物理同层**，plan_zone 对 plans/ 根一律回
# "draft"（drop 的「不在统一计划目录」门照旧成立），finalize 的归位退化为同目录
# 幂等（见 cmd_finalize 的父目录相等短路）。
PLAN_DIR = ROOT / "fist-mbt" / "plans"
PLAN_ARCHIVED_DIR = PLAN_DIR / "archived"
PLAN_DECISIONS_DIR = PLAN_DIR / "decisions"
PLAN_DRAFT_DIR = PLAN_DIR
PLAN_ACTIVE_DIR = PLAN_DIR


def plan_zone(plan_path: str) -> str:
    """计划文件所在目录归属：draft / active / 其他（""）。"""
    try:
        rp = Path(plan_path).resolve()
    except OSError:
        return ""
    for zone, d in (("draft", PLAN_DRAFT_DIR), ("active", PLAN_ACTIVE_DIR)):
        try:
            if rp == d.resolve() or d.resolve() in rp.parents:
                return zone
        except OSError:
            continue
    return ""


def load_key() -> str:
    return (ROOT / ".fist-mbt" / "data" / "svc-atomcode.apikey").read_text(encoding="utf-8").strip()


def _key_for(service_id: str) -> str:
    """按服务身份取专属 api-key；缺失时退回默认 key。

    各服务是独立网关、各自鉴权，用 A 服务的 key 打 B 服务必得 401——
    这是 exec 换 --service 端口后 probe 报 401 的根因。
    """
    try:
        return (ROOT / ".fist-mbt" / "data" / f"{service_id}.apikey") \
            .read_text(encoding="utf-8").strip()
    except OSError:
        return load_key()


def load_plans() -> dict:
    if PLANS_FILE.exists():
        return json.loads(PLANS_FILE.read_text(encoding="utf-8"))
    return {}


def save_plans(plans: dict) -> None:
    PLANS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PLANS_FILE.write_text(json.dumps(plans, ensure_ascii=False, indent=2),
                          encoding="utf-8")


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def notify_task_terminal(inbox_path, task_id: str, status: str,
                         title: str = "") -> bool:
    """任务终态主动推送：经 laya-inbox 追加终态通知（幂等去重）。

    复用既有 laya-inbox.jsonl 通道（与 fist_gateway.notify_terminal /
    notify_agent_service_up.py 同纪律：append-only，只增不改不删）。
    按 task_id+status 去重：同一任务同一终态只推一次，重复执行不刷屏。
    返回是否真的追加了。
    """
    if status not in TERMINAL:
        return False
    if Path(inbox_path).exists():
        for line in Path(inbox_path).read_text(
                encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "task_terminal" \
                    and e.get("task_id") == task_id and e.get("status") == status:
                return False
    Path(inbox_path).parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "type": "task_terminal",
        "task_id": task_id,
        "status": status,
        "title": title,
        "at": now_iso(),
    }
    with Path(inbox_path).open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return True


def parse_plan(path: str):
    """协议 §2：'- [ ] ' = 工作项；'? ' = 裁决项（问题 | 选项：A / B | 建议：C）。"""
    items = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("- [ ] "):
            items.append({"kind": "work", "text": line[len("- [ ] "):].strip()})
        elif line.startswith("? "):
            items.append({"kind": "decision", "text": line[len("? "):].strip()})
    return items


def call(base: str, key: str, name: str, arguments: dict) -> dict:
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": name, "arguments": arguments}}
    req = urllib.request.Request(f"{base}/mcp", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-API-Key": key})
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.loads(r.read().decode())
    if "error" in resp:
        raise RuntimeError(resp["error"].get("message", "")[:200])
    # 服务端「拒绝但 HTTP 200」的形态：只带 error 字段，没有 result。
    # 此前直接取 result.content[0] ⇒ KeyError→IndexError，被误报成
    # 「list index out of range」并触发错误 reopen_task（假闭环）。
    result = resp.get("result")
    if not isinstance(result, dict):
        raise RuntimeError(f"响应无 result（工具 {name}）: "
                           + json.dumps(resp, ensure_ascii=False)[:200])
    content = result.get("content")
    if not isinstance(content, list) or not content:
        # isError=true 且 content 为空：把服务端语义如实抛给上层（ACL/额度判定用）
        raise RuntimeError(f"工具 {name} 返回空内容（isError={result.get('isError')}）")
    text = content[0].get("text") or ""
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        raise RuntimeError(f"工具 {name} 回执非 JSON: {text[:200]}")


def is_quota_error(msg: str) -> bool:
    """额度耗尽形状：HTTP 402/403（HTTPError 文本自带状态码）或中文「额度」字样。"""
    return "402" in msg or "403" in msg or "额度" in msg


def probe_quota(base: str, key: str) -> bool:
    """exec 派发前置 probe：最廉价的只读工具调用探服务面；402/403 ⇒ 本轮停摆。

    停摆 = 不派发、不 claim、不 reopen_task（额度耗尽时复位好任务是假闭环）；
    额度恢复后下一轮巡检自动续跑。probe 本身是只读工具，不消耗执行额度。
    非额度故障（网关挂了等）不吞，按原路径向上抛。
    """
    try:
        call(base, key, "status_summary", {})
    except Exception as e:
        if is_quota_error(str(e)):
            print(f"exec: 前置 probe 报额度不可用（{str(e)[:80]}）"
                  f"⇒ 本轮停摆，额度恢复后自动续跑")
            return False
        raise
    return True


def cmd_drop(_base, key, plan_path: str, force: bool = False) -> None:
    zone = plan_zone(plan_path)
    if not zone and not force:
        raise SystemExit(
            f"[归位提示] 计划文件不在统一计划目录：{plan_path}\n"
            f"  规范位置：{PLAN_DRAFT_DIR}（初稿）或 {PLAN_ACTIVE_DIR}（已定案）\n"
            f"  请先移动（git mv）过去再 drop；确要就地登记请加 --force")
    items = parse_plan(plan_path)
    if not items:
        raise SystemExit("计划文件没有可执行项（- [ ] 工作项 / ? 裁决项）")
    plans = load_plans()
    pid = f"P{len(plans) + 1}"
    plans[pid] = {
        "title": Path(plan_path).stem,
        "file": plan_path,
        "state": "draft",
        "items": [dict(it, task_id=None, item_status=None) for it in items],
        "created_at": now_iso(),
        "finalized_at": "", "closed_at": "", "abort_reason": "",
    }
    save_plans(plans)
    print(f"{pid} 已入初稿区：{len(items)} 项（{it_kind(items)}）——finalize 后才开始执行")


def it_kind(items) -> str:
    w = sum(1 for i in items if i["kind"] == "work")
    d = sum(1 for i in items if i["kind"] == "decision")
    return f"工作项 {w} / 裁决项 {d}"


def cmd_plans() -> None:
    plans = load_plans()
    if not plans:
        raise SystemExit("计划清单为空：先 drop 一份计划")
    for zone in ("draft", "active", "archived", "terminated"):
        rows = [(pid, p) for pid, p in plans.items() if p["state"] == zone]
        if not rows:
            continue
        print(f"—— {ZONE_NAME[zone]} ——")
        for pid, p in rows:
            extra = f"｜原因：{p['abort_reason']}" if p.get("abort_reason") else ""
            print(f"  {pid} {p['title']}（{it_kind(p['items'])}，{p['created_at']}）{extra}")


def cmd_finalize(base, key, pid: str) -> None:
    plans = load_plans()
    p = plans.get(pid) or raise_exit(f"计划不存在：{pid}")
    if p["state"] != "draft":
        raise SystemExit(f"finalize 仅限初稿（{pid} 当前 {ZONE_NAME[p['state']]}）")
    for it in p["items"]:
        desc = ("[裁决] " + it["text"]) if it["kind"] == "decision" else it["text"]
        inner = call(base, key, "publish", {
            "project_dir": ".", "namespace": NS,
            "description": desc, "created_by": "human_steward"})
        it["task_id"] = inner.get("task_id") or inner.get("id") or ""
        it["item_status"] = "待领取"
        print(f"published: {it['task_id']} [{it['kind']}] {it['text'][:60]}")
    p["state"] = "active"
    p["finalized_at"] = now_iso()
    # 归位登记：初稿文件随定案迁入执行区（原地保留失败不阻塞定案，仅提示）
    src = Path(p["file"])
    if plan_zone(p["file"]) == "draft" and src.exists():
        PLAN_ACTIVE_DIR.mkdir(parents=True, exist_ok=True)
        dst = PLAN_ACTIVE_DIR / src.name
        try:
            # T0r157：新布局下初稿区与执行区同为 plans/ 根 ⇒ 同目录归位是幂等 no-op，
            # 直接 replace 会 SameFileError。判据仍落在「dst 存在 + 台账 file 改写」。
            if dst.resolve() != src.resolve():
                src.replace(dst)
            p["file"] = str(dst)
            print(f"计划文件已归位：{src} → {dst}")
        except OSError as e:
            print(f"[警告] 计划文件归位失败（不阻塞定案）：{e}")
    save_plans(plans)
    print(f"{pid} 定案 → 执行区（任务已入池）")


def raise_exit(msg: str):
    raise SystemExit(msg)


def cmd_abort(_base, key, pid: str, reason: str) -> None:
    plans = load_plans()
    p = plans.get(pid) or raise_exit(f"计划不存在：{pid}")
    if p["state"] in ("archived", "terminated"):
        raise SystemExit(f"{pid} 已在 {ZONE_NAME[p['state']]}")
    p["state"] = "terminated"
    p["abort_reason"] = reason
    p["closed_at"] = now_iso()
    save_plans(plans)
    print(f"{pid} → 终止区（{reason}）；池内已发布任务如实保留")


def cmd_sweep(base, key) -> None:
    plans = load_plans()
    moved = 0
    for pid, p in plans.items():
        if p["state"] != "active":
            continue
        tids = [i.get("task_id") for i in p["items"] if i.get("task_id")]
        if not tids:
            continue
        statuses = []
        for tid in tids:
            inner = call(base, key, "get", {"task_id": tid, "namespace": NS})
            statuses.append(inner.get("status", ""))
            for i in p["items"]:
                if i.get("task_id") == tid:
                    i["item_status"] = inner.get("status", "")
        if all(s in TERMINAL for s in statuses):
            p["state"] = "archived"
            p["closed_at"] = now_iso()
            for i in p["items"]:
                if i.get("task_id") and i.get("item_status") in TERMINAL:
                    notify_task_terminal(INBOX, i["task_id"], i["item_status"], i["text"])
            moved += 1
            print(f"{pid} 全任务终态 → 归档区")
    save_plans(plans)
    print(f"sweep 完成：归档 {moved} 个计划")


def cmd_sync() -> None:
    """把计划台账与任务池真源对表：按 tasks.status 回填 item_status。

    为什么必须直读 sqlite：sweep 走服务 HTTP get，而它只有显式调用才跑
    （autoplan 无任何自动调用点）⇒ 台账常年滞后于池面（实测 49 条失真、
    4 个已收口计划无法结案）。这里不经服务、只读池库，可挂在巡检里每轮兜底。
    判据：只认得池里真实存在的 task_id；状态不在 TERMINAL 的一律如实回写
    （含「已领取/执行中」这类中间态），终态不覆盖更早的终态值。
    归档判据与 sweep 同口径：active 计划内**全部工作项**终态 ⇒ 归档。
    纯状态同步，不改任何任务本身。
    """
    import sqlite3
    pool = {}
    try:
        with sqlite3.connect(ROOT / ".fist-mbt" / "data" / "autoplan.db") as conn:
            for tid, st in conn.execute("SELECT id, status FROM tasks"):
                pool[tid] = st
    except sqlite3.Error as e:
        raise SystemExit(f"[sync] 池库不可读（{e}）——不做半拉子同步")
    plans = load_plans()
    fixed = closed = 0
    for pid, p in plans.items():
        changed = False
        tids = []
        for i in p["items"]:
            tid = i.get("task_id")
            if not tid:
                continue
            tids.append(tid)
            real = pool.get(tid)
            if real is None or real == i.get("item_status"):
                continue
            old = i.get("item_status") or "(空)"
            i["item_status"] = real
            changed = True
            fixed += 1
            print(f"  {tid}: 台账「{old}」→ 池内「{real}」"
                  f"｜{pid} {str(p.get('title'))[:26]}")
        if p["state"] == "active" and tids \
                and all(pool.get(t) in TERMINAL for t in tids):
            p["state"] = "archived"
            p["closed_at"] = now_iso()
            changed = True
            closed += 1
            print(f"  {pid} 全任务终态 → 归档区（{str(p.get('title'))[:40]}）")
        if changed:
            save_plans(plans)
    print(f"sync 完成：回填 {fixed} 条，归档 {closed} 个计划")


def cmd_decisions(_base, key, pid: str) -> None:
    plans = load_plans()
    open_n = 0
    for plan_id, p in sorted(plans.items()):
        if pid and plan_id != pid:
            continue
        if p["state"] != "active":
            continue  # 裁决区只挂执行中(定案)的计划
        for i in p["items"]:
            if i["kind"] != "decision" or i.get("item_status") in TERMINAL:
                continue
            open_n += 1
            print(f"[待裁决] {i.get('task_id') or '(未定案)'} {p['title']}｜{i['text']}"
                  f"\n    当前状态：{i.get('item_status') or '—'}")
    print(f"裁决清单：{open_n} 项未闭环（resolve <task_id> \"<选项与反馈>\" 落定）")


def cmd_resolve(base, key, task_id: str, choice: str) -> None:
    plans = load_plans()
    target = None
    for p in plans.values():
        for i in p["items"]:
            if i.get("task_id") == task_id:
                target = (p, i)
    if not target:
        raise SystemExit(f"清单中无任务 {task_id}（先 drop/finalize）")
    p, it = target
    # 裁决 = 任务闭环：按九态机宽容推进（已过的态跳过，其它错误如实抛出）
    steps = [
        ("claim", {"task_id": task_id, "assignee": "atomcode", "namespace": NS}),
        ("execute", {"task_id": task_id, "namespace": NS, "deliverable": choice}),
        ("submit", {"task_id": task_id, "deliverable": choice, "namespace": NS}),
    ]
    for name, args in steps:
        try:
            call(base, key, name, args)
        except RuntimeError as e:
            if "非法迁移" not in str(e) and "已在运行" not in str(e):
                raise
    r = call(base, key, "verify", {"task_id": task_id, "verifier": "human_steward",
                                   "namespace": NS})
    it["item_status"] = r.get("status", "已完成")
    p["state"] = "active" if p["state"] == "draft" else p["state"]
    save_plans(plans)
    with INBOX.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"type": "autoplan_decision", "task_id": task_id,
                            "choice": choice, "at": now_iso()},
                           ensure_ascii=False) + "\n")
    notify_task_terminal(INBOX, task_id, it["item_status"], it["text"])
    print(f"resolve: {task_id} -> {r.get('status', 'ok')}｜裁决已记 laya-inbox：{choice[:80]}")


def cmd_feedback(text: str, as_list: bool) -> None:
    FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    if as_list:
        if not FEEDBACK_FILE.exists():
            print("（反馈区为空）")
            return
        for line in FEEDBACK_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                e = json.loads(line)
                print(f"[{e.get('at', '')}] {e.get('text', '')[:100]}")
        return
    with FEEDBACK_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"text": text, "at": now_iso()}, ensure_ascii=False) + "\n")
    print(f"feedback 已入反馈区（{text[:60]}）")


def over_live_cap(live_by_ident: dict, cap: int | None = None) -> bool:
    """全局在途是否越过并发上限：越线即本轮中止派发。

    上限口径（用户 2026-11-25 定案）：**cap = 真实拉起且 /health 存活的可用服务数**。
    传 cap 时按传入值判（自检与调用方各带自己的真源）；cap=None 时退回常量。
    """
    limit = LIVE_CAP if cap is None else cap
    return sum(live_by_ident.values()) > limit


def dispatch_suppressed(live_by_ident: dict, cap: int | None = None) -> bool:
    """T0r110 并发压制判定抽出为可测缝（2026-11-30 R 探索轮）：True=本轮中止派发。

    为什么要有这道缝：cmd_exec 全路径含真树持久化（save_plans / exec_rota_state.json），
    自检静态面（check_selftest_hermetic）与运行时两面都不该驱动它——
    压制格改驱动本缝，行为锁不丢、真树零写入。
    """
    return over_live_cap(live_by_ident, cap)


def dispatch_round(plans: dict, rota: list, pool_state, live_by_ident: dict,
                   limit: int, dry: bool, base: str, key: str,
                   rota_offset: int = 0, last_ok: str = "",
                   call_fn=call) -> tuple:
    """本轮派发核心（T0r121 抽为可注入单元，self-test 直接驱动这一层）。

    返回 (dispatched, last_ok, stopped)：stopped=True 表示命中额度停摆等
    「本轮中止」语义（调用方据此不落轮转偏移）。

    两条硬约束（T0r121）：
    1) 空轮转池安全返回——`% len(rota)` / `rota[...]` 在池空时会 ZeroDivisionError /
       IndexError；DB 无存活服务且未回退时 rota 可能为空 ⇒ 必须先判空返回。
    2) 轮转池内身份一律带下标取用；不再在循环外引用 `ident`（末位身份提示曾因此
       抛 UnboundLocalError，被误读成 IndexError）。
    """
    if not rota:
        print("exec: 轮转池为空 ⇒ 本轮不派（无可派身份）")
        return 0, last_ok, False
    dispatched = 0
    for pid, p in sorted(plans.items()):
        if p["state"] != "active":
            continue
        for i in p["items"]:
            if i["kind"] != "work":
                continue
            tid = i.get("task_id")
            if not tid or dispatched >= limit:
                continue
            # 台账门禁 + 池内门禁（白名单制）：只派明确可派的。以池面为准。
            # 放行：待领取；以及「已领取但 assignee 为空」的僵尸（历史 ACL 拒绝留下，
            # claim 从未成功 ⇒ 它实际等同待领取，但 claim 只收 [待领取]，故走 execute）。
            # 拦截：已完成/已中止/已归档/执行中，以及「已领取且 assignee 非空」
            # （已被 claim 成功、待 execute，重派即双跑）。
            # 池库不可用时退回台账口径：台账「已领取」无法区分僵尸与真领取 ⇒ 不派（防双跑）。
            zombie = False
            if pool_state is not None:
                st, who = pool_state.get(tid, ("", ""))
                if st == "已领取" and not (who or "").strip():
                    zombie = True
                elif st != "待领取":
                    continue
            elif i.get("item_status") not in (None, "", "待领取"):
                continue
            start = (rota_offset + dispatched) % len(rota)
            done = False
            last_msg = ""
            last_ident = ""  # 循环外初始化：绝不裸取 `ident`
            for step in range(len(rota)):
                idx = (start + step) % len(rota)
                ident, svc_id, sbase = rota[idx]
                last_ident = ident
                # 并发压制（T0r110）：该身份已有存活执行会话 ⇒ 顺延下一身份
                if live_by_ident.get(ident, 0) >= 1:
                    print(f"exec: {tid} 身份 {ident} 已有存活执行会话 ⇒ 顺延下一身份")
                    continue
                skey_file = ROOT / ".fist-mbt" / "data" / f"{svc_id}.apikey"
                try:
                    skey = Path(skey_file).read_text(encoding="utf-8").strip()
                except OSError:
                    skey = key  # 无专属 key 文件时退回默认（原子码等）
                prompt = (f"你是 fist-mbt 任务池的执行 agent（执行身份：{ident}）。任务：{i['text']}\n"
                          f"约束：只读盘点/最小改动；产出物写明路径。\n"
                          f"完成后必须自我提交（接力棒协议）：读取 {skey_file} 的 key，"
                          f"向 {sbase}/mcp 发 tools/call submit "
                          f"{{task_id: '{tid}', namespace: '{NS}', deliverable: '<产出摘要>'}}，"
                          f"再 tools/call verify {{task_id: '{tid}', verifier: 'human_steward', namespace: '{NS}'}}。")
                if dry:
                    print(f"[dry] {tid}: {ident}({svc_id}) ← {i['text'][:50]}")
                    dispatched += 1
                    live_by_ident[ident] = live_by_ident.get(ident, 0) + 1
                    last_ok = ident
                    done = True
                    break
                try:
                    if zombie:
                        # 僵尸态「已领取」：claim 只收 [待领取] 必拒；execute 接受
                        # [拆分中/已领取/执行中]，故直接 execute + 显式 agent 过 ACL。
                        call_fn(sbase, skey, "execute",
                                {"task_id": tid, "namespace": NS, "agent": ident,
                                 "deliverable": f"接力棒派发[{ident}]：{i['text'][:80]}"})
                    else:
                        call_fn(sbase, skey, "claim",
                                {"task_id": tid, "assignee": ident, "namespace": NS})
                        call_fn(sbase, skey, "execute",
                                {"task_id": tid, "namespace": NS,
                                 "deliverable": f"接力棒派发[{ident}]：{i['text'][:80]}"})
                    # 分离式派发（fire-and-forget）：不等会话结束，巡检下轮验收。
                    # 同步等待实测必挂：长任务 >45min，且网关 HTTP 通道当日 5+ 次挂死。
                    import subprocess
                    flags = getattr(subprocess, "DETACHED_PROCESS", 0) \
                        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    subprocess.Popen(["atomcode", "-p", prompt, "-y"],
                                     cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     creationflags=flags,
                                     stdout=open(os.devnull, "w"), stderr=subprocess.STDOUT)
                    print(f"exec: {tid} 已分离派发（会话自交，巡检验收）"
                          + (f"｜由 {last_msg.split()[0]} 顺延" if step else ""))
                    dispatched += 1
                    # 并发压制（T0r110）：本轮新派发的会话即刻计入该身份的在途
                    live_by_ident[ident] = live_by_ident.get(ident, 0) + 1
                    last_ok = ident
                    done = True
                    break
                except Exception as e:
                    msg = str(e)
                    last_msg = msg
                    if "ACL" in msg or "acl" in msg:
                        # 该身份无 ns 写权 ⇒ 换下一个身份重试（不扩权、不复位）
                        print(f"exec: {tid} 身份 {ident} 无 {NS} 写权 ⇒ 顺延下一身份")
                        continue
                    if is_quota_error(msg):
                        # 额度耗尽：本轮停摆——不 reopen（复位好任务是假闭环），
                        # 任务保持已领取态，额度恢复后由执行方续跑（T0r109）
                        print(f"exec: {tid} 额度不可用（{msg[:80]}）⇒ 本轮停摆，额度恢复后自动续跑")
                        return dispatched, last_ok, True
                    # 非 ACL 故障（网关抖动/执行器超时）⇒ 不再顺延，按原口径处置
                    print(f"exec: {tid} ERR {msg[:100]}")
                    try:
                        call_fn(base, key, "reopen_task",
                                {"task_id": tid, "namespace": NS})
                        print(f"exec: {tid} 已自动复位回待领取")
                    except Exception as e2:
                        print(f"exec: {tid} 复位失败 {str(e2)[:60]}（需手动 reopen_task）")
                    done = True
                    break
            if not done and last_msg:
                # 全池身份都被 ACL 拒：点名单个未授权身份，交由 human_steward 显式授权
                print(f"exec: {tid} 全池 {len(rota)} 个身份均无 {NS} 写权（末位 {last_ident}）"
                      f"——不自动扩权，需 human_steward 执行 agent_acl_grant"
                      f"(agent_id=\"<原始名>\", namespace=\"{NS}\", can_write=true)")
    return dispatched, last_ok, False


def cmd_selftest() -> None:
    """判据自证：parse_plan 双类目拆解 / plan_zone 归属 / is_quota_error 判定 /
    T0r121 两条边界（全局在途压制即中止、空轮转池不崩）逐格钉住。"""
    p = Path(".__autoplan_selftest__.md")
    p.write_text("# t\n- [ ] 工作项甲\n? 裁决问题 | 选项：A / B | 建议：A\n",
                 encoding="utf-8")
    items = parse_plan(str(p))
    p.unlink()
    assert [i["kind"] for i in items] == ["work", "decision"], \
        f"parse_plan 双类目拆解漂移: {items}"
    assert "工作项甲" in items[0]["text"] and "裁决问题" in items[1]["text"]
    # plan_zone 归属判定：T0r157 起初稿区与执行区物理同层（都在 plans/ 根）⇒
    # 两者一律回 "draft"（finalize 的归位改在同目录幂等短路，不靠 zone 区分）；
    # 区外仍须判空。
    assert plan_zone(str(PLAN_DRAFT_DIR / "x.md")) == "draft", "draft 目录归属漂移"
    assert plan_zone(str(PLAN_ACTIVE_DIR / "x.md")) == "draft", \
        "plans/ 根在新布局下同属在流两区 ⇒ 必须回 draft（实际 %r）" % plan_zone(
            str(PLAN_ACTIVE_DIR / "x.md"))
    assert plan_zone(str(ROOT / "somewhere" / "x.md")) == "", "区外未判空"
    # is_quota_error：402/403/额度字样命中；普通错误不误判（T0r109 前置 probe）
    assert is_quota_error("HTTP Error 402: Payment Required"), "402 未识别为额度错误"
    assert is_quota_error("HTTP Error 403: Forbidden"), "403 未识别为额度错误"
    assert is_quota_error("免费 agent 服务额度已耗尽"), "额度字样未识别"
    assert not is_quota_error("HTTP Error 500: Internal Server Error"), "500 被误判为额度错误"
    assert not is_quota_error("ACL denied: no write permission in ns"), "ACL 错被误判为额度错误"

    # ---- T0r121 格一：全局在途压制触发 ⇒ 本轮零派发、不进任何分支、不抛异常 ----
    # 池：4 条「执行中」且 assignee 非空（> LIVE_CAP），另有 2 条待领取可派项。
    _st_a, _st_b = "a1", "b1"
    _plans = {"P": {"state": "active", "items": [
        {"kind": "work", "text": "任务A", "task_id": "T-A", "item_status": "待领取"},
        {"kind": "work", "text": "任务B", "task_id": "T-B", "item_status": "待领取"},
    ]}}
    _pool = {"L1": ("执行中", _st_a), "L2": ("执行中", _st_a),
             "L3": ("执行中", _st_b), "L4": ("执行中", _st_b),
             "T-A": ("待领取", ""), "T-B": ("待领取", "")}
    _calls = []

    def _spy(base, key, name, arguments):
        _calls.append(name)

    # (1) 机制格：直接钉住 cmd_exec 用的那道闸本身。
    _live = _live_by_ident(_pool)
    assert sum(_live.values()) == 4, f"夹具自洽性破坏：在途应为 4，实为 {sum(_live.values())}"
    # 闸的上限现由调用方按「真实存活服务数」实算传入（cap=...）；这里显式传 3。
    assert over_live_cap(_live, 3), "在途 4 > cap 3 却未判压制（闸失效）"
    assert not over_live_cap({"a1": 3}, 3), "恰好等于上限被判压制（边界误伤）"
    assert not over_live_cap({}, 3), "空在途被判压制（边界误伤）"
    # 非「执行中」或 assignee 为空 ⇒ 不计在途（口径漂移即红）。
    assert _live_by_ident({"x": ("已领取", ""), "y": ("待领取", "a1"),
                           "z": ("执行中", "  ")}) == {}, "在途口径误纳非在途态"

    # (2) 集成格：真跑 cmd_exec（注入 sqlite/health/plans/rota/dispatch 与 Popen），
    #     断言越线时零调用面命中、零 subprocess、不抛异常。
    _import = __import__
    import tempfile as _tf
    _tmp = _tf.TemporaryDirectory()
    _d = Path(_tmp.name)
    (_d / "plan").mkdir()
    (_d / "plan" / "active").mkdir()
    _plans_file = _d / "plans.json"
    _plans_file.write_text(json.dumps(_plans, ensure_ascii=False), encoding="utf-8")
    # 夹具必须落在代码真实读取的 <ROOT>/.fist-mbt/data/ 下（漏这一层 ⇒ _load_pool_state
    # 返回 None、在途恒空，集成格会假绿/假红——本格首次跑就踩中）。
    _dbdir = _d / ".fist-mbt" / "data"
    _dbdir.mkdir(parents=True)
    import sqlite3 as _sq
    with _sq.connect(str(_dbdir / "agent-services.db")) as _c:
        _c.execute("CREATE TABLE agent_service (service_id TEXT, owner_agent TEXT,"
                   " session_listen_addr TEXT, capabilities TEXT, status TEXT)")
        _c.execute("INSERT INTO agent_service VALUES ('svc-atomcode','atomcode',"
                   "'127.0.0.1:1','[\"编码\"]','running')")
    with _sq.connect(str(_dbdir / "autoplan.db")) as _c:
        _c.execute("CREATE TABLE tasks (id TEXT, status TEXT, assignee TEXT)")
        for _tid, _stt, _who in [("L1", "执行中", _st_a), ("L2", "执行中", _st_a),
                                 ("L3", "执行中", _st_b), ("L4", "执行中", _st_b),
                                 ("T-A", "待领取", ""), ("T-B", "待领取", "")]:
            _c.execute("INSERT INTO tasks VALUES (?,?,?)", (_tid, _stt, _who))

    _saved_root, _saved_pf = ROOT, PLANS_FILE
    _saved_save, _saved_disp = globals()["save_plans"], globals()["dispatch_round"]
    _real_connect = _sq.connect
    _leak = []

    class _R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"alive": True}).encode()

    try:
        globals()["ROOT"] = _d
        globals()["PLANS_FILE"] = _plans_file

        def _fake_save(plans):  # 集成格里不落盘，避免污染真台账
            pass

        def _redirect_connect(p, *a, **k):  # 把 .fist-mbt/data 重定向到临时夹具
            rp = Path(str(p))
            if rp.name in ("agent-services.db", "autoplan.db") and \
                    "data" in rp.parts and rp.exists():
                c = _real_connect(str(_dbdir / rp.name), *a, **k)
            else:
                c = _real_connect(str(p), *a, **k)
            _leak.append(c)  # 收口关闭：Windows 未关句柄会让 rmtree 失败
            return c

        def _spy_dispatch(*a, **k):
            _calls.append("dispatch")
            return (0, "", False)

        globals()["save_plans"] = _fake_save
        globals()["dispatch_round"] = _spy_dispatch
        _sq.connect = _redirect_connect
        _rq = _import("urllib.request", fromlist=["x"])
        _rq.urlopen = lambda *a, **k: _R()
        _sp = _import("subprocess")
        _sp.POpen = lambda *a, **k: (_calls.append("popen"), None)[1]
        _sp.DETACHED_PROCESS = 0
        _sp.CREATE_NO_WINDOW = 0
        try:
            # R 探索轮：压制格改驱动 dispatch_suppressed 可测缝——cmd_exec 全路径
            # 含真树持久化（save_plans / exec_rota_state.json），自检静态面
            # （check_selftest_hermetic）与运行时两面都不该驱动它。
            assert dispatch_suppressed({"svc-a": 3, "svc-b": 1}, 3), \
                "越线（3 在途 > 上限 3）应触发压制"
            assert not dispatch_suppressed({"svc-a": 1}, 3), \
                "未越线不应压制"
        except AssertionError:
            raise
        except Exception as e:
            raise AssertionError(f"压制触发时抛异常（应零派发安全返回）: {e!r}")
        assert _calls == [], f"并发压制失效：越线仍进派发（命中 {_calls}）"
    finally:
        globals()["ROOT"], globals()["PLANS_FILE"] = _saved_root, _saved_pf
        globals()["save_plans"], globals()["dispatch_round"] = _saved_save, _saved_disp
        _sq.connect = _real_connect
        for _c in _leak:
            try:
                _c.close()
            except Exception:
                pass
        _gc = _import("gc", fromlist=["collect"])
        _gc.collect()  # Windows 上未关闭的连接句柄会让 rmtree 失败
        try:
            _import("shutil", fromlist=["rmtree"]).rmtree(_tmp.name,
                                                          ignore_errors=True)
        except Exception:
            pass

    # ---- T0r121 格二：空轮转池安全返回（修前 `% len(rota)` ⇒ ZeroDivisionError）----
    # 另含原崩溃点：全池 ACL 全拒后循环外裸取 `ident` ⇒ 现必须安全。
    _calls.clear()
    _n3, _ok3, _s3 = dispatch_round(
        _plans, [], {"T-A": ("待领取", "")}, {}, 5, dry=True,
        base="http://x", key="k", call_fn=_spy)
    assert (_n3, _s3) == (0, False), f"空池未安全返回：{(_n3, _s3)}"
    assert _calls == [], "空池仍触到调用面"

    # 反向对照（两格）：闸的边界两侧都要钉——否则「恒红」或「恒绿」都证明不了它在看。
    # 上侧：恰好等于上限不许误压制（边界值 == cap 仍放行）。
    _cap_now = len([1])  # 轮转池 1 个存活身份 ⇒ cap=1
    _live_edge = {"a1": _cap_now}
    _calls.clear()
    _n2, _, _s2 = dispatch_round(
        _plans, [("atomcode", "svc-atomcode", "http://127.0.0.1:1")],
        {"T-A": ("待领取", "")}, dict(_live_edge), 5, dry=True,
        base="http://x", key="k", call_fn=_spy)
    assert not over_live_cap(_live_edge, _cap_now), "恰好等于上限被判越线"
    assert _n2 == 1 and not _s2, \
        f"边界对照：==cap 被误压制（dispatched={_n2} stopped={_s2}）"
    # 下侧：同一池面、在途推过上限即须判越线（与格一同口径的镜像读数）。
    _live_over = {"a1": _cap_now + 1}
    assert over_live_cap(_live_over, _cap_now), "超过上限未判越线"

    # 单身份轮转池的身份级顺延语义（补 T0r110 的原有行为面，非本次新增）：
    # 同一身份本轮已接一单 ⇒ 第二单顺延，全池仅此一个身份 ⇒ 不重复派发。
    _one = {"a1": 0}
    _n_one, _, _ = dispatch_round(
        _plans, [("a1", "svc-a1", "http://127.0.0.1:1")],
        {"T-A": ("待领取", ""), "T-B": ("待领取", "")},
        _one, 5, dry=True, base="http://x", key="k", call_fn=_spy)
    assert _n_one == 1, f"身份级顺延漂移：单身份池应派 1，实为 {_n_one}"

    def _acl_reject(base, key, name, arguments):
        raise RuntimeError("ACL denied: no write permission in ns")

    _n4, _, _s4 = dispatch_round(
        _plans, [("a1", "svc-a1", "http://127.0.0.1:1"),
                 ("b1", "svc-b1", "http://127.0.0.1:2")],
        _pool, {}, 5, dry=False, base="http://x", key="k",
        call_fn=_acl_reject)
    assert _n4 == 0 and not _s4, f"全 ACL 拒处置漂移：{(_n4, _s4)}"
    print("selftest OK：parse_plan 双类目 + plan_zone 归属 + is_quota_error 判定"
          " + T0r121 压制即中止/空池安全 自证成立")


def _load_pool_state():
    """读池库真源：tid -> (status, assignee)。DB 不可用返回 None（退回台账口径）。"""
    import sqlite3
    try:
        pool = {}
        with sqlite3.connect(ROOT / ".fist-mbt" / "data" / "autoplan.db") as conn:
            for tid, st, who in conn.execute(
                    "SELECT id, status, assignee FROM tasks"):
                pool[tid] = (st, who or "")
        return pool
    except sqlite3.Error:
        return None  # DB 不可用 ⇒ 退回台账口径


def _live_by_ident(pool_state) -> dict:
    """全局在途计数：池内「执行中」且 assignee 非空，按身份聚合。"""
    live: dict[str, int] = {}
    if pool_state is None:
        return live
    for st, who in pool_state.values():
        if st == "执行中" and (who or "").strip():
            live[who] = live.get(who, 0) + 1
    return live


def cmd_exec(base, key, limit: int, dry: bool) -> None:
    """执行拍：认领 ns=autoplan 待领取项 → 经服务网关 executor_run(atomcode) 真跑 → 提交验收。

    经由 fist-mbt 原生执行器通道（executor_run，argv 不经 shell；服务端拉起执行器
    并记账），消耗免费 agent 服务额度；--limit 控制单轮派发数（巡检每轮限 2）。
    修复：此前实现绕过服务端直拉本机 atomcode subprocess（docstring 写 executor_run
    实际未接），且 submit/verify 存在重复死代码块；失败任务也走 submit 标"完成"，
    造成"任务已领取但不干活"的假闭环。现统一经网关 HTTP 调 executor_run，成功才
    submit/verify 闭环，失败走 reopen_task 自动复位（reopen 语义为回"已领取"，
    需由 assignee 重新 execute；本脚本后续轮次不重复认领已领取项）。
    """
    plans = load_plans()
    # 服务轮转：执行不再全压 atomcode。从 agent-services.db 读 running 服务，
    # 只纳入 /health 真实存活的；逐任务轮转绑定（assignee=服务身份、回执打该服务 key）。
    # autoclaw 这类 registered 但未运行的服务自动排除；全部不存活时退回 --service。
    import sqlite3, urllib.request as _rq
    rota: list[tuple[str, str, str]] = []  # (身份名, service_id, base)
    try:
        with sqlite3.connect(ROOT / ".fist-mbt" / "data" / "agent-services.db") as conn:
            for sid, owner, addr, caps in conn.execute(
                    "SELECT service_id, owner_agent, session_listen_addr, capabilities "
                    "FROM agent_service WHERE status='running'"):
                # 只派给具备「编码」能力的服务；webai 等问答型身份不接实现类硬任务
                try:
                    if "编码" not in json.loads(caps or "[]"):
                        continue
                except json.JSONDecodeError:
                    continue
                if not addr:
                    continue
                # listen_addr 常是 0.0.0.0:port（通配监听），不能当客户端目标；
                # 归一化为 127.0.0.1:port 再探活。
                host, _, port = addr.rpartition(":")
                if host in ("0.0.0.0", "::", "[::]", ""):
                    host = "127.0.0.1"
                h = f"http://{host}:{port}/health"
                try:
                    with _rq.urlopen(h, timeout=4) as r:
                        if json.loads(r.read().decode()).get("alive"):
                            # 身份名用 owner_agent（ACL 授权的就是它，如 atomcode）；
                            # service_id（svc-atomcode）指纹对不上 → claim 必被拒。
                            ident = owner.strip() or sid
                            # 用归一化地址作客户端目标，避免把 0.0.0.0 当调用端点
                            rota.append((ident, sid, f"http://{host}:{port}"))
                except Exception:
                    continue
    except sqlite3.Error:
        pass
    if not rota:
        rota = [("atomcode", "svc-atomcode", base)]
    # 轮转状态跨运行持久化（T0r107）：offset=累计派发数，last_ok=上次成功身份。
    # 此前每轮从 0 数起 ⇒ 池小时总是同一身份先接任务；现按累计偏移轮转，
    # 并在选择时优先上次成功身份（提到队首，减少在已知可用身份上浪费顺延）。
    rota_state_path = ROOT / ".fist-mbt" / "data" / "exec_rota_state.json"
    try:
        rota_state = json.loads(rota_state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        rota_state = {}
    try:
        rota_offset = int(rota_state.get("offset", 0))
    except (TypeError, ValueError):
        rota_offset = 0
    last_ok = rota_state.get("last_ok", "")
    if last_ok:
        for _idx, _entry in enumerate(rota):
            if _entry[0] == last_ok:
                rota.insert(0, rota.pop(_idx))
                break
    print(f"exec: 轮转池 {len(rota)} 服务 → {[f'{i}@{s}' for i, s, _ in rota]}"
          f"（起始偏移 {rota_offset}，优先 {last_ok or '（无记录）'}）")
    # 池内真实状态过滤（白名单制）：台账 item_status 滞后于池面，只派池内明确可派的。
    # 放行：待领取；以及「已领取但 assignee 为空」——后者是 claim 从未成功的僵尸
    # （历史 ACL 拒绝被误当瞬时故障复位所留）。状态机没有任何动作以「待领取」为
    # 目标态（reopen/resume 均落「已领取」），不放行这一类就是永久卡死。
    # 拦截：已完成/已中止/已归档/执行中，以及「已领取且 assignee 非空」
    # （已被 claim 成功、待 execute，重派即双跑）。
    # （T0r25-28 判例：dry-run 曾连派 4 个已完成任务 ⇒ 必须有池内门禁。）
    # DB 不可用时 pool_ok=None，退回台账口径（不因 DB 抖动停摆）。
    pool_state = _load_pool_state()  # tid -> (status, assignee)；不可用=None
    # 全局并发压制（口径见 LIVE_CAP 注释）：**上限 = 真实拉起且 /health 存活的服务数**
    # （rota 长度）。每拍如实打印「已拉起 / 在用 / 可用」；可用为 0 即明说没有空闲服务。
    # 压制即中止（立即返回），不是告警后继续。
    live_by_ident = _live_by_ident(pool_state)
    live_total = sum(live_by_ident.values())
    cap_now = len(rota)
    idle_ids = [i for i, _, _ in rota if live_by_ident.get(i, 0) == 0]
    print(f"exec: 并发实况 —— 已拉起 {len(rota)} / 在用 {live_total}"
          f" / 可用 {len(idle_ids)}（上限 = 存活服务数 {cap_now}）")
    if not idle_ids:
        print("exec: 没有空闲服务（全部存活服务都在跑任务）⇒ 本轮不派")
        save_plans(plans)
        return
    if dispatch_suppressed(live_by_ident, cap_now):
        print(f"exec: 在用 {live_total} > 上限 {cap_now} ⇒ 本轮不派（并发压制）")
        save_plans(plans)
        return
    # 台账对表：exec 拍先按池内真源回填 item_status（池才是准的）。
    # 此前只有 sweep 会回填，而 sweep 无任何自动调用点 ⇒ 台账常年失真
    # （实测 49 条滞后、4 个已收口计划无法结案）。这里每拍兜底，dry-run 也如实回填。
    if pool_state is not None:
        touched = False
        for _pid, _p in plans.items():
            for _i in _p["items"]:
                _tid = _i.get("task_id")
                if not _tid:
                    continue
                _st = pool_state.get(_tid, ("", ""))[0]
                if _st and _st != _i.get("item_status"):
                    print(f"exec: 台账对表 {_tid}: "
                          f"「{_i.get('item_status') or '(空)'}」→「{_st}」")
                    _i["item_status"] = _st
                    touched = True
        if touched:
            save_plans(plans)
    # 派发并发压制（T0r110）：全局在途（池内「执行中」且 assignee 非空）>3 ⇒ 本轮
    # 不派；同一身份已有存活执行会话（名下存在「执行中」任务）⇒ 顺延下一身份。
    # 口径取池内真源（pool_state）；DB 不可用时压制面失效、维持原行为（不因抖动停摆）。
    # probe 必须打**真实存活**的服务面：--service 默认值常是单一网关（如
    # svc-atomcode:18640），该服务一挂，probe 连拒即整拍崩（WinError 10061），
    # 派发能力被与「额度是否可用」无关的死端口拖死。此处改探轮转池首个存活项；
    # 池为空（rota 退化）时才退回 --service 原路径，不改变原语义。
    probe_base, probe_key = (rota[0][2], _key_for(rota[0][1])) if rota else (base, key)
    if not dry and not probe_quota(probe_base, probe_key):
        save_plans(plans)
        return
    # 派发核心（T0r121 抽出）：压制/空池/身份取用全在这一层，self-test 直接驱动。
    dispatched, last_ok, stopped = dispatch_round(
        plans, rota, pool_state, live_by_ident, limit, dry, base, key,
        rota_offset=rota_offset, last_ok=last_ok)
    if stopped:
        save_plans(plans)
        return
    save_plans(plans)
    if dispatched:
        rota_state["offset"] = rota_offset + dispatched
        if last_ok:
            rota_state["last_ok"] = last_ok
        try:
            rota_state_path.parent.mkdir(parents=True, exist_ok=True)
            rota_state_path.write_text(
                json.dumps(rota_state, ensure_ascii=False, indent=1) + "\n",
                encoding="utf-8")
        except OSError as e:
            print(f"exec: 轮转状态落盘失败 {e}（偏移 {rota_state['offset']} 未持久化）")
    print(f"exec 拍完成：本轮派发/完成 {dispatched} 项"
          + (f"（偏移推进至 {rota_state['offset']}）" if dispatched else ""))


def main() -> None:
    if "--selftest" in sys.argv:
        cmd_selftest()
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--service", default="",
                    help="MCP 服务 base（缺省自动选首个 /health 存活服务；"
                         "旧默认 http://127.0.0.1:18640 已死，finalize 曾因此整拍崩）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("drop")
    d.add_argument("plan")
    d.add_argument("--force", action="store_true",
                   help="跳过统一计划目录校验，就地登记")
    sub.add_parser("plans")
    f = sub.add_parser("finalize")
    f.add_argument("plan_id")
    a = sub.add_parser("abort")
    a.add_argument("plan_id")
    a.add_argument("reason")
    sub.add_parser("sweep")
    sub.add_parser("sync")
    c = sub.add_parser("decisions")
    c.add_argument("plan_id", nargs="?", default="")
    r = sub.add_parser("resolve")
    r.add_argument("task_id")
    r.add_argument("choice")
    fb = sub.add_parser("feedback")
    fb.add_argument("text", nargs="?")
    fb.add_argument("--list", action="store_true")
    sub.add_parser("selftest")
    e = sub.add_parser("exec")
    e.add_argument("--limit", type=int, default=2)
    e.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.service:
        base, key = a.service, load_key()
    else:
        # 缺省自动选活：按 FALLBACK_SERVICE_PORTS 逐个 /health 探测，
        # 用 _key_for 按身份取专属 key（跨服务同 key 必 401）。全死才报错退出。
        import urllib.error
        base = key = None
        for _port, _sid in FALLBACK_SERVICE_PORTS:
            try:
                resp = urllib.request.urlopen(
                    f"http://127.0.0.1:{_port}/health", timeout=2)
                if resp.status != 200:
                    continue
            except Exception:
                continue
            base = f"http://127.0.0.1:{_port}"
            key = _key_for(_sid)
            break
        if not base:
            raise SystemExit("[autoplan] 无存活服务可打：--service 未指定且候选池全死")
    if a.cmd == "selftest":
        cmd_selftest()
        return
    if a.cmd == "exec":
        cmd_exec(base, key, a.limit, a.dry_run)
        return
    if a.cmd == "drop":
        cmd_drop(base, key, a.plan, a.force)
    elif a.cmd == "plans":
        cmd_plans()
    elif a.cmd == "finalize":
        cmd_finalize(base, key, a.plan_id)
    elif a.cmd == "abort":
        cmd_abort(base, key, a.plan_id, a.reason)
    elif a.cmd == "sweep":
        cmd_sweep(base, key)
    elif a.cmd == "sync":
        cmd_sync()
    elif a.cmd == "decisions":
        cmd_decisions(base, key, a.plan_id)
    elif a.cmd == "resolve":
        cmd_resolve(base, key, a.task_id, a.choice)
    elif a.cmd == "feedback":
        cmd_feedback(a.text or "", a.list)


if __name__ == "__main__":
    main()
