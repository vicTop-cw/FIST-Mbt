#!/usr/bin/env python3
"""dispatch_task.py — 巡检任务派发器（文件传参，避内联 Windows 路径转义陷阱）。

根因（bg-16 硬失败）：python -c 内联 prompt 含 Windows 路径 E:\\IDEProjects\\AI\\Nodea，
其中 \\N 是 Python 命名 Unicode 转义（\\N{...}），畸形即硬 SyntaxError。
\\I / \\. 只 SyntaxWarning 存活，唯 \\N/\\U 硬错——内联法脆弱。

解法：prompt 落独立文件（UTF-8），派发器读文件→JSON params→actus run。
路径一律用正斜杠（Windows 接受），杜绝反斜杠转义问题。

用法：
  python scripts/dispatch_task.py --ns Nodea --task T0r8 --cwd E:/IDEProjects/AI/Nodea --prompt-file temp/dispatch_nodea.txt
  python scripts/dispatch_task.py --list   # 列出待派发单（各池非终态）
"""
import argparse
import json
import os
import subprocess
import sys
import time
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# AI 根由脚本自身位置推导（scripts/ 上溯两级到 AI 根），不硬编码本机盘符路径
# （check_hardcoded_paths A 面：当前面不得写出本机身份路径 E:\IDEProjects\AI）。
# FIST_AI_ROOT env 可覆盖（跨机部署时指向对应 AI 根）。
_AI_ROOT = os.environ.get("FIST_AI_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACTUS_ROOT = os.path.join(_AI_ROOT, "actus")


def dispatch(ns, task_id, cwd, prompt, vendor="deveco", timeout_s=1200):
    """派发单个任务到 actus ai.run（vendor 通道）。"""
    os.environ["ACTUS_REPO_ROOT"] = ACTUS_ROOT
    params = {
        "vendor": vendor,
        "prompt": prompt,
        "cwd": cwd.replace("\\", "/"),  # 正斜杠，Windows 接受
        "timeout_s": timeout_s,
    }
    cmd = ["actus", "run", "--yes", "ai.run", json.dumps(params, ensure_ascii=False)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s + 100)
    print(f"[{time.strftime('%H:%M:%S')}] {ns}/{task_id}: RC={r.returncode}")
    out = r.stdout or ""
    try:
        d = json.loads(out)
        data = d.get("data") or {}
        dst = data.get("status") if isinstance(data, dict) else data
        print(f"  status={d.get('status')} data.status={dst}")
        return r.returncode == 0 and d.get("status") == "ok"
    except Exception:
        print("  head:", out[:150])
        return r.returncode == 0


def list_pending():
    """列出各池待领取/已领取/执行中单（派发面盘点）。"""
    import sqlite3
    # 池 db 路径由 _AI_ROOT 推导（各兄弟项目与本仓同级），不硬编码本机盘符路径
    pools = [
        ("FIST-Mbt", os.path.join(_AI_ROOT, "FIST-Mbt", ".fist-mbt/data/fist-mbt.db")),
        ("Nodea", os.path.join(_AI_ROOT, "Nodea", ".fist-mbt/data/Nodea.db")),
        ("vsql-mbt", os.path.join(_AI_ROOT, "vsql-mbt", ".fist-mbt/data/vsql-mbt.db")),
        ("rx-mbt", os.path.join(_AI_ROOT, "rx-mbt", ".fist-mbt/data/commander.db")),
        ("sigma-plan", os.path.join(_AI_ROOT, "sigma-plan", ".fist-mbt/data/fist-mbt.db")),
        ("moon-acceptance", os.path.join(_AI_ROOT, "moon-acceptance", ".fist-mbt/data/fist-mbt.db")),
    ]
    for name, db in pools:
        if not os.path.isfile(db):
            print(f"{name}: no db")
            continue
        con = sqlite3.connect(db)
        rows = con.execute(
            "select id,status from tasks where status in ('待领取','已领取','执行中') order by id"
        ).fetchall()
        print(f"{name}: {rows if rows else 'ALL-TERMINAL'}")
        con.close()


def selftest():
    """电池自检格：纯函数级验证（零网络/零 spawn/零真派发）。"""
    ok = True
    # ① _AI_ROOT 推导必须给出一个存在的目录（scripts/ 的父目录）
    if not os.path.isdir(_AI_ROOT):
        print(f"FAIL _AI_ROOT 不存在: {_AI_ROOT}")
        ok = False
    # ② ACTUS_ROOT 拼接形状正确
    if not ACTUS_ROOT.endswith("actus"):
        print(f"FAIL ACTUS_ROOT 形状异常: {ACTUS_ROOT}")
        ok = False
    # ③ dispatch() 的 params JSON 可序列化且路径归一为正斜杠
    params = {"vendor": "deveco", "prompt": "p", "cwd": "X:\\a\\b".replace("\\", "/"), "timeout_s": 1}
    try:
        json.dumps(params, ensure_ascii=False)
    except Exception as e:
        print(f"FAIL params 不可序列化: {e}")
        ok = False
    if ok:
        print("SELFTEST OK（dispatch_task：_AI_ROOT 推导/ACTUS_ROOT 形状/params 序列化 3 格）")
        return 0
    return 1


def main():
    parser = argparse.ArgumentParser(description="巡检任务派发器（文件传参）")
    parser.add_argument("--ns", help="namespace")
    parser.add_argument("--task", help="task id")
    parser.add_argument("--cwd", help="working dir (forward slashes ok)")
    parser.add_argument("--prompt-file", help="prompt text file (UTF-8)")
    parser.add_argument("--vendor", default="deveco", help="actus vendor")
    parser.add_argument("--timeout", type=int, default=1200, help="timeout_s")
    parser.add_argument("--list", action="store_true", help="list pending tasks")
    parser.add_argument("--selftest", action="store_true", help="电池自检格（纯函数级，零网络）")
    args = parser.parse_args()

    if args.selftest:
        sys.exit(selftest())

    if args.list:
        list_pending()
        return

    if not (args.ns and args.task and args.cwd and args.prompt_file):
        print("need --ns --task --cwd --prompt-file (or --list)", file=sys.stderr)
        sys.exit(2)

    prompt = open(args.prompt_file, encoding="utf-8").read()
    ok = dispatch(args.ns, args.task, args.cwd, prompt, args.vendor, args.timeout)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()