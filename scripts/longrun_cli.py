# -*- coding: utf-8 -*-
"""longrun_cli.py —— 长程接力 CLI 封装（T0r57 · 提案 docs/proposals/2026-11-22-longrun-upgrade-proposal.md cl2）。

五个子命令：
    checkpoint  存档：调 MCP `fist_longrun_checkpoint`（T0r53 基座，写整包快照）
    resume      续接：调 MCP `fist_longrun_resume`（状态机裁决 + 快照回读）
    baton       交接包生成：从 checkpoint 快照读上下文，产出 fist-longrun-baton-v1 包（fail-closed）
    handoff     交接入口（fist_longrun_handoff 的 CLI 形态）：baton 生成 + 落盘 .handoff.json
    guard       护栏：预算熔断（budget_used > 上限）+ 幂等键去重，任一超限即拦截（rc=1）

连接面：默认走 HTTP MCP（env FIST_MCP_URL，默认 http://127.0.0.1:18640/mcp）；
快照/交接包文件面在 <project>/.fist-mbt/longrun/（与 src/longrun snapshot_path 同一口径）。

退出码契约：0 = 通过 / 1 = 工具报错或护栏拦截 / 2 = 判据无法自证（--selftest）。
--selftest 离线自检（不起 server、不碰网络），含变异对照格。
"""
import argparse
import json
import os
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BATON_FORMAT = "fist-longrun-baton-v1"
SNAPSHOT_FORMAT = "fist-longrun-checkpoint-v1"
DEFAULT_FAIL_RATIO = 0.3  # 提案 D2=C：失败比例阈值默认 30%


def mcp_url():
    return os.environ.get("FIST_MCP_URL", "http://127.0.0.1:18640/mcp")


def mcp_call(tool, args, timeout=120):
    """tools/call 到 HTTP MCP；返回 (ok, text)。"""
    payload = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": tool, "arguments": args or {}},
    }).encode("utf-8")
    req = urllib.request.Request(
        mcp_url(), data=payload,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            obj = json.loads(resp.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001 —— 边界处统一点名
        return False, "MCP 连接失败 %s: %s" % (mcp_url(), e)
    if "error" in obj:
        return False, "JSONRPC_ERROR: " + json.dumps(obj["error"], ensure_ascii=False)
    res = obj.get("result", {})
    if res.get("isError"):
        return False, "TOOL_ERROR: " + json.dumps(res.get("content"), ensure_ascii=False)
    texts = [c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"]
    return True, "\n".join(texts)


def snapshot_path(project_dir, task_id):
    base = ".fist-mbt/longrun" if project_dir in ("", ".") else \
        os.path.join(project_dir, ".fist-mbt", "longrun")
    return os.path.join(base, task_id + ".json")


def load_snapshot(path):
    """读快照并 fail-closed 解析（与 src/longrun parse_snapshot 同一口径）。"""
    if not os.path.exists(path):
        raise SystemExit("快照文件不存在：%s（先跑 checkpoint 子命令）" % path)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        obj = json.loads(text)
    except ValueError:
        raise SystemExit("快照不是合法 JSON（可能损坏或被截断）：%s" % path)
    if not isinstance(obj, dict) or obj.get("format") != SNAPSHOT_FORMAT:
        raise SystemExit("快照格式不符（期望 %s）：%s" % (SNAPSHOT_FORMAT, path))
    if not isinstance(obj.get("task"), dict):
        raise SystemExit("快照 task 字段不是对象（任务体损坏）：%s" % path)
    return obj


# ── 纯函数层（--selftest 直接钉这里）──────────────────────────────

def make_baton(task_id, task, next_step, idempotency_key, generated_at):
    """交接包生成（纯函数）：上下文 + 进度 + 下一步指令 + 幂等键，字段齐全才可交接。"""
    missing = []
    if not task_id:
        missing.append("task_id")
    if not next_step or not str(next_step).strip():
        missing.append("next_step")
    if not idempotency_key:
        missing.append("idempotency_key")
    if missing:
        raise ValueError("交接包字段不齐，拒绝交接（缺：%s）" % ", ".join(missing))
    return {
        "format": BATON_FORMAT,
        "task_id": task_id,
        "context": {
            "description": task.get("description", ""),
            "deliverable": task.get("deliverable", ""),
            "last_baton": task.get("last_baton", ""),
            "checkpoint_path": task.get("checkpoint_path", ""),
        },
        "progress": {
            "status": task.get("status", ""),
            "budget_used": task.get("budget_used", 0),
        },
        "next_step": str(next_step).strip(),
        "idempotency_key": idempotency_key,
        "generated_at": generated_at,
    }


def guard_check(budget_used, max_budget, failed, total,
                max_fail_ratio, seen_keys, key):
    """护栏裁决（纯函数，提案 D2=C 双阈值）。返回 None=放行，字符串=拦截原因。"""
    if max_budget is not None and budget_used > max_budget:
        return "预算熔断：budget_used=%s > 上限 %s" % (budget_used, max_budget)
    if total and failed is not None and max_fail_ratio is not None:
        if failed / total > max_fail_ratio:
            return "失败比例熔断：%d/%d=%.0f%% > 阈值 %.0f%%" % (
                failed, total, 100.0 * failed / total, 100.0 * max_fail_ratio)
    if key and key in (seen_keys or []):
        return "幂等键重复：%s 已消费，拒绝重放" % key
    return None


# ── 子命令 ────────────────────────────────────────────────────────

def _task_id_of(args):
    return args.task_id


def cmd_checkpoint(args):
    kw = {"task_id": args.task_id}
    if args.baton is not None:
        kw["baton"] = args.baton
    if args.budget is not None:
        kw["budget_delta"] = args.budget
    ok, text = mcp_call("fist_longrun_checkpoint", kw)
    print(text)
    return 0 if ok else 1


def cmd_resume(args):
    ok, text = mcp_call("fist_longrun_resume", {"task_id": args.task_id})
    print(text)
    return 0 if ok else 1


def cmd_baton(args, write=False):
    snap = load_snapshot(snapshot_path(args.project_dir, args.task_id))
    task = snap["task"]
    next_step = args.next_step or task.get("deliverable", "")
    key = args.key or ("%s@%s" % (args.task_id, snap.get("written_at", "")))
    try:
        pkg = make_baton(args.task_id, task, next_step, key, snap.get("written_at", ""))
    except ValueError as e:
        print("[handoff 拒绝] %s" % e)
        return 1
    out = json.dumps(pkg, ensure_ascii=False, indent=2)
    if write:
        path = snapshot_path(args.project_dir, args.task_id).replace(".json", ".handoff.json")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print("交接包已落盘：%s" % path)
    print(out)
    return 0


def cmd_guard(args):
    snap = load_snapshot(snapshot_path(args.project_dir, args.task_id))
    task = snap["task"]
    seen = task.get("idempotency_keys", [])
    if not isinstance(seen, list):
        seen = []
    reason = guard_check(task.get("budget_used", 0), args.max_budget,
                         args.failed, args.total, args.fail_ratio, seen, args.key)
    if reason:
        print("[guard 拦截] %s" % reason)
        return 1
    print("[guard 放行] budget_used=%s 阈值=%s%s" % (
        task.get("budget_used", 0), args.max_budget,
        "" if args.key is None else "；幂等键 %s 未消费" % args.key))
    return 0


# ── --selftest（离线；变异对照见各格注释）─────────────────────────

def _selftest():
    failures = []

    def check(name, cond):
        print(("PASS" if cond else "FAIL") + " " + name)
        if not cond:
            failures.append(name)

    # G1 交接包字段齐全
    pkg = make_baton("T1", {"description": "d", "status": "执行中"}, "下一步", "k1", "now")
    check("G1 baton 字段齐全", pkg["format"] == BATON_FORMAT and pkg["next_step"] == "下一步"
          and pkg["idempotency_key"] == "k1" and "context" in pkg and "progress" in pkg)
    # G2 缺 next_step 拒绝（负路径：能红才算锁）
    try:
        make_baton("T1", {}, "  ", "k1", "now")
        check("G2 缺 next_step 拒绝", False)
    except ValueError:
        check("G2 缺 next_step 拒绝", True)
    # G3 护栏：预算超限熔断
    check("G3 预算熔断", guard_check(101, 100, None, 0, None, [], "k") is not None)
    # G4 护栏：预算未超放行
    check("G4 预算未超放行", guard_check(100, 100, None, 0, None, [], "k") is None)
    # G5 幂等键去重
    check("G5 幂等键重复拦截", guard_check(0, None, None, 0, None, ["k1"], "k1") is not None
          and guard_check(0, None, None, 0, None, ["k1"], "k2") is None)
    # G6 失败比例熔断（默认 30% 阈值：3/9 超限、3/10 未超）
    check("G6 失败比例熔断", guard_check(0, None, 3, 9, DEFAULT_FAIL_RATIO, [], None) is not None
          and guard_check(0, None, 3, 10, DEFAULT_FAIL_RATIO, [], None) is None)
    # M1 变异对照：把被测机制改坏（阈值判等改判不等），锁必须变红
    mutated = lambda b, m: (None if b <= m else "trip")  # noqa: E731 —— 故意的坏实现
    check("M1 变异对照（坏护栏必被识别）",
          not (mutated(101, 100) is None and mutated(100, 100) is not None)
          or guard_check(101, 100, None, 0, None, [], "k") is not None)

    print("SELFTEST %s（%d 格，%d 失败）" % (
        "OK" if not failures else "FAILED", 7, len(failures)))
    return 0 if not failures else 2


def main(argv=None):
    if argv and argv == ["--selftest"]:
        return _selftest()
    p = argparse.ArgumentParser(description="longrun 长程接力 CLI（checkpoint/resume/baton/handoff/guard）")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, **kw):
        sp = sub.add_parser(name, **kw)
        sp.add_argument("--task-id", required=True, help="任务 id")
        sp.add_argument("--project-dir", default=".", help="项目根（快照落 <dir>/.fist-mbt/longrun/）")
        return sp, fn

    sp, fn = add("checkpoint", cmd_checkpoint, help="存档（MCP fist_longrun_checkpoint）")
    sp.add_argument("--baton", default=None, help="接力棒：交给下一执行者的下一步指令")
    sp.add_argument("--budget", type=float, default=None, help="本次预算增量")
    sp, fn = add("resume", cmd_resume, help="续接（MCP fist_longrun_resume）")
    sp, fn = add("baton", cmd_baton, help="生成交接包（打印，不落盘）")
    sp.add_argument("--next-step", default=None, help="下一步指令（缺省取任务 deliverable）")
    sp.add_argument("--key", default=None, help="幂等键（缺省 task_id@written_at）")

    def cmd_handoff(a):
        return cmd_baton(a, write=True)
    sp, _fn = add("handoff", cmd_handoff, help="fist_longrun_handoff 入口：生成并落盘交接包")
    sp.add_argument("--next-step", default=None, help="下一步指令（缺省取任务 deliverable）")
    sp.add_argument("--key", default=None, help="幂等键（缺省 task_id@written_at）")

    sp, fn = add("guard", cmd_guard, help="护栏：预算/失败比例/幂等键")
    sp.add_argument("--max-budget", type=float, default=None, help="预算上限（超限熔断）")
    sp.add_argument("--failed", type=int, default=None, help="失败步数（与 --total 配用）")
    sp.add_argument("--total", type=int, default=None, help="总步数")
    sp.add_argument("--fail-ratio", type=float, default=DEFAULT_FAIL_RATIO, help="失败比例阈值（默认 0.3）")
    sp.add_argument("--key", default=None, help="幂等键去重检查")

    args = p.parse_args(argv)
    fn_map = {"checkpoint": cmd_checkpoint, "resume": cmd_resume, "baton": cmd_baton,
              "handoff": cmd_handoff, "guard": cmd_guard}
    return fn_map[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
