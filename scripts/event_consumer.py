#!/usr/bin/env python3
"""
event_consumer.py — P0 事件消费器雏形（轮询兜底模式）

轮询 event_log 表（consumed=0）→ 按 event_type 分派动作 → 标记 consumed=1。
动作分派（P0 雏形：提示级，不真拉起 agent——P1/P2 接真动作）：
  task_created   → 提示「可派单」（P1 接自动 claim/dispatch）
  status_changed → 提示「状态机推进」（P1 接父完成→子可领取；P2 接 PID 生命周期）

用法：
  python scripts/event_consumer.py              # 单次轮询（消费当前未消费事件）
  python scripts/event_consumer.py --loop       # 循环模式（500ms 间隔，Ctrl-C 停）
  python scripts/event_consumer.py --db PATH    # 指定 DB（默认 .fist-mbt/data/fist-mbt.db）
"""
import argparse
import sqlite3
import sys
import time
from datetime import datetime, timezone

POLL_INTERVAL_MS = 500  # 轮询间隔（近实时兜底；P3 mcp-watcher watch 升级后可降为零轮询）


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_unconsumed(con):
    """取未消费事件（按 event_id 升序，保证顺序）。"""
    return con.execute(
        "SELECT event_id, event_type, task_id, old_status, new_status, agent_pid, created_at "
        "FROM event_log WHERE consumed=0 ORDER BY event_id"
    ).fetchall()


def mark_consumed(con, event_ids):
    """标记事件已消费。"""
    if not event_ids:
        return
    placeholders = ",".join("?" * len(event_ids))
    con.execute(f"UPDATE event_log SET consumed=1 WHERE event_id IN ({placeholders})", event_ids)
    con.commit()


def dispatch(event_type, task_id, old_status, new_status, agent_pid, created_at):
    """动作分派（P0 雏形：提示级；P1/P2 接真动作）。"""
    ts = now_iso()
    if event_type == "task_created":
        # P1 接：自动 claim/dispatch（通知可用 agent / 自动认领）
        print(f"[{ts}] TASK_CREATED  {task_id} status={new_status} → 可派单（P1 接自动 claim/dispatch）")
    elif event_type == "status_changed":
        # P1 接：状态机推进（父完成→子可领取；submit→verify）
        # P2 接：agent_pid 变更 → T3 拉起 / T4 挂掉回滚续轮
        pid_note = f" pid={agent_pid}" if agent_pid else ""
        print(f"[{ts}] STATUS_CHANGED {task_id} {old_status}→{new_status}{pid_note} → 状态机推进（P1 接父子联动/P2 接 PID 生命周期）")
    else:
        print(f"[{ts}] UNKNOWN_EVENT {event_type} {task_id} → 忽略")


def poll_once(db_path, verbose=True):
    """单次轮询：消费当前未消费事件，返回消费数。"""
    con = sqlite3.connect(db_path)
    events = fetch_unconsumed(con)
    if not events and verbose:
        pass  # 静默（轮询兜底模式，无事件不刷屏）
    event_ids = []
    for ev in events:
        event_id, event_type, task_id, old_status, new_status, agent_pid, created_at = ev
        dispatch(event_type, task_id, old_status, new_status, agent_pid, created_at)
        event_ids.append(event_id)
    mark_consumed(con, event_ids)
    con.close()
    return len(event_ids)


def poll_loop(db_path):
    """循环模式：500ms 间隔轮询（Ctrl-C 停）。"""
    print(f"[{now_iso()}] event_consumer loop started (interval={POLL_INTERVAL_MS}ms, db={db_path})")
    try:
        while True:
            poll_once(db_path, verbose=False)
            time.sleep(POLL_INTERVAL_MS / 1000.0)
    except KeyboardInterrupt:
        print(f"\n[{now_iso()}] event_consumer loop stopped")


def main():
    parser = argparse.ArgumentParser(description="P0 event consumer (polling fallback)")
    parser.add_argument("--loop", action="store_true", help="loop mode (500ms interval)")
    parser.add_argument("--db", default=".fist-mbt/data/fist-mbt.db", help="DB path")
    args = parser.parse_args()

    if args.loop:
        poll_loop(args.db)
    else:
        n = poll_once(args.db)
        print(f"[{now_iso()}] consumed {n} event(s)")


if __name__ == "__main__":
    main()