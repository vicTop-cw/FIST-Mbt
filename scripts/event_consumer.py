#!/usr/bin/env python3
"""
event_consumer.py — 事件驱动任务编排消费器（P1：MCP 真动作）

轮询 event_log 表（consumed=0）→ 按 event_type 分派 → 调 MCP 工具做真动作 → 标记 consumed=1。

P1 动作（MCP stdio 真调用，非提示级）：
  task_created   → task_dispatch_hint（通知可用 agent 认领；不自动 claim——claim 需 assignee 身份）
  status_changed → parent_child_link（父任务已完成→子任务自动可领取提示）+ pid_lifecycle（P2 接）

MCP stdio 通道：Python 直接 spawn FIST-Mbt MCP server（node serve-launcher.cjs serve），
JSON-RPC 2.0 over stdin/stdout（无 mcp SDK，手动实现——已验证 initialize 可达）。

用法：
  python scripts/event_consumer.py              # 单次轮询
  python scripts/event_consumer.py --loop       # 循环模式（500ms 间隔）
  python scripts/event_consumer.py --dry-run    # 只打印动作不真调 MCP（测试用）
  python scripts/event_consumer.py --db PATH    # 指定 DB
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

POLL_INTERVAL_MS = 500
# MCP server 入口（serve-launcher.cjs serve；.mcp.json 配置同源）
MCP_SERVER_CMD = [
    "node",
    os.path.expandvars(r"%LOCALAPPDATA%\FIST-Mbt\serve-launcher.cjs"),
    "serve",
]
MCP_CWD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # FIST-Mbt 根


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── MCP stdio 客户端（最小实现，无 mcp SDK）──────────────────────────────

class McpStdioClient:
    """JSON-RPC 2.0 over stdio 最小 MCP 客户端。"""

    def __init__(self):
        self.proc = None
        self._reader_thread = None
        self._responses = {}  # id → response dict
        self._lock = threading.Lock()
        self._next_id = 1
        self._initialized = False

    def start(self):
        """Spawn MCP server + initialize。"""
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        self.proc = subprocess.Popen(
            MCP_SERVER_CMD,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            cwd=MCP_CWD,
        )
        self._reader_thread = threading.Thread(target=self._read_loop, daemon=True)
        self._reader_thread.start()
        # initialize 握手
        resp = self._request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "event-consumer", "version": "0.1"},
        })
        if resp and resp.get("result", {}).get("serverInfo"):
            self._initialized = True
            # initialized 通知（MCP 协议要求）
            self._notify("notifications/initialized", {})
        return self._initialized

    def _read_loop(self):
        """后台读 stdout 行，按 id 存入 _responses。"""
        try:
            for line in self.proc.stdout:
                txt = line.decode("utf-8", "replace").strip()
                if not txt:
                    continue
                try:
                    msg = json.loads(txt)
                except json.JSONDecodeError:
                    continue
                rid = msg.get("id")
                if rid is not None:
                    with self._lock:
                        self._responses[rid] = msg
        except Exception:
            pass

    def _send(self, obj):
        try:
            self.proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except Exception:
            pass

    def _request(self, method, params, timeout=10):
        """发请求等响应（按 id 匹配）。"""
        rid = self._next_id
        self._next_id += 1
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._lock:
                if rid in self._responses:
                    return self._responses.pop(rid)
            time.sleep(0.05)
        return None

    def _notify(self, method, params):
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def call_tool(self, tool_name, arguments, timeout=15):
        """调 MCP 工具。"""
        return self._request("tools/call", {"name": tool_name, "arguments": arguments}, timeout)

    def stop(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()


# ── 事件分派（P1：MCP 真动作）────────────────────────────────────────────

def _pool_route(db_path):
    """db_path → (namespace, cwd)——从 DB 路径推导项目路由（缺口②修复）。

    db_path 形态：.../<project>/.fist-mbt/data/<db> ⇒ project_dir = 上溯三级。
    namespace = basename(project_dir)（与建单 ns 一致：FIST-Mbt/Nodea/vsql-mbt/rx-mbt/sigma-plan/moon-acceptance）。
    cwd = project_dir（正斜杠，actus ai.run 工作目录）。
    """
    project_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(db_path))))
    namespace = os.path.basename(project_dir)
    cwd = project_dir.replace("\\", "/")
    # 中央 ns 独立库（T0r785⑤ 触发式巡检实测：ns 路由把巡检单落在
    # FIST-Mbt/.fist-mbt/data/<ns>.db）——namespace 取库文件名，cwd 路由到兄弟项目根
    #（存在时），使 actus 派发在正确项目内工作。主池 fist-mbt.db 与兄弟项目池走原推导。
    db_stem = os.path.splitext(os.path.basename(os.path.abspath(db_path)))[0]
    if namespace == "FIST-Mbt" and db_stem not in ("fist-mbt",):
        sibling = os.path.join(os.path.dirname(project_dir), db_stem)
        if os.path.isdir(sibling):
            namespace = db_stem
            cwd = sibling.replace("\\", "/")
    return namespace, cwd


# ── vendor 冷却韧性（解决「空转」——死 vendor 冷却期不派发，避免往挂掉的 vendor 空转浪费）──
# 根因（2026-12-25 诊断）：所有 AI CLI vendor 当前全废（DeepSeek 后端挂/trae Git 认证不通/OFM 限额尽），
# daemon 硬编码派发 deveco → 拉起 hang 的 deveco 空转（CPU 7.2s/24min 等待无 claim）→ 任务不拾取 + 资源浪费。
# 修复：vendor 冷却状态文件 + 派发前查冷却 + 派发后跟踪 claim（超时未 claim→vendor 进冷却）+ 冷却到期自动重试。
VENDOR_COOLDOWN_FILE = os.path.join(MCP_CWD, "temp", ".vendor_cooldown.json")
DISPATCH_PENDING_FILE = os.path.join(MCP_CWD, "temp", ".dispatch_pending.json")
VENDOR_COOLDOWN_SECS = 600       # 死 vendor 冷却 10min（到期自动重试，防永久弃用）
DISPATCH_CLAIM_TIMEOUT_SECS = 120  # 派发后 120s 未 claim → vendor 进冷却（判死）


def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception as e:
        print(f"[{now_iso()}] [WARN] save {path} failed: {e}", file=sys.stderr)


def vendor_in_cooldown(vendor):
    """vendor 是否冷却中（冷却期不派发，避免往死 vendor 空转）。"""
    cd = _load_json(VENDOR_COOLDOWN_FILE, {})
    until = cd.get(vendor, 0)
    return time.time() < until


def set_vendor_cooldown(vendor, secs=VENDOR_COOLDOWN_SECS):
    """设 vendor 冷却（派发空转/未 claim 判死；冷却到期自动重试）。"""
    cd = _load_json(VENDOR_COOLDOWN_FILE, {})
    cd[vendor] = time.time() + secs
    _save_json(VENDOR_COOLDOWN_FILE, cd)
    print(f"[{now_iso()}] [COOLDOWN] vendor={vendor} 冷却 {secs}s（派发空转/未 claim，任务留池待恢复）")


def record_dispatch(task_id, vendor, db_path, namespace):
    """记录派发（供 outcome 跟踪——超时未 claim→vendor 进冷却）。"""
    pending = _load_json(DISPATCH_PENDING_FILE, {})
    pending[task_id] = {"vendor": vendor, "time": time.time(), "db_path": db_path, "ns": namespace}
    _save_json(DISPATCH_PENDING_FILE, pending)


def check_dispatch_outcomes():
    """检查 pending 派发——超时未 claim→vendor 进冷却（防往死 vendor 空转）。

    对每个超时（>DISPATCH_CLAIM_TIMEOUT_SECS）的 pending 派发：查任务状态，
    仍「待领取」⇒ vendor 派发失败（空转）⇒ set_vendor_cooldown；已 claim ⇒ 移除 pending。
    """
    pending = _load_json(DISPATCH_PENDING_FILE, {})
    if not pending:
        return
    now = time.time()
    to_remove = []
    for task_id, info in list(pending.items()):
        age = now - info.get("time", 0)
        vendor = info.get("vendor", "?")
        db_path = info.get("db_path")
        ns = info.get("ns", "?")
        if age < DISPATCH_CLAIM_TIMEOUT_SECS:
            continue  # 未超时，继续等 claim
        # 超时——查任务是否被 claim（非「待领取」即 claim/执行中）
        claimed = False
        if db_path and os.path.isfile(db_path):
            try:
                con = sqlite3.connect(db_path)
                r = con.execute("select status from tasks where id=?", (task_id,)).fetchone()
                con.close()
                claimed = bool(r) and r[0] != "待领取"
            except Exception:
                pass
        if not claimed:
            set_vendor_cooldown(vendor)
            print(f"[{now_iso()}] [OUTCOME] {task_id} (ns={ns}) {age:.0f}s 未 claim → vendor={vendor} 进冷却")
        else:
            print(f"[{now_iso()}] [OUTCOME] {task_id} (ns={ns}) 已 claim ✓ vendor={vendor} 健康")
        to_remove.append(task_id)
    for tid in to_remove:
        del pending[tid]
    _save_json(DISPATCH_PENDING_FILE, pending)


def dispatch_task_created(_client, task_id, new_status, dry_run, db_path=None):
    """T1 任务新增 → 真触发拾取（触发式核心：真调 actus 派发 deveco claim，非仅打印提示）。

    owner 指令（2026-12-25「巡检全触发式非轮询」）：消费器是触发式派发器，不是提示器。
    任务 publish→触发器→event_log→消费器→**真调 actus ai.run 派发**→deveco claim→执行。
    actus 派发用 dispatch_task.py 同款（文件传参避 Windows 路径反斜杠-N 转义 + ACTUS_REPO_ROOT 必设）。
    db_path：池信息（缺口②修复——_pool_route 推导 namespace/cwd 正确路由到项目池）。
    dry_run：只打印不真派发（测试用）。
    """
    ts = now_iso()
    if dry_run:
        ns, cwd = _pool_route(db_path) if db_path else ("?", "?")
        print(f"[{ts}] [DRY] TASK_CREATED {task_id} ns={ns} → 真触发拾取（dry-run 不派发）")
        return
    # 真触发拾取：调 actus ai.run 派发 deveco claim 该任务（触发式主路径，缺口②修复正确路由）
    dispatched = _dispatch_via_actus(task_id, new_status, db_path)
    if dispatched:
        ns, cwd = _pool_route(db_path) if db_path else ("?", "?")
        print(f"[{ts}] TASK_CREATED {task_id} ns={ns} status={new_status} → 真触发拾取（actus 派发已发，deveco claim 中）")
    else:
        print(f"[{ts}] TASK_CREATED {task_id} → 真触发拾取失败（actus 派发未发，agent 下轮自领兜底）")


def _dispatch_via_actus(task_id, _new_status, db_path=None):
    """真调 actus ai.run 派发 deveco 拾取任务（触发式核心，缺口②修复正确路由 + vendor 冷却韧性）。

    返回 True=派发已发（actus 回执 ok），False=派发失败或 vendor 冷却中跳过。
    用 dispatch_task.py 同款机制：文件传参避 Windows 路径转义 + ACTUS_REPO_ROOT 必设。
    异步非阻塞：Popen 拉起 actus（不 wait——消费器不卡在派发上，deveco 异步 claim）。
    db_path：池信息（缺口②修复——_pool_route 推导 namespace/cwd，prompt 带正确 ns，cwd 路由到项目）。
    vendor 冷却韧性（解决空转）：派发前查冷却（死 vendor 冷却期不派发，任务留池）；
    派发后记录（供 check_dispatch_outcomes 跟踪——超时未 claim→vendor 进冷却）。
    """
    import subprocess
    # actus 根由脚本自身位置推导（scripts/ 上溯两级到 AI 根，再进 actus），不硬编码
    # 本机盘符路径（check_hardcoded_paths A 面）；FIST_AI_ROOT env 可覆盖。
    _ai_root_ec = os.environ.get("FIST_AI_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    actus_root = os.path.join(_ai_root_ec, "actus")
    actus_exe = os.environ.get("ACTUS_CLI") or "actus"
    vendor = "deveco"  # 主执行者（vendor 链下游 fist-auto/loomy 是模型端点非 AI CLI agent，暂不纳入自动 fallback）
    # 缺口②修复：从 db_path 推导正确 namespace/cwd（不再「namespace 待查」泛化）
    if db_path:
        namespace, cwd = _pool_route(db_path)
    else:
        namespace, cwd = "FIST-Mbt", MCP_CWD.replace("\\", "/")
    # vendor 冷却韧性：死 vendor 冷却期不派发（避免往挂掉的 vendor 空转浪费；任务留池待恢复）
    if vendor_in_cooldown(vendor):
        print(f"[{now_iso()}] [SKIP] {task_id} (ns={namespace}) vendor={vendor} 冷却中 → 不派发（任务留池，冷却到期自动重试）")
        return False
    # 防复发（2026-12-28）：任务非待领取（已暂停/已完成/已归档/不存在）不派发——
    # 事件可能因状态迁移残留（如暂停前已入队的 task_created），派了也 claim 不到。
    if db_path:
        try:
            _con = sqlite3.connect(db_path)
            _row = _con.execute("select status from tasks where id=?", (task_id,)).fetchone()
            _con.close()
            if _row is None or _row[0] != "待领取":
                print(f"[{now_iso()}] [SKIP] {task_id} (ns={namespace}) 状态={_row[0] if _row else '不存在'} ≠ 待领取 → 不派发")
                return False
        except Exception:
            pass  # 状态读不到不阻塞派发（保持旧行为，由 claim 侧 ACL/状态机兜底）
    # 派发 prompt：带正确 namespace + DB 路径，deveco 精准 claim 该项目池任务。
    # R3 诊断实证（agent 回执）：不显式指定 agent 时 agent 以自己的会话身份 claim
    # （指纹与 ACL 授权行 dd933e89f3bf546c 不一致）⇒ ACL 默认拒绝写。prompt 钉死
    # agent=deveco（ACL 已授权身份）+ 原文回报 claim 失败原因（便于下一轮诊断）。
    prompt = (f"用 fist-mbt MCP 工具 claim 任务 {task_id}（namespace={namespace}，状态待领取），"
              f"claim 的 agent 参数必须填 deveco。后执行巡检组合链。"
              f"若 claim 失败，把完整错误原文放进回复里。")
    params = {
        "vendor": vendor,
        "prompt": prompt,
        "cwd": cwd,  # 缺口②修复：路由到项目 cwd（非 FIST-Mbt 根泛化）
        "timeout_s": 600,  # 拾取派发短超时（claim 快，执行由 deveco 自管）
    }
    env = dict(os.environ)
    env["ACTUS_REPO_ROOT"] = actus_root
    env["PYTHONIOENCODING"] = "utf-8"
    # R2 诊断实证（2026-12-27）：agent 连接的 fist-mbt server 若无 FIST_DB_PATH，会路由到
    # 全局安装自己的数据目录（其 ns 库里是旧归档单，agent 回执「claim 要求状态[待领取]，
    # 当前是[已归档]」）⇒ claim 打不到项目中央库。注入 FIST_DB_PATH（BUG-90/122 同族：
    # DB 改道 env 是标准机制）⇒ agent 侧 server 的 ns 路由解析到中央 data 目录。
    env["FIST_DB_PATH"] = os.path.join(_ai_root_ec, ".fist-mbt", "data", "fist-mbt.db")
    try:
        # 异步非阻塞：Popen 拉起 actus（DEVNULL 输出，不 wait——消费器不卡派发）
        cmd = [actus_exe, "run", "--yes", "ai.run", json.dumps(params, ensure_ascii=False)]
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            cwd=cwd,  # 缺口②修复：Popen cwd 路由到项目（非 MCP_CWD 泛化）
            # Windows: DETACHED_PROCESS 让 actus 独立于消费器生命周期
            creationflags=subprocess.DETACHED_PROCESS if os.name == "nt" else 0,
        )
        if proc.pid > 0:
            # vendor 冷却韧性：记录派发（供 check_dispatch_outcomes 跟踪——超时未 claim→vendor 进冷却）
            record_dispatch(task_id, vendor, db_path, namespace)
            return True  # Popen 成功即派发已发（异步 claim）
        return False
    except Exception as e:
        print(f"[{now_iso()}] [WARN] actus dispatch failed: {e}", file=sys.stderr)
        return False


def dispatch_status_changed(client, task_id, old_status, new_status, agent_pid, dry_run, db_path=None):
    """T2 状态更新 → 父子联动 + PID 生命周期。"""
    ts = now_iso()
    pid_note = f" pid={agent_pid}" if agent_pid else ""
    if dry_run:
        print(f"[{ts}] [DRY] STATUS_CHANGED {task_id} {old_status}→{new_status}{pid_note}")
        return
    # P2 T3：agent_pid 非空且状态→执行中 ⇒ agent 拉起，PID 已绑（agents_set_pid 由 agent 侧调）
    if agent_pid and new_status == "执行中":
        print(f"[{ts}] STATUS_CHANGED {task_id} {old_status}→{new_status}{pid_note} → T3 agent 拉起（PID 已绑，agents_set_pid 由 agent 侧调）")
        return
    # P2 T4：agent_pid 非空且状态→已打回/待领取 ⇒ agent 退出，任务回滚（PID 生命周期事件驱动续轮）
    if agent_pid and (new_status == "已打回" or new_status == "待领取"):
        print(f"[{ts}] STATUS_CHANGED {task_id} {old_status}→{new_status}{pid_note} → T4 agent 退出回滚（PID 生命周期，续轮由消费器触发）")
        # P2 T4 续轮：巡检类任务——agent 退出即触发下一轮（非定时，事件驱动）
        trigger_next_round(client, task_id, dry_run, db_path)
        return
    # P4 长周期闭环：终态任务 → 链式驱动 + 终态检测
    if new_status in ("已完成", "已归档"):
        check_long_cycle_progress(client, task_id, new_status, dry_run)
        return
    else:
        print(f"[{ts}] STATUS_CHANGED {task_id} {old_status}→{new_status}{pid_note} → 状态机推进")


# ── P4：长周期任务闭环 ───────────────────────────────────────────────────

# 终态达成标记（deliverable 含此标记 ⇒ 长周期任务目标达成）
GOAL_REACHED_MARKER = "GOAL_REACHED"
# 手动终止标记（deliverable 含此标记 ⇒ 长周期任务被手动终止）
MANUAL_TERMINATE_MARKER = "MANUAL_TERMINATE"


def check_long_cycle_progress(client, task_id, _new_status, dry_run):
    """P4：长周期任务闭环——子任务链自动驱动 + 终态检测。

    长周期任务模式：T0（根）→ T0.1 → T0.2 → ... → T0.n（子任务链，depends_on 串联）。
    每步完成（status_changed→已完成）触发下一步自动推进（父完成→子可领取，P1 已接）。
    终态条件：
      - deliverable 含 GOAL_REACHED ⇒ 目标达成（长周期任务完成，停止驱动）
      - deliverable 含 MANUAL_TERMINATE ⇒ 手动终止（supervisor_kill_plan 已触发，停止驱动）
      - 无子任务待领取 ⇒ 链 exhausted（自然终态）

    消费器动作：
      - 父任务完成 + 有子任务待领取 → 驱动下一步（P1 task_list 已接，此处加链式提示）
      - deliverable 含终态标记 → 打印达成/终止信号（停止驱动）
      - 链 exhausted → 打印自然终态
    """
    ts = now_iso()
    if dry_run:
        print(f"[{ts}] [DRY] LONG_CYCLE {task_id} → 链式进度检查（P4）")
        return
    # MCP task_query 查该任务 deliverable（终态标记检测）
    resp = client.call_tool("task_query", {"task_id": task_id})
    deliverable = ""
    if resp and resp.get("result"):
        content = resp["result"].get("content", [])
        if content:
            deliverable = content[0].get("text", "")
    # 终态检测
    if GOAL_REACHED_MARKER in deliverable:
        print(f"[{ts}] LONG_CYCLE {task_id} → GOAL_REACHED（长周期任务达成，停止驱动）")
        return
    if MANUAL_TERMINATE_MARKER in deliverable:
        print(f"[{ts}] LONG_CYCLE {task_id} → MANUAL_TERMINATE（手动终止，停止驱动）")
        return
    # 链式进度：查子任务待领取（驱动下一步）
    resp2 = client.call_tool("task_list", {"namespace": "default", "status": "待领取"})
    if resp2 and resp2.get("result"):
        content2 = resp2["result"].get("content", [])
        txt2 = content2[0].get("text", "")[:80] if content2 else ""
        print(f"[{ts}] LONG_CYCLE {task_id} 完成 → 链式驱动下一步（MCP task_list: {txt2}）")
    else:
        print(f"[{ts}] LONG_CYCLE {task_id} 完成 → 链 exhausted（自然终态，无待领取子任务）")


def trigger_next_round(_client, task_id, dry_run, db_path=None):
    """P2 T4 + 打磨4 + 第350发修复：agent 退出 → 真接下一轮巡检（事件驱动）。

    承诺2 落地：巡检类任务从「定时」升级为「agent 进程退出事件触发下一轮」。
    第350发修复（悬空引用）：devco_patrol_cron.py 已被 Loomy Timer 迁出至 fist-models
    （f6b4ef7d5 仓职责归位——粮草类 cron 归 fist-models），本函数原 subprocess 调
    FIST-Mbt/scripts/devco_patrol_cron.py 已悬空（文件不存在，只降级「agent 下轮自接」）。
    改纯事件驱动 re-fire：重投 task_created 事件入 event_log → daemon 下轮 poll 消费
    → _dispatch_via_actus 重派发 → agent 续轮。全程在事件系统内（不依赖迁出的 cron 脚本），自足。

    事件驱动语义：agent 退出（T4 回滚）→ re-fire 事件 → daemon 重派发 → 续轮。
    兜底：daemon 未跑 → 任务留「待领取」池，等 fist-models cron 或手动触发。
    vendor 冷却保险：重派发受 vendor_in_cooldown 约束（死 vendor 不空转）。

    dry_run：只打印信号不真 re-fire（测试用）。
    """
    ts = now_iso()
    if dry_run:
        print(f"[{ts}] [DRY] NEXT_ROUND {task_id} → 续轮信号（agent 退出，事件驱动 re-fire；daemon 重派发）")
        return
    # 第350发修复：纯事件驱动续轮——重投 task_created 事件（daemon 下轮消费重派发）
    # 原实现调 devco_patrol_cron.py（已被 Loomy Timer f6b4ef7d5 迁出至 fist-models，悬空引用修复）
    try:
        # db_path 由 dispatch_status_changed 传入（正确池）；缺省回退主池
        target_db = db_path or os.path.join(MCP_CWD, ".fist-mbt", "data", "fist-mbt.db")
        con = sqlite3.connect(target_db, timeout=8)
        # 查任务当前状态（确认在待领取池，避免对未回滚任务重复 re-fire）
        row = con.execute("select status from tasks where id=?", (task_id,)).fetchone()
        if row and row[0] not in ("待领取", "已打回"):
            # 任务未回滚到待领取（可能已 claim/执行中）→ 不 re-fire（避免重复派发）
            con.close()
            print(f"[{ts}] NEXT_ROUND {task_id} → 跳过续轮（任务状态={row[0]}，非待领取回滚）")
            return
        # 重投 task_created 事件 → daemon 下轮 poll 消费 → _dispatch_via_actus 重派发（事件驱动续轮）
        con.execute("""INSERT INTO event_log (event_type, task_id, old_status, new_status, agent_pid, created_at, consumed)
            VALUES ('task_created', ?, '', '待领取', '', datetime('now'), 0)""", (task_id,))
        con.commit()
        con.close()
        print(f"[{ts}] NEXT_ROUND {task_id} → 续轮已 re-fire（task_created 事件注入，daemon 下轮重派发）")
    except Exception as e:
        print(f"[{ts}] NEXT_ROUND {task_id} → 续轮 re-fire 失败: {e}（任务留池待 cron/手动触发）")


# ── 主循环 ──────────────────────────────────────────────────────────────

def fetch_unconsumed(con):
    return con.execute(
        "SELECT event_id, event_type, task_id, old_status, new_status, agent_pid, created_at "
        "FROM event_log WHERE consumed=0 ORDER BY event_id"
    ).fetchall()


def mark_consumed(con, event_ids):
    if not event_ids:
        return
    ph = ",".join("?" * len(event_ids))
    con.execute(f"UPDATE event_log SET consumed=1 WHERE event_id IN ({ph})", event_ids)
    con.commit()


# event_log 清理阈值（已消费事件保留最近 KEEP_RECENT 条供审计，其余删除）
EVENT_LOG_KEEP_RECENT = 500


def cleanup_event_log(db_path, keep_recent=EVENT_LOG_KEEP_RECENT, dry_run=False):
    """打磨2：event_log 卫生——清理已消费事件（防累积）。

    策略：保留最近 `keep_recent` 条已消费事件（供审计/回溯），其余已消费事件删除。
    未消费事件（consumed=0）**永不清理**（消费器待处理）。
    触发：消费器每次 poll_once 后顺带清理（阈值触发，非每次全清——避免频繁 DELETE）。

    返回删除条数（dry_run 返回应删条数但不真删）。
    """
    con = sqlite3.connect(db_path)
    # 统计已消费事件总数
    total_consumed = con.execute(
        "SELECT count(*) FROM event_log WHERE consumed=1"
    ).fetchone()[0]
    if total_consumed <= keep_recent:
        con.close()
        return 0  # 未超阈值，不清理
    # 删除超出保留阈值的已消费事件（按 event_id 升序，保留最新的 keep_recent 条）
    to_delete = total_consumed - keep_recent
    if dry_run:
        con.close()
        return to_delete
    con.execute("""
        DELETE FROM event_log
        WHERE consumed=1
          AND event_id NOT IN (
            SELECT event_id FROM event_log
            WHERE consumed=1
            ORDER BY event_id DESC
            LIMIT ?
          )
    """, (keep_recent,))
    con.commit()
    deleted = con.execute("SELECT changes()").fetchone()[0]
    con.close()
    return deleted


def ensure_pool_schema(db_path):
    """中央 ns 独立库惰性补建触发面（2026-12-26 接线实测缺口）。

    ns 路由把巡检单落在 FIST-Mbt/.fist-mbt/data/<ns>.db，但发布路径建库时未带
    event_log 表与触发器 ⇒ 消费器 poll 报「no such table: event_log」，触发链断。
    本函数对缺表/缺触发器的池惰性补建（DDL 与主池逐字一致），幂等可重复调用。
    """
    con = sqlite3.connect(db_path)
    try:
        have = {r[0] for r in con.execute(
            "select name from sqlite_master where type in ('table','trigger')")}
        if "event_log" not in have:
            con.execute("""CREATE TABLE event_log (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                task_id TEXT NOT NULL,
                old_status TEXT DEFAULT '',
                new_status TEXT DEFAULT '',
                agent_pid TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                consumed INTEGER DEFAULT 0
            )""")
        if "trg_task_created" not in have:
            con.execute("""CREATE TRIGGER trg_task_created AFTER INSERT ON tasks
                BEGIN INSERT INTO event_log (event_type, task_id, old_status, new_status, agent_pid, created_at, consumed)
                VALUES ('task_created', NEW.id, '', NEW.status, '', NEW.created_at, 0); END""")
        if "trg_status_changed" not in have:
            con.execute("""CREATE TRIGGER trg_status_changed AFTER UPDATE OF status, assignee ON tasks
                BEGIN INSERT INTO event_log (event_type, task_id, old_status, new_status, agent_pid, created_at, consumed)
                VALUES ('status_changed', NEW.id, OLD.status, NEW.status, NEW.assignee, datetime('now'), 0); END""")
        con.commit()
    finally:
        con.close()


def poll_once(db_path, client, dry_run):
    ensure_pool_schema(db_path)
    con = sqlite3.connect(db_path)
    events = fetch_unconsumed(con)
    event_ids = []
    for ev in events:
        event_id, event_type, task_id, old_status, new_status, agent_pid, created_at = ev
        if event_type == "task_created":
            dispatch_task_created(client, task_id, new_status, dry_run, db_path)
        elif event_type == "status_changed":
            dispatch_status_changed(client, task_id, old_status, new_status, agent_pid, dry_run, db_path)
        else:
            print(f"[{now_iso()}] UNKNOWN {event_type} {task_id}")
        event_ids.append(event_id)
    mark_consumed(con, event_ids)
    con.close()
    # 打磨2：event_log 卫生——清理已消费事件（阈值触发，未消费永不清理）
    cleanup_event_log(db_path)
    return len(event_ids)


def poll_once_multi(db_list, client, dry_run):
    """多池扫描：对每个 DB 调 poll_once，汇总消费数（五项目触发式监听）。

    vendor 冷却韧性：每轮扫描后查派发结果（check_dispatch_outcomes）——
    超时未 claim 的派发 → vendor 进冷却（防往死 vendor 空转浪费）。
    """
    total = 0
    for db_path in db_list:
        try:
            total += poll_once(db_path, client, dry_run)
        except Exception as e:
            print(f"[{now_iso()}] [WARN] poll_once {db_path} failed: {e}", file=sys.stderr)
    # vendor 冷却韧性：查派发结果（超时未 claim→vendor 进冷却，防往死 vendor 空转）
    if not dry_run:
        try:
            check_dispatch_outcomes()
        except Exception as e:
            print(f"[{now_iso()}] [WARN] check_dispatch_outcomes failed: {e}", file=sys.stderr)
    return total


def poll_loop(db_list, client, dry_run):
    print(f"[{now_iso()}] consumer loop (interval={POLL_INTERVAL_MS}ms, dry_run={dry_run}, pools={len(db_list)})")
    try:
        while True:
            poll_once_multi(db_list, client, dry_run)
            time.sleep(POLL_INTERVAL_MS / 1000.0)
    except KeyboardInterrupt:
        print(f"\n[{now_iso()}] consumer loop stopped")


# ── P3：watchdog 文件监听模式（近实时零轮询）──────────────────────────────

def watch_loop(db_list, client, dry_run):
    """P3+#4：watchdog 多池监听 DB 文件变更 → 触发消费（近实时，五项目触发式）。

    每个 DB 路径独立 observer（监听各自 data/ 目录），事件触发对应池 poll_once。
    SQLite WAL 模式：监听 -wal/-shm 伴随文件（主文件 mtime 在 WAL 模式不变）。
    """
    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
    except ImportError:
        print(f"[{now_iso()}] watchdog NOT available — falling back to poll_loop", file=sys.stderr)
        poll_loop(db_list, client, dry_run)
        return

    observers = []
    for db_path in db_list:
        if not os.path.isfile(db_path):
            continue
        db_dir = os.path.dirname(os.path.abspath(db_path))
        db_name = os.path.basename(db_path)

        class DbEventHandler(FileSystemEventHandler):
            def __init__(self, _db_path, _db_name):
                self._db_path = _db_path
                self._db_name = _db_name
                self._last_fire = 0.0
                self._debounce_s = 0.1  # 100ms 防抖（SQLite WAL 多次写合并）

            def on_modified(self, event):
                # SQLite WAL 模式：写在 -wal 文件，主文件 mtime 不变——监听伴随文件
                base = os.path.basename(event.src_path)
                if not (base == self._db_name or base.startswith(self._db_name + "-wal") or base.startswith(self._db_name + "-shm")):
                    return
                now = time.time()
                if now - self._last_fire < self._debounce_s:
                    return  # 防抖窗口内不重复触发
                self._last_fire = now
                ts = now_iso()
                pool_name = os.path.basename(os.path.dirname(os.path.dirname(self._db_path))  )
                print(f"[{ts}] [WATCH] {pool_name} DB modified: {base} → consume events")
                try:
                    poll_once(self._db_path, client, dry_run)
                except Exception as e:
                    print(f"[{ts}] [WATCH] consume error: {e}", file=sys.stderr)

        observer = Observer()
        observer.schedule(DbEventHandler(db_path, db_name), db_dir, recursive=False)
        observer.start()
        observers.append(observer)
        pool_name = os.path.basename(os.path.dirname(os.path.dirname(db_path)))
        print(f"[{now_iso()}] watchdog: watching {pool_name} ({db_dir}/{db_name})")

    print(f"[{now_iso()}] watchdog mode: {len(observers)} pool(s) monitored (near-realtime, zero-poll)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        for obs in observers:
            obs.stop()
        print(f"\n[{now_iso()}] watchdog mode stopped")
    for obs in observers:
        obs.join()


def selftest():
    """电池自检格：纯函数级验证（零网络/零 spawn/零真派发）。"""
    import re as _re
    ok = True
    # ① now_iso() 输出 ISO 形状
    if not _re.match(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", now_iso()):
        print(f"FAIL now_iso 形状异常: {now_iso()}")
        ok = False
    # ② _pool_route 对假 db 路径返回 (namespace, cwd) 双字符串元组
    try:
        ns, cwd = _pool_route("X:/fake/proj/.fist-mbt/data/x.db")
        if not (isinstance(ns, str) and isinstance(cwd, str) and ns and cwd):
            print(f"FAIL _pool_route 返回形状异常: {(ns, cwd)!r}")
            ok = False
    except Exception as e:
        print(f"FAIL _pool_route 异常: {e}")
        ok = False
    # ③ 触发链标记常量非空（T4 续轮依赖）
    if not (GOAL_REACHED_MARKER and MANUAL_TERMINATE_MARKER):
        print("FAIL 触发链标记常量为空")
        ok = False
    # ④ 中央 ns 独立库路由（T0r785⑤ 接线实测形态）：ns 取库文件名，cwd 路由兄弟项目根
    import tempfile
    with tempfile.TemporaryDirectory() as t4:
        root4 = os.path.join(t4, "FIST-Mbt")
        os.makedirs(os.path.join(root4, ".fist-mbt", "data"))
        os.makedirs(os.path.join(t4, "vsql-mbt"))
        ns4, cwd4 = _pool_route(os.path.join(root4, ".fist-mbt", "data", "vsql-mbt.db"))
        if ns4 != "vsql-mbt" or not cwd4.replace("\\", "/").endswith("vsql-mbt"):
            print(f"FAIL 中央 ns 库路由异常: ns={ns4} cwd={cwd4}")
            ok = False
        # 变异对照：兄弟项目目录不存在 ⇒ 回落主推导（ns=仓根名）
        ns5, cwd5 = _pool_route(os.path.join(root4, ".fist-mbt", "data", "no-such.db"))
        if ns5 != "FIST-Mbt":
            print(f"FAIL 无兄弟目录时回落异常: ns={ns5}")
            ok = False
    if ok:
        print("SELFTEST OK（event_consumer：now_iso/_pool_route/标记常量/中央库路由+回落 5 格）")
        return 0
    return 1


def main():
    parser = argparse.ArgumentParser(description="Event-driven task orchestration consumer (P1-P3: MCP real actions + watchdog)")
    parser.add_argument("--loop", action="store_true", help="poll loop mode (500ms interval)")
    parser.add_argument("--watch", action="store_true", help="watchdog mode (near-realtime, zero-poll, P3)")
    parser.add_argument("--dry-run", action="store_true", help="print actions without MCP calls")
    # 多池监听（owner 指令：五项目触发式巡检）——--db 可重复指定多路径；缺省扫五项目池
    parser.add_argument("--db", action="append", default=None,
                        help="DB path (repeatable for multi-pool; default: scan all five project pools)")
    parser.add_argument("--selftest", action="store_true", help="电池自检格（纯函数级，零网络）")
    args = parser.parse_args()

    if args.selftest:
        sys.exit(selftest())

    # 五项目池默认路径：FIST-Mbt 主池 + 四巡检项目中央 ns 独立库
    # （2026-12-26 接线实测：ns 路由把巡检单落在 FIST-Mbt/.fist-mbt/data/<ns>.db，
    # 兄弟项目池路径监听不到中央库里的触发式单——四项目条目改指中央 ns 库。）
    # Nodea 池 2026-12-27 owner 指令巡检暂时关停，不监听（恢复时把
    # _ai_parent/Nodea/.fist-mbt/data/Nodea.db 加回本清单）。
    _ai_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 仓根
    _ai_parent = os.path.dirname(_ai_root)  # AI 根（兄弟项目所在目录）
    default_dbs = [
        os.path.join(_ai_root, ".fist-mbt", "data", "fist-mbt.db"),          # FIST-Mbt 主池
        os.path.join(_ai_root, ".fist-mbt", "data", "vsql-mbt.db"),          # vsql-mbt（中央 ns 库）
        os.path.join(_ai_root, ".fist-mbt", "data", "rx-mbt.db"),            # rx-mbt（中央 ns 库）
        os.path.join(_ai_root, ".fist-mbt", "data", "sigma-plan.db"),        # sigma-plan（中央 ns 库）
        os.path.join(_ai_root, ".fist-mbt", "data", "moon-acceptance.db"),   # moon-acceptance（中央 ns 库）
        os.path.join(_ai_root, ".fist-mbt", "data", "qrflux.db"),            # qrflux（中央 ns 库，2026-12-27 新增）
        os.path.join(_ai_root, ".fist-mbt", "data", "mcp-watcher.db"),       # mcp-watcher（中央 ns 库，2026-12-28 新增）
        os.path.join(_ai_root, ".fist-mbt", "data", "mcpconftest.db"),       # mcpconftest（中央 ns 库，2026-12-28 新增）
    ]
    # 只保留存在的 DB（避免监听不存在的池报错）
    db_list = [p for p in (args.db or default_dbs) if os.path.isfile(p)]
    if not db_list:
        db_list = [os.path.join(_ai_root, ".fist-mbt", "data", "fist-mbt.db")]  # 兜底主池
    print(f"[{now_iso()}] monitoring {len(db_list)} pool(s): {[os.path.basename(os.path.dirname(os.path.dirname(p))) for p in db_list]}")

    client = None
    if not args.dry_run:
        client = McpStdioClient()
        if not client.start():
            print("[WARN] MCP server init failed — falling back to dry-run", file=sys.stderr)
            args.dry_run = True
        else:
            print(f"[{now_iso()}] MCP client connected (fist-mbt stdio)")

    try:
        if args.watch:
            watch_loop(db_list, client, args.dry_run)
        elif args.loop:
            poll_loop(db_list, client, args.dry_run)
        else:
            n = poll_once_multi(db_list, client, args.dry_run)
            print(f"[{now_iso()}] consumed {n} event(s) across {len(db_list)} pool(s)")
    finally:
        if client:
            client.stop()


if __name__ == "__main__":
    main()