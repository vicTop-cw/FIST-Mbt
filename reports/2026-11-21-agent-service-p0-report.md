---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 9f2a11add43fbf12a546606fb2b962ab_11f13a95e5b111f184bd52540072b1e8
    ReservedCode1: hQ4tWnht3Kh1ZytOD+QpDhxSnLYPpiBTE42czjOmLQprefUt5TfxAejsyj8UYa/HbMOUxTWvyFzSaEeF+9eTOfjeX45sdui7TRu19duLM0hk5tSgVmZ4VMLQJl2fICTW/WuatKYEw2ODgT5PAjsem+2nvYjdHr14B6CzlFJc5LPYl36/kJyXanj/ctc=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 9f2a11add43fbf12a546606fb2b962ab_11f13a95e5b111f184bd52540072b1e8
    ReservedCode2: hQ4tWnht3Kh1ZytOD+QpDhxSnLYPpiBTE42czjOmLQprefUt5TfxAejsyj8UYa/HbMOUxTWvyFzSaEeF+9eTOfjeX45sdui7TRu19duLM0hk5tSgVmZ4VMLQJl2fICTW/WuatKYEw2ODgT5PAjsem+2nvYjdHr14B6CzlFJc5LPYl36/kJyXanj/ctc=
---

# Agent 常驻服务平台 P0「注册表与生命周期」实施报告

- 日期：2026-11-21
- 定案依据：`output/fist-agent-service-platform-plan.md`（含 §1.2 工具语义表、§1.3 启动模式定案、§3.3 状态机、§4 暴露范围三档）
- 验收命令：`moon build` → **EXITCODE=0，0 Error / 22 Warning（均为既有 warning，无新增 error）**

## 1. 改动文件清单

| 文件 | 改动内容 |
|---|---|
| `src/store/store_sqlite.mbt` | ① `create_schema` 新增 `agent_service` 建表语句（紧跟 `agent_acl` 表之后）；② `clear()` DELETE 列表追加 `agent_service`；③ 文件末尾新增 `AgentServiceRecord` 结构体与 6 个方法：`agent_service_upsert` / `agent_service_patch_session` / `agent_service_touch_heartbeat` / `agent_service_get` / `agent_service_list` / `agent_service_delete` |
| `src/engine/engine.mbt` | 新增 `FistEngine::agent_service_*` 6 个转发方法（match `sqlite_store()`；内存后端返回 `Err("agent service 注册表仅 SQLite 后端可用")`） |
| `src/server/server.mbt` | 新增 6 个 MCP 工具（见 §2），插入于 `agent_register_key` 工具注册之前 |

未改动的既有约定：`MultiStore::safe_ns`（`[A-Za-z0-9_-]`）、`agent_fp` 身份口径、`schema(props, required)` 与 `get_str(args, key, default=...)` 调用规范、`instrumented_tool` 注册链。

## 2. 新工具清单（MCP 工具组 agent_service_*）

| 工具 | 参数 | 语义（严格按定案 §1.2 / §1.3） |
|---|---|---|
| `agent_service_register` | `name`(必填)、`capabilities`、`transport`(mcp/cli/http)、`exposure`(local/lan/global)、`machine_id`、`by` | 静态登记，幂等 UPSERT；**登记即创建独立命名空间**（`mstore.open(ns=service_id)` 独立 SQLite 库）并 `agents_acl_grant(can_write=true)` 授予 owner agent；不拉起进程 |
| `agent_service_start` | `service_id`(必填) | **由对应 agent 手动调用**（非网关自动拉起无头 CLI）；不 spawn 进程，仅登记会话：`listen_addr`（local→127.0.0.1 / lan→0.0.0.0 / global→0.0.0.0:443）、`session_token`（agent_fp 派生）、`pid`、`last_heartbeat` 全部落库持久化 |
| `agent_service_stop` | `service_id`(必填) | **唯一中断途径**：running→draining→stopped 两跳同步完成；停止后 session 清空（token 失效）；registered/stopped 状态拒绝；30s 未优雅退出 force 兜底由 P1 watchdog 承接 |
| `agent_service_status` | `service_id`(必填) | 查询常驻状态 / 心跳 / 暴露端点（完整注册行） |
| `agent_service_list` | `status_filter`(可选) | 全量注册表，支持按 registered/running/draining/stopped 过滤 |
| `agent_service_revoke` | `service_id`(必填) | 撤销注册（**须先 stop**，running/draining 拒绝）；删除注册行，保留命名空间库与 ACL |

## 3. 新增存储表 agent_service

```sql
CREATE TABLE IF NOT EXISTS agent_service (
  service_id            TEXT PRIMARY KEY,  -- 唯一，规范化自 name（safe_ns 同口径）
  owner_agent           TEXT,              -- agent_fp(by) 派生身份
  capabilities          TEXT,              -- ab_to_json 序列化能力标签数组
  transport             TEXT,              -- mcp / cli / http
  exposure              TEXT,              -- local / lan / global
  status                TEXT,              -- registered / running / draining / stopped
  session_listen_addr   TEXT,              -- 会话暴露端点
  session_token         TEXT,              -- 会话 token（持久化，stop 后清空）
  session_pid           INTEGER,           -- 会话进程 pid（P0 记录当前进程，P1 watchdog 接管）
  session_last_heartbeat TEXT,             -- 心跳时间（ISO）
  created_at            TEXT,
  updated_at            TEXT
);
```

## 4. 验收点

1. **编译零错误**：`moon build` EXITCODE=0（22 条既有 warning，无 Error）。
2. **表结构**：`create_schema` 含 `agent_service`；`clear()` 已纳入清理；AgentServiceRecord 结构体与方法齐备（upsert/patch_session/touch_heartbeat/get/list/delete）。
3. **生命周期语义**：
   - register 幂等（UPSERT），非法 name/transport/exposure 显式拒绝；
   - register 后 status=registered，**不会**自动 running（§1.3 定案）；
   - start 由对应 agent 手动调用，running 后重复 start 拒绝（"常驻不中断，仅显式 stop 可终止"）；
   - stop 是唯一中断途径：registered 拒绝（未运行）、running→draining→stopped 两跳、stopped 后 session_token 清空；
   - revoke 须先 stop，running/draining 拒绝。
4. **注册即授权**：register 创建独立命名空间库（`mstore.open`）并 `agents_acl_grant(can_write=true)`；ACL 失败仅记录 `acl_granted=false`（不阻断注册，P1 可改为强校验）。
5. **暴露范围三档**：start 按 exposure 映射 listen_addr（local→127.0.0.1 / lan→0.0.0.0 / global→0.0.0.0:443）。
6. **会话 token 持久化**：start 生成 token 落库，stop 清空；`agent_service_status` 可读回。

## 5. 遗留（P1 及后续承接）

- 30s force 强杀兜底、心跳守护与过期回收（P1 watchdog_tick）；
- 会话 token 改为随机化并支持轮换（当前为 agent_fp 派生，确定性可复现）；
- API-key 认证、per-key 限流、S3 挑战签名与 TLS（§4 网关层）；
- global 从 local 直升的护栏（§4 逐级升级策略）；
- register 的 ACL 授权失败可升级为强失败。
*（内容由AI生成，仅供参考）*
