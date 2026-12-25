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

ACTUS_ROOT = r"E:\IDEProjects\AI\actus"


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
    pools = [
        ("FIST-Mbt", r"E:/IDEProjects/AI/FIST-Mbt/.fist-mbt/data/fist-mbt.db"),
        ("Nodea", r"E:/IDEProjects/AI/Nodea/.fist-mbt/data/Nodea.db"),
        ("vsql-mbt", r"E:/IDEProjects/AI/vsql-mbt/.fist-mbt/data/vsql-mbt.db"),
        ("rx-mbt", r"E:/IDEProjects/AI/rx-mbt/.fist-mbt/data/commander.db"),
        ("sigma-plan", r"E:/IDEProjects/AI/sigma-plan/.fist-mbt/data/fist-mbt.db"),
        ("moon-acceptance", r"E:/IDEProjects/AI/moon-acceptance/.fist-mbt/data/fist-mbt.db"),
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


def main():
    parser = argparse.ArgumentParser(description="巡检任务派发器（文件传参）")
    parser.add_argument("--ns", help="namespace")
    parser.add_argument("--task", help="task id")
    parser.add_argument("--cwd", help="working dir (forward slashes ok)")
    parser.add_argument("--prompt-file", help="prompt text file (UTF-8)")
    parser.add_argument("--vendor", default="deveco", help="actus vendor")
    parser.add_argument("--timeout", type=int, default=1200, help="timeout_s")
    parser.add_argument("--list", action="store_true", help="list pending tasks")
    args = parser.parse_args()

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