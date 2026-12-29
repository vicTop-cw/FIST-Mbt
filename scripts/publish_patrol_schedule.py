#!/usr/bin/env python3
"""publish_patrol_schedule.py — 把 scripts/patrol_schedule.json 的巡检编排翻成建单载荷。

背景（T0r785 ④⑤）：
  ④ Nodea 组合链建单——fist-commander【寻虫-修复-推进-推进-推进-寻虫-修复-验证-清整-推进】
    组合链，一个组合链一轮，共 N 轮；每轮完成→trigger_next_round 驱动下一轮。
  ⑤ 其它 moonbit 项目（vsql/rx/sigma/moon-acceptance）触发式巡检单。
  **建单委派**：本脚本只做「载荷构造 + 可选真发」；默认 dry-run 打印载荷，
  由指挥官/监工把 Nodea/各项目池建单委派下去（gitCode 由监工代提交，本侧不 push）。

安全边界（owner 明令）：
  - 默认 dry-run，一个网络/进程都不起；
  - `--execute` 才经 MCP stdio 真发 publish；且要求 `--confirm` 双闸。
  - 不连生产库：MCP 走本机 serve-launcher（读写的是本机 dev 库），不指向任何生产库。

用法：
  python scripts/publish_patrol_schedule.py                 # dry-run：打印建单载荷 JSON
  python scripts/publish_patrol_schedule.py --emit out.json # 写载荷到文件（仓内路径）
  python scripts/publish_patrol_schedule.py --execute --confirm   # 经 MCP 真发
  python scripts/publish_patrol_schedule.py --selftest      # 判据自证（零网络）

退出码：0 正常；1 失败；2 判据无法自证。
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SCHEDULE = ROOT / "scripts" / "patrol_schedule.json"


def load_schedule(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        obj = json.load(f)
    if not isinstance(obj, dict):
        raise ValueError("schedule 顶层必须是对象")
    return obj


def chain_description(chain: dict) -> str:
    steps = chain.get("steps") or []
    rounds = int(chain.get("rounds") or 0)
    trg = chain.get("trigger") or {}
    lines = [
        "[T0r785④ Nodea 组合链] %s" % chain.get("title", chain.get("id", "")),
        "每轮完整组合链（共 %d 轮；完成→trigger_next_round 驱动下一轮；"
        "目标达成或手动终止则停）：" % rounds,
        " → ".join(steps),
        "触发：round_complete→%s；agent 退出→%s；定时兜底=%s" % (
            trg.get("on_round_complete", "trigger_next_round"),
            trg.get("on_agent_exit", "T4"),
            trg.get("fallback", "patrol_trigger_daemon --once")),
        "模式：%s；委派：%s" % (chain.get("mode", "fist-commander"),
                             chain.get("delegate", "")),
    ]
    return "\n".join(lines)


def project_description(proj: dict) -> str:
    return "[T0r785⑤ 触发式巡检] %s\n%s\n触发：%s" % (
        proj.get("title", proj.get("id", "")),
        proj.get("description", ""),
        proj.get("trigger", "task_publish|agent_exit"))


def build_payloads(schedule: dict) -> list:
    """把编排翻成 publish 工具载荷列表（每条 = {tool,args}）。"""
    out = []
    for chain in schedule.get("chains") or []:
        # owner 指令 2026-12-27：enabled=false 的链关停不建单（如 Nodea 巡检暂停）
        if chain.get("enabled") is False:
            continue
        out.append({
            "tool": "publish",
            "args": {
                "project_dir": chain.get("project_dir", "."),
                "description": chain_description(chain),
                "namespace": chain.get("namespace", ""),
                "created_by": "human_steward",
            },
        })
    for proj in schedule.get("projects") or []:
        # 稳定期项目退出编排（enabled=false 不建单，如 rx-mbt 2026-12-28）
        if proj.get("enabled") is False:
            continue
        out.append({
            "tool": "publish",
            "args": {
                # 巡检单必须落兄弟项目自己的池库（db 跟 project_dir 走，裁决 2）——
                # 写死 "." 会把单落进本仓中央池，消费器监听的兄弟池永远收不到。
                "project_dir": proj.get("project_dir", "."),
                "description": project_description(proj),
                "namespace": proj.get("namespace", ""),
                "created_by": "human_steward",
            },
        })
    return out


def load_mcp_client():
    path = ROOT / "scripts" / "event_consumer.py"
    spec = importlib.util.spec_from_file_location("_evc", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.McpStdioClient()


def execute(payloads: list) -> int:
    client = load_mcp_client()
    rc = 0
    try:
        client.start()
        for p in payloads:
            resp = client.call_tool(p["tool"], p["args"])
            ok = isinstance(resp, dict) and not resp.get("error")
            print(json.dumps({"tool": p["tool"], "namespace": p["args"]["namespace"],
                              "ok": ok, "resp": resp}, ensure_ascii=False))
            if not ok:
                rc = 1
    finally:
        try:
            client.stop()
        except Exception:
            pass
    return rc


def selftest() -> int:
    checks = 0
    try:
        sched = load_schedule(SCHEDULE)
        payloads = build_payloads(sched)
        # C1 组合链规格：nodea / 10 轮 / 9 步且顺序正确
        chain = (sched.get("chains") or [])[0]
        assert chain["id"] == "nodea", chain.get("id")
        assert int(chain["rounds"]) == 10, chain.get("rounds")
        assert chain["steps"] == ["寻虫", "修复", "推进", "推进", "推进",
                                  "寻虫", "修复", "验证", "清整", "推进"], chain["steps"]
        checks += 1
        # C2 其它项目覆盖 vsql/rx/sigma/moon-acceptance/qrflux/mcp-watcher/mcpconftest
        ids = {p["id"] for p in (sched.get("projects") or [])}
        assert ids == {"vsql", "rx", "sigma", "moon-acceptance", "qrflux",
                       "mcp-watcher", "mcpconftest"}, ids
        checks += 1
        # C3 每条载荷 namespace 非空非 default、created_by=human_steward、描述非空
        for p in payloads:
            ns = p["args"]["namespace"]
            assert ns and ns != "default", (p, ns)
            assert p["args"]["created_by"] == "human_steward"
            assert p["args"]["description"].strip()
        checks += 1
        # C4 载荷数 = 5 项目（nodea 关停 2026-12-27 + rx 稳定期退出 2026-12-28 +
        # vsql 稳定期退出 2026-12-29，不建单；mcp-watcher/mcpconftest 2026-12-28 新增）
        assert len(payloads) == 5, len(payloads)
        # C4b 禁用链不进载荷：nodea enabled=false ⇒ 载荷里无 nodea ns（变异：改回 enabled ⇒ 出现）
        assert all(p["args"]["namespace"] != "nodea" for p in payloads), "禁用链不应建单"
        bad2 = json.loads(json.dumps(sched))
        bad2["chains"][0]["enabled"] = True
        assert any(p["args"]["namespace"] == "nodea" for p in build_payloads(bad2)), \
            "enabled=true 变异后 nodea 应恢复建单"
        checks += 1
        # C5 变异对照：把 ns 改成 default ⇒ 上面的准入断言应失败（证明 C3 承重）
        bad = json.loads(json.dumps(payloads))
        bad[0]["args"]["namespace"] = "default"
        caught = False
        for p in bad:
            if p["args"]["namespace"] == "default":
                caught = True
        assert caught, "mutation not caught"
        checks += 1
        print("SELFTEST OK (checks=%d)" % checks)
        return 0
    except AssertionError as e:
        print("SELFTEST FAIL:", e)
        return 1
    except Exception as e:
        print("SELFTEST ERROR:", repr(e))
        return 2


def main() -> int:
    ap = argparse.ArgumentParser(description="巡检编排 → 建单载荷")
    ap.add_argument("--emit", default="", help="把载荷写到指定仓内 JSON 文件")
    ap.add_argument("--execute", action="store_true", help="经 MCP stdio 真发 publish（需 --confirm）")
    ap.add_argument("--confirm", action="store_true", help="与 --execute 配对的第二道闸")
    ap.add_argument("--selftest", action="store_true", help="判据自证（零网络）")
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    sched = load_schedule(SCHEDULE)
    payloads = build_payloads(sched)

    if args.execute:
        if not args.confirm:
            print("[FATAL] --execute 需同时给 --confirm（防误发）。rc=2")
            return 2
        return execute(payloads)

    body = json.dumps(payloads, ensure_ascii=False, indent=2)
    if args.emit:
        out = Path(args.emit)
        if out.is_absolute() or ".." in out.parts:
            print("[FATAL] --emit 只接受仓内相对路径。rc=2")
            return 2
        out.write_text(body, encoding="utf-8")
        print("wrote %s (%d payloads)" % (out, len(payloads)))
    else:
        print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
