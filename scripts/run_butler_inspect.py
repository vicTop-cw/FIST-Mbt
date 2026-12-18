#!/usr/bin/env python3
"""butler_inspect —— 超级管家巡检扩展：fmt 门 / 电池 / 守卫族全量 → 可执行修复清单

为什么要有它（T0r781）：
  `butler_patrol.py` 的三拍只看「服务活不活 / 任务池分布」，看不见**质量门**。
  管家要能把「本仓现在哪里红、先修哪个、怎么回滚」一次说清，而不是让执行者
  自己一条条猜。本脚本把巡检覆盖面扩到三类门：

    1) fmt     —— `scripts/check_fmt_gate.py`（BUG-388：本机 --check 不可测时 rc=2）
    2) battery —— `scripts/check_battery_count_doc.py`（电池读数 ↔ README 登记）
    3) guards  —— `scripts/run_guards.py --list` 里 `电池=电池` 的**全量**守卫族
    4) tests   —— 可选（`--scope all`），走 `scripts/moon_test_env.py --target js`

  每条红项产出一条**可执行修复清单**：命令 / 证据尾 / 风险分级 / 回滚预案。
  风险分级不是话术：它由「改动爆炸半径」决定（见 `risk_of`），回滚预案里的命令
  可以直接复制执行（本仓内操作，不碰仓外路径）。

纪律：
  - 只读盘点：不改任何被检文件；自检夹具只写本仓 `temp/`。
  - 全局时间预算（`--budget-secs`，默认 600）：超预算的门记为 skipped 并**显式**列出，
    不静默当成通过（跳过 ≠ 绿）。
  - 退出码：有 failed / cannot_verify ⇒ 1；全部 passed 或仅 skipped ⇒ 0；判据自己坏了 ⇒ 2。

用法：
  python scripts/run_butler_inspect.py                      # 默认 fmt+battery+guards
  python scripts/run_butler_inspect.py --scope all          # 追加 tests（moon test js）
  python scripts/run_butler_inspect.py --json               # 机器可读（MCP supervisor_inspect 消费）
  python scripts/run_butler_inspect.py --write-plan         # 落 temp/butler-inspect-plan.md
  python scripts/run_butler_inspect.py --selftest           # 判据自证（含变异对照）
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
TEMP = ROOT / "temp"

SCOPES = ("fmt", "battery", "guards", "tests")
# 风险顺序：数字越小越先修（高 = 爆炸半径大 / 不可逆面）
RISK_ORDER = {"high": 0, "medium": 1, "low": 2, "unknown": 3}

# 风险表：按门名/类别给出 level + 为什么 + 爆炸半径 + 回滚步骤（命令可复制执行）
HIGH_RISK_GATES = {
    "check_repo_hygiene.py",          # 工作树卫生（可能删/挪文件）
    "check_direct_push.py",           # 直推/历史面
    "check_publish_payload.py",       # 发布打包面（公开泄漏）
    "check_git_sandbox_hygiene.py",   # 夹具 git 隔离
    "check_merge_loss.py",            # 合并丢失
    "check_bug_reference_integrity.py",
}
MEDIUM_RISK_GATES = {
    "check_tools_sync.py",            # 工具计数三面
    "check_test_sync.py",
    "check_badge.py",
    "check_plugin_sync.py",
    "check_doc_surface.py",
    "check_battery_count_doc.py",
    "check_scripts_index.py",
    "check_store_tables_wired.py",
    "check_registration_numbers.py",
}


def risk_of(gate: str, category: str) -> dict:
    """门 → 风险分级（level/why/blast_radius）。确定性映射，不靠调用方自述。"""
    name = gate.rsplit("/", 1)[-1]
    if category == "tests":
        return {
            "level": "high",
            "why": "全量测试红意味着行为面回归，改错会掩盖真实缺陷",
            "blast_radius": "src/** 与测试面",
        }
    if category == "fmt":
        return {
            "level": "low",
            "why": "格式化不改变语义，但会成片改写文件（diff 噪声大）",
            "blast_radius": "被 fmt 命中的 .mbt 文件",
        }
    if category == "battery":
        return {
            "level": "low",
            "why": "电池读数与 README 登记对表，只动文档锚点",
            "blast_radius": "README.md 的 BATTERY-REGISTRATION 条目",
        }
    if name in HIGH_RISK_GATES:
        return {
            "level": "high",
            "why": "该门覆盖历史/发布/工作树卫生等不可逆面，误修代价高",
            "blast_radius": "git 历史 / 发布资产 / 工作树文件",
        }
    if name in MEDIUM_RISK_GATES:
        return {
            "level": "medium",
            "why": "该门是多面一致性（文档/计数/投影），改一处要同步多处",
            "blast_radius": "文档面 + 生成投影 + 注册表",
        }
    return {
        "level": "medium",
        "why": "守卫族默认按中风险处理（可能牵动判据与文档两面）",
        "blast_radius": "判据点名的文件/登记表",
    }


def rollback_of(gate: str, category: str) -> dict:
    """回滚预案：全部命令限本仓内，可直接复制。"""
    name = gate.rsplit("/", 1)[-1]
    if category == "fmt":
        return {
            "steps": [
                "git diff --stat",
                "git restore -- '*.mbt'",
                "python scripts/check_fmt_gate.py",
            ],
            "note": "先确认 diff 面，再整面回滚；最后用同一把尺验回滚结果",
        }
    if category == "battery":
        return {
            "steps": [
                "git diff -- README.md",
                "git restore -- README.md",
                "python scripts/check_battery_count_doc.py",
            ],
            "note": "只回滚 README 锚点，不动 run_guards.py 的登记面",
        }
    if category == "tests":
        return {
            "steps": [
                "git diff --stat",
                "git stash push -u -m butler-inspect-rollback",
                "python scripts/moon_test_env.py --target js",
            ],
            "note": "改动面不清时先 stash 到本仓，再复跑同一把尺",
        }
    if name == "check_plugin_sync.py":
        return {
            "steps": [
                "python scripts/gen_plugins.py",
                "python scripts/check_plugin_sync.py",
                "git diff --stat -- plugins/",
            ],
            "note": "插件目录禁止手改：用生成器重投影，再逐字节对表",
        }
    return {
        "steps": [
            "git diff --stat",
            "git restore -- <该门在输出里点名的文件>",
            "python scripts/" + name,
        ],
        "note": "把 <该门点名的文件> 换成证据尾里出现的路径；回滚后复跑同一把尺",
    }


def classify(rc, timed_out: bool) -> str:
    """退出码 → 状态。rc=2 是「判据无法自证」，与 rc=1 真失败分开报。"""
    if timed_out:
        return "timeout"
    if rc == 0:
        return "passed"
    if rc == 2 or rc == 3:
        return "cannot_verify"
    return "failed"


def gate_command(gate: str) -> str:
    return "python scripts/" + gate


def tail(text: str, limit: int = 1500) -> str:
    text = (text or "").replace("\r\n", "\n")
    return text[-limit:]


def gate_path(gate: str) -> Path:
    """门的落点：先 scripts/，再仓根（自检夹具放 temp/，按相对仓根解析）。"""
    p = SCRIPTS / gate
    if p.is_file():
        return p
    return ROOT / gate


def run_gate(gate: str, category: str, timeout_secs: int) -> dict:
    """真跑一把门：返回 status/rc/stdout_tail/stderr_tail。"""
    return run_gate_at(gate_path(gate), gate, category, timeout_secs)


def run_gate_at(path, gate: str, category: str, timeout_secs: int) -> dict:
    """按显式路径跑一把门（自检夹具走这里，cwd 由夹具路径派生）。"""
    t0 = time.time()
    timed_out = False
    try:
        p = subprocess.run(
            [sys.executable, str(path)],
            cwd=str(path.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_secs,
        )
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        timed_out = True
        rc = -1
        out = e.stdout if isinstance(e.stdout, str) else ""
        err = e.stderr if isinstance(e.stderr, str) else ""
    except OSError as e:
        rc = -1
        out = ""
        err = "spawn failed: %s" % e
    return {
        "gate": gate,
        "category": category,
        "status": classify(rc, timed_out),
        "rc": rc,
        "elapsed_secs": round(time.time() - t0, 2),
        "command": gate_command(gate),
        "stdout_tail": tail(out),
        "stderr_tail": tail(err, 600),
    }


def build_finding(result: dict) -> dict:
    """一把红门 → 一条可执行修复项（风险 + 回滚 + 先做什么）。"""
    gate = result["gate"]
    category = result["category"]
    risk = risk_of(gate, category)
    return {
        "gate": gate,
        "category": category,
        "status": result["status"],
        "rc": result["rc"],
        "elapsed_secs": result["elapsed_secs"],
        "command": result["command"],
        "reproduce": "python scripts/%s" % gate,
        "evidence": {
            "stdout_tail": result["stdout_tail"],
            "stderr_tail": result["stderr_tail"],
        },
        "risk": risk,
        "rollback": rollback_of(gate, category),
        "action": action_of(result["status"], gate),
    }


def action_of(status: str, gate: str) -> str:
    if status == "cannot_verify":
        return ("判据拒绝出数（rc=2/3）：先修它的前提/夹具，别在红尺上改被测文件"
                "—— 尺子坏了不等于被测面坏了")
    if status == "timeout":
        return "该门超时：先手工跑 `python scripts/%s` 看是否长跑门，必要时提高 timeout" % gate
    return "读证据尾定位红点 → 按回滚预案先备份 → 修一处复跑一次，别批量改"


def enumerate_gates(scope) -> list:
    """按 scope 产出 [(category, gate)]。guards 从 run_guards.py --list 反解，不硬编码。"""
    out = []
    if "fmt" in scope:
        out.append(("fmt", "check_fmt_gate.py"))
    if "battery" in scope:
        out.append(("battery", "check_battery_count_doc.py"))
    if "guards" in scope:
        out.extend(("guards", g) for g in list_battery_gates())
    if "tests" in scope:
        out.append(("tests", None))  # 走 moon_test_env.py，特殊命令
    return out


def list_battery_gates() -> list:
    """从 `run_guards.py --list` 反解「电池=电池」的门（单一真源，不抄清单）。"""
    try:
        p = subprocess.run(
            [sys.executable, str(SCRIPTS / "run_guards.py"), "--list"],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    names = []
    for line in p.stdout.splitlines():
        m = re.match(r"^(\S+\.py)\s+.*电池=电池", line.strip())
        if m:
            names.append(m.group(1))
    return names


def run_tests_gate(timeout_secs: int) -> dict:
    t0 = time.time()
    timed_out = False
    cmd = [sys.executable, str(SCRIPTS / "moon_test_env.py"), "--target", "js"]
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout_secs)
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        timed_out = True
        rc = -1
        out = e.stdout if isinstance(e.stdout, str) else ""
        err = e.stderr if isinstance(e.stderr, str) else ""
    except OSError as e:
        rc, out, err = -1, "", "spawn failed: %s" % e
    return {
        "gate": "moon_test_env.py",
        "category": "tests",
        "status": classify(rc, timed_out),
        "rc": rc,
        "elapsed_secs": round(time.time() - t0, 2),
        "command": "python scripts/moon_test_env.py --target js",
        "stdout_tail": tail(out),
        "stderr_tail": tail(err, 600),
    }


def inspect(scope, budget_secs: int, gate_timeout: int, limit: int = 0) -> dict:
    plan = enumerate_gates(scope)
    if limit and limit > 0:
        plan = plan[:limit]
    results = []
    started = time.time()
    for category, gate in plan:
        remaining = budget_secs - (time.time() - started)
        if remaining <= 1:
            results.append({
                "gate": gate or "moon_test_env.py", "category": category,
                "status": "skipped", "rc": -1, "elapsed_secs": 0.0,
                "command": gate_command(gate) if gate else
                           "python scripts/moon_test_env.py --target js",
                "stdout_tail": "", "stderr_tail": "",
                "skipped_reason": "budget_exhausted（剩余 %.1fs）" % remaining,
            })
            continue
        t = min(gate_timeout, max(1, int(remaining)))
        if gate is None:
            results.append(run_tests_gate(t))
        else:
            results.append(run_gate(gate, category, t))
    return summarize(results, scope, budget_secs)


def summarize(results, scope, budget_secs) -> dict:
    counts = {"gates": len(results), "passed": 0, "failed": 0,
              "cannot_verify": 0, "timeout": 0, "skipped": 0}
    findings = []
    for r in results:
        st = r["status"]
        counts[st] = counts.get(st, 0) + 1
        if st in ("failed", "cannot_verify", "timeout"):
            findings.append(build_finding(r))
    findings.sort(key=lambda f: (RISK_ORDER.get(f["risk"]["level"], 9), f["gate"]))
    for i, f in enumerate(findings, 1):
        f["order"] = i
    return {
        "ok": counts["failed"] == 0 and counts["cannot_verify"] == 0
              and counts["timeout"] == 0,
        "root": str(ROOT),
        "scope": list(scope),
        "budget_secs": budget_secs,
        "counts": counts,
        "findings": findings,
        "results": results,
        "note": "skipped 不是绿：预算不足时该门**没跑**，加大 --budget-secs 复跑；"
                "走顺序 = findings[].order（high → medium → low）",
    }


def render_plan(r: dict) -> str:
    c = r["counts"]
    lines = [
        "# 超级管家巡检 · 可执行修复清单",
        "",
        "- 范围：%s" % ", ".join(r["scope"]),
        "- 读数：%d 门 / passed %d / failed %d / cannot_verify %d / timeout %d / skipped %d"
        % (c["gates"], c["passed"], c["failed"], c["cannot_verify"],
           c["timeout"], c["skipped"]),
        "- 结论：%s" % ("全绿（skipped 不代表绿）" if r["ok"] else "有红项，按下表顺序修"),
        "",
    ]
    if not r["findings"]:
        lines.append("（无红项）")
    for f in r["findings"]:
        lines += [
            "## %d. [%s] %s（%s）" % (f["order"], f["risk"]["level"],
                                     f["gate"], f["status"]),
            "",
            "- 复现：`%s`" % f["reproduce"],
            "- 风险：%s —— %s（爆炸半径：%s）"
            % (f["risk"]["level"], f["risk"]["why"], f["risk"]["blast_radius"]),
            "- 动作：%s" % f["action"],
            "- 回滚：",
        ]
        lines += ["  %d) `%s`" % (i, s) for i, s in enumerate(f["rollback"]["steps"], 1)]
        lines.append("  - 说明：%s" % f["rollback"]["note"])
        lines += ["", "<details><summary>证据尾</summary>", "", "```",
                  f["evidence"]["stdout_tail"][-800:], "```", "", "</details>", ""]
    skipped = [x for x in r["results"] if x["status"] == "skipped"]
    if skipped:
        lines += ["## 未跑（预算不足，不算绿）", ""]
        lines += ["- %s（%s）" % (x["gate"], x.get("skipped_reason", "")) for x in skipped]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# --selftest：判据自证（含变异对照）
# ---------------------------------------------------------------------------

def selftest() -> int:
    ok = True

    def check(label, cond):
        nonlocal ok
        print("  [%s] %s" % ("PASS" if cond else "FAIL", label))
        ok = ok and bool(cond)

    print("run_butler_inspect --selftest")
    check("rc=0 → passed", classify(0, False) == "passed")
    check("rc=1 → failed", classify(1, False) == "failed")
    check("rc=2 → cannot_verify（尺子坏了 ≠ 被测坏）", classify(2, False) == "cannot_verify")
    check("rc=3 → cannot_verify（拒绝出数）", classify(3, False) == "cannot_verify")
    check("超时优先于退出码", classify(0, True) == "timeout")

    # 变异对照：把判据改坏（rc=1 也判通过），断言锁会红
    def mutated(rc, timed_out):
        return "passed"

    check("变异对照：坏实现会把 rc=1 判绿 ⇒ 与真判据不同",
          mutated(1, False) != classify(1, False))

    for cat in ("fmt", "battery", "guards", "tests"):
        check("%s 有风险分级" % cat, risk_of("x.py", cat)["level"] in ("high", "medium", "low"))
    check("高风险门（发布面）判 high",
          risk_of("check_publish_payload.py", "guards")["level"] == "high")
    check("中风险门（计数面）判 medium",
          risk_of("check_tools_sync.py", "guards")["level"] == "medium")
    check("每一类都有非空回滚步骤",
          all(rollback_of("x.py", c)["steps"] for c in ("fmt", "battery", "guards", "tests")))

    # 排序：high 先于 medium 先于 low
    fake = [
        build_finding({"gate": "check_fmt_gate.py", "category": "fmt", "status": "failed",
                       "rc": 1, "elapsed_secs": 0.0,
                       "command": "python scripts/check_fmt_gate.py",
                       "stdout_tail": "", "stderr_tail": ""}),
        build_finding({"gate": "check_publish_payload.py", "category": "guards",
                       "status": "failed", "rc": 1, "elapsed_secs": 0.0,
                       "command": "python scripts/check_publish_payload.py",
                       "stdout_tail": "", "stderr_tail": ""}),
        build_finding({"gate": "check_tools_sync.py", "category": "guards",
                       "status": "failed", "rc": 1, "elapsed_secs": 0.0,
                       "command": "python scripts/check_tools_sync.py",
                       "stdout_tail": "", "stderr_tail": ""}),
    ]
    fake.sort(key=lambda f: (RISK_ORDER[f["risk"]["level"]], f["gate"]))
    check("排序 high→medium→low",
          [f["risk"]["level"] for f in fake] == ["high", "medium", "low"])

    # 坏 scope 必须被拒（纯函数面，与 main 共用同一判定）
    bad_scope, bad_err = resolve_scope("bad")
    check("坏 scope 被拒且点名原因", not bad_scope and bool(bad_err))
    check("all 展开为四类", resolve_scope("all")[0] == list(SCOPES))

    # 真跑一把夹具门：证明 runner 真的收得到 rc（不是只看返回码 0）
    TEMP.mkdir(parents=True, exist_ok=True)
    fixture = TEMP / "run_butler_inspect_selftest_gate.py"
    try:
        fixture.write_text("import sys\nprint('fixture red')\nsys.exit(1)\n",
                           encoding="utf-8")
        r = run_gate_at(fixture, "run_butler_inspect_selftest_gate.py", "guards", 30)
        check("夹具门 rc=1 被识别为 failed", r["status"] == "failed" and r["rc"] == 1)
        check("夹具门输出进了证据尾", "fixture red" in r["stdout_tail"])
        # 变异对照：同一夹具若被判 passed，说明 runner 没在读 rc
        check("变异对照：fixture 不会被误判 passed", r["status"] != "passed")
    finally:
        try:
            fixture.unlink()
        except OSError:
            pass

    print("SELFTEST %s" % ("OK" if ok else "FAILED"))
    if not ok:
        sys.exit(2)   # 失败走退出码面（J2 调用面锚点：自检真的给出承诺的那一档）
    return 0


def resolve_scope(raw: str):
    """scope 文本 → (列表, 错误文案)。纯函数，main 与 selftest 共用同一判定。"""
    raw = (raw or "").strip()
    if raw == "all":
        scope = list(SCOPES)
    else:
        scope = [s.strip() for s in raw.split(",") if s.strip()]
    unknown = [s for s in scope if s not in SCOPES]
    if unknown or not scope:
        return [], "未知 scope %s —— 已知：%s" % (
            " ".join(unknown) or "(空)", " / ".join(SCOPES))
    return scope, ""


def main(argv) -> int:
    ap = argparse.ArgumentParser(add_help=True, description="run_butler_inspect")
    ap.add_argument("--scope", default="fmt,battery,guards",
                    help="逗号分隔：fmt,battery,guards,tests（all=全部；默认前三类）")
    ap.add_argument("--budget-secs", type=int, default=600)
    ap.add_argument("--gate-timeout", type=int, default=180)
    ap.add_argument("--limit", type=int, default=0, help="最多跑多少门（0=不限，调试用）")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    ap.add_argument("--write-plan", action="store_true",
                    help="落 temp/butler-inspect-plan.md")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    scope, scope_err = resolve_scope(args.scope)
    if scope_err:
        print("[FATAL] %s（rc=2）" % scope_err, file=sys.stderr)
        return 2
    if args.budget_secs <= 0 or args.gate_timeout <= 0:
        print("[FATAL] budget/gate-timeout 必须为正（rc=2）", file=sys.stderr)
        return 2

    r = inspect(scope, args.budget_secs, args.gate_timeout, args.limit)
    if args.write_plan:
        TEMP.mkdir(parents=True, exist_ok=True)
        out = TEMP / "butler-inspect-plan.md"
        out.write_text(render_plan(r), encoding="utf-8")
        r["plan_path"] = str(out.relative_to(ROOT))
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(render_plan(r))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
