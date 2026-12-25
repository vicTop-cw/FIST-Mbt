#!/usr/bin/env python3
"""patrol_trigger_daemon.py — 巡检触发主路径 + 定时兜底（owner「非轮询为主，轮询兜底」）。

背景（T0r785 ③ · PLAN_TRIGGER_ORCHESTRATION_20261224.md P2/T4）：
  旧形态 = `devco_patrol_cron.py` 每 2.5h 定时跑一轮 + pidfile 防重入。
  新形态 = 触发为主、定时兜底：
    触发器链（任务 publish/状态变更 → 事件 → 消费器；agent 退出 → T4 → trigger_next_round）
    产出**触发哨兵** `temp/patrol_trigger.json`（fist_gateway `_touch_patrol_trigger`
    在 submit/verify 成功点写、gateway_guardian 在重启/挂死检出点写，同一文件同一形状）。
  本 daemon 只做「哨兵 → 跑一轮巡检」，**不改变触发器链本身**；定时器降级为兜底：
  只有当一个兜底周期内**没有任何新哨兵**时才按周期跑一次，保证触发链断掉也不会停摆。

哨兵形状（与 fist_gateway._touch_patrol_trigger / gateway_guardian.touch_patrol_trigger 同源）：
  {"event": "gateway_submit", "service_id": "svc-freebuff",
   "ts": "2026-12-25T14:00:00", "debounce_s": 60}

用法：
  python scripts/patrol_trigger_daemon.py --once                 # 评估一次（cron/兜底入口同用）
  python scripts/patrol_trigger_daemon.py --loop                 # 常驻：哨兵变化即跑，无哨兵按兜底周期
  python scripts/patrol_trigger_daemon.py --selftest             # 判据自证（零网络、零外部依赖）

退出码：0 正常；1 判据/巡检命令失败；2 判据无法自证（自检异常）。
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TRIGGER = ROOT / "temp" / "patrol_trigger.json"
DEFAULT_PIDFILE = ROOT / "temp" / "patrol_trigger_daemon.pid"
DEFAULT_STATE = ROOT / "temp" / "patrol_trigger_daemon.state.json"
LOCK_STALE_SECS = 3 * 3600


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load_json(path: Path, default: dict) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else default
    except (OSError, json.JSONDecodeError):
        return default


def write_json_atomic(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def trigger_fingerprint(path: Path) -> str:
    """哨兵指纹 = mtime_ns + size；文件缺席 ⇒ 空串（不伪造指纹）。"""
    try:
        st = path.stat()
        return "%d:%d" % (st.st_mtime_ns, st.st_size)
    except OSError:
        return ""


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except (OSError, AttributeError):
        return False


def acquire_pidfile(path: Path) -> bool:
    """单实例锁：活 pid ⇒ 拒绝；死/陈旧锁 ⇒ 接管。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        try:
            old = int(path.read_text(encoding="utf-8").strip() or "0")
        except (OSError, ValueError):
            old = 0
        if pid_alive(old):
            return False
        try:
            if time.time() - path.stat().st_mtime < LOCK_STALE_SECS and old > 0:
                return False
        except OSError:
            pass
    path.write_text(str(os.getpid()), encoding="utf-8")
    return True


def release_pidfile(path: Path) -> None:
    try:
        if path.is_file() and path.read_text(encoding="utf-8").strip() == str(os.getpid()):
            path.unlink()
    except OSError:
        pass


def should_run(state: dict, fp: str, now_ts: float, fallback_secs: int) -> tuple:
    """判定本轮是否该跑巡检。返回 (run: bool, reason: str)。

    主路径：哨兵指纹变化 ⇒ trigger_changed（事件驱动）。
    兜底：距上次运行已超过 fallback_secs 且期间无新哨兵 ⇒ timer_fallback（定时兜底）。
    """
    if fp and fp != state.get("last_fp", ""):
        return True, "trigger_changed"
    last_run = float(state.get("last_run_ts", 0) or 0)
    if fallback_secs > 0 and now_ts - last_run >= fallback_secs:
        return True, "timer_fallback"
    return False, "idle"


def run_patrol(cmd: list, timeout_secs: int) -> tuple:
    """跑一轮巡检命令。返回 (ok, stdout_tail)。不经过 shell（argv 即字面量）。"""
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                              timeout=timeout_secs, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "spawn_failed: %s" % e
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode == 0, out.strip()[-800:]


def default_cmd() -> list:
    return [sys.executable, str(ROOT / "scripts" / "butler_patrol.py")]


def do_once(args, state_path: Path, state: dict) -> int:
    fp = trigger_fingerprint(Path(args.trigger))
    now_ts = time.time()
    run, reason = should_run(state, fp, now_ts, args.fallback_secs)
    result = {"assessed_at": now_iso(), "trigger_fp": fp, "reason": reason,
              "ran": False}
    if run:
        cmd = args.cmd if args.cmd else default_cmd()
        ok, tail = run_patrol(cmd, args.timeout_secs)
        state = {"last_fp": fp, "last_run_ts": now_ts, "last_reason": reason,
                 "last_ok": ok, "last_out": tail, "stamped_at": now_iso()}
        write_json_atomic(state_path, state)
        result.update({"ran": True, "ok": ok, "out": tail, "cmd": cmd})
    else:
        state["last_reason"] = reason
        state["stamped_at"] = now_iso()
        write_json_atomic(state_path, state)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if (not run or result.get("ok")) else 1


def do_loop(args, state_path: Path, state: dict) -> int:
    if not acquire_pidfile(Path(args.pidfile)):
        print(json.dumps({"error": "another patrol_trigger_daemon is running",
                          "pidfile": str(args.pidfile)}, ensure_ascii=False))
        return 0
    print(json.dumps({"daemon": "start", "pid": os.getpid(),
                      "trigger": str(args.trigger),
                      "poll_ms": args.poll_ms,
                      "fallback_secs": args.fallback_secs}, ensure_ascii=False))
    try:
        while True:
            fp = trigger_fingerprint(Path(args.trigger))
            now_ts = time.time()
            run, reason = should_run(state, fp, now_ts, args.fallback_secs)
            if run:
                ok, tail = run_patrol(args.cmd if args.cmd else default_cmd(),
                                      args.timeout_secs)
                state = {"last_fp": fp, "last_run_ts": now_ts, "last_reason": reason,
                         "last_ok": ok, "last_out": tail, "stamped_at": now_iso()}
                write_json_atomic(state_path, state)
                print(json.dumps({"at": now_iso(), "reason": reason, "ok": ok,
                                  "out": tail}, ensure_ascii=False))
            time.sleep(max(args.poll_ms, 100) / 1000.0)
    except KeyboardInterrupt:
        return 0
    finally:
        release_pidfile(Path(args.pidfile))


def selftest() -> int:
    import tempfile
    base = Path(tempfile.mkdtemp(prefix="patrol_daemon_st_", dir=str(ROOT / "temp")))
    trig = base / "patrol_trigger.json"
    st = 1000.0
    checks = 0
    try:
        # C1 无哨兵 + 上次刚跑过 ⇒ idle（定时兜底未到）
        trig.write_text("{}", encoding="utf-8")
        fp = trigger_fingerprint(trig)
        run, reason = should_run({"last_fp": fp, "last_run_ts": st}, fp, st + 10, 9000)
        assert run is False and reason == "idle", (run, reason)
        checks += 1
        # C2 哨兵指纹变化 ⇒ trigger_changed（事件驱动主路径）
        trig.write_text('{"event":"gateway_submit"}', encoding="utf-8")
        fp2 = trigger_fingerprint(trig)
        run, reason = should_run({"last_fp": fp, "last_run_ts": st}, fp2, st + 10, 9000)
        assert run is True and reason == "trigger_changed", (run, reason)
        checks += 1
        # C3 无新哨兵但超过兜底周期 ⇒ timer_fallback（定时兜底）
        run, reason = should_run({"last_fp": fp2, "last_run_ts": st}, fp2, st + 9001, 9000)
        assert run is True and reason == "timer_fallback", (run, reason)
        checks += 1
        # C4 变异对照：把指纹「改坏」成恒定值 ⇒ 哨兵变化再也检不出（证明 C2 的指纹检查承重）
        run, reason = should_run({"last_fp": "SAME"}, "SAME", st + 10, 9000)
        assert run is False, (run, reason)
        checks += 1
        # C5 run_patrol 真跑一个成功命令
        ok, tail = run_patrol([sys.executable, "-c", "print('patrol-ok')"], 30)
        assert ok and "patrol-ok" in tail, (ok, tail)
        checks += 1
        # C6 run_patrol 失败归因（非零退出）
        ok, _tail = run_patrol([sys.executable, "-c", "raise SystemExit(3)"], 30)
        assert ok is False
        checks += 1
        print("SELFTEST OK (checks=%d)" % checks)
        return 0
    except AssertionError as e:
        print("SELFTEST FAIL:", e)
        return 1
    except Exception as e:  # 判据自身坏了，绝不报绿
        print("SELFTEST ERROR:", repr(e))
        return 2
    finally:
        import shutil
        shutil.rmtree(base, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="巡检触发主路径 + 定时兜底 daemon")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true", help="评估一次（cron/兜底入口）")
    mode.add_argument("--loop", action="store_true", help="常驻：哨兵变化即跑，无哨兵按兜底周期")
    mode.add_argument("--selftest", action="store_true", help="判据自证（零网络）")
    ap.add_argument("--trigger", default=str(DEFAULT_TRIGGER), help="触发哨兵文件路径")
    ap.add_argument("--state", default=str(DEFAULT_STATE), help="状态文件路径")
    ap.add_argument("--pidfile", default=str(DEFAULT_PIDFILE), help="单实例 pidfile")
    ap.add_argument("--fallback-secs", type=int, default=9000,
                    help="定时兜底周期秒（默认 9000=2.5h，与旧 cron 同量级）")
    ap.add_argument("--poll-ms", type=int, default=1000, help="loop 轮询哨兵间隔毫秒（默认 1000）")
    ap.add_argument("--timeout-secs", type=int, default=1800, help="单轮巡检超时秒")
    ap.add_argument("--cmd", nargs="+", default=None,
                    help="巡检命令（argv；缺省 butler_patrol.py）")
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    state_path = Path(args.state)
    state = load_json(state_path, {})
    if args.once:
        return do_once(args, state_path, state)
    return do_loop(args, state_path, state)


if __name__ == "__main__":
    sys.exit(main())
