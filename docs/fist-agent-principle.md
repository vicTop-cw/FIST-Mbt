---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 9f2a11add43fbf12a546606fb2b962ab_a957077ee5b211f1a9b8525400f8a581
    ReservedCode1: B9q67jve14d9+udf9yN/eaoK/vMbzioIwlJxu8Is1iWYMNHTeGknafDW4UZnXsvoDNc/6Hq6u2Fh2yRUAn6Q4kjSOMBhaFFb5Y7BWGXFG9ChrHllSGxaZI8LtGrZXSqSpFyqQSznSCgNTj9MzlX5mocTatvFtltuDkMhbLGBfGAd1F9SnoZD/anmT7U=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 9f2a11add43fbf12a546606fb2b962ab_a957077ee5b211f1a9b8525400f8a581
    ReservedCode2: B9q67jve14d9+udf9yN/eaoK/vMbzioIwlJxu8Is1iWYMNHTeGknafDW4UZnXsvoDNc/6Hq6u2Fh2yRUAn6Q4kjSOMBhaFFb5Y7BWGXFG9ChrHllSGxaZI8LtGrZXSqSpFyqQSznSCgNTj9MzlX5mocTatvFtltuDkMhbLGBfGAd1F9SnoZD/anmT7U=
---

# fist-agent 工作原理

> 基于 2026-11-21 仓库现状撰写。真源材料：
> `docs/plans/2026-11-21-fist-agent-service-platform.md`（设计与分期）、
> `reports/2026-11-21-agent-service-p0-report.md`（注册表与六工具）、
> `reports/2026-11-21-agent-service-p1-report.md`（常驻网关）、
> `scripts/fist_gateway.py`（网关实现）、`src/store/store_sqlite.mbt`（`agent_service` 表）。

## 1. fist-agent 是什么、在 fist-mbt 平台中的定位

**fist-agent 不是单个程序，而是 fist-mbt 平台的「Agent 服务化」能力面**（fist-agent-service-platform）：把任意 AI agent（atomcode、marvis、freebuff、codearts……）注册成一个**可被其他 agent / 脚本长期调用的常驻服务**。

它要解决的三个硬问题（plan §0）：

1. **任意 agent 可注册**——注册 = 身份登记 + 能力声明 + 执行通道绑定 + 暴露范围声明，与具体 agent 实现解耦；
2. **长期不中断**——常驻网关进程 + watchdog 守护自愈 + 心跳上报；客户端断开、网络波动、子进程偶发崩溃都不影响服务存活；
3. **显式中断才终止**——状态机 `running → draining → stopped` 只由 `agent_service_stop`（SIGTERM 信号路径）触发，没有其他隐式退出路径。

在平台中的位置：fist-mbt 的核心是 `fist serve`（MCP Server，197 工具，任务编排/拆解/验收），但它只讲 **stdio 传输、生命周期随 MCP 客户端断开而退出**。fist-agent 在其上加了一层：

```
任意 agent ──(注册)──► agent_service 注册表（agent_service 表）
任意 agent/脚本 ──(HTTP + API-key)──► 常驻网关 ──(stdio MCP)──► fist serve 子进程
```

即：**注册表管「谁存在」，网关管「活着且可达」**，底层仍是同一个 fist serve 引擎。注册即建独立命名空间库（`mstore.open(ns=service_id)`）并 `agent_acl_grant(can_write=true)` 授予 owner agent，多租户隔离沿用平台既有 ACL。

## 2. 服务注册与常驻网关的工作机制

### 2.1 agent_service 表（注册表）

由 `SqliteStore::create_schema` 基线建表（`src/store/store_sqlite.mbt`，随库迁移，fresh 库不缺表），核心字段：

| 字段 | 说明 |
|---|---|
| `service_id` | 主键，规范化自 name（`safe_ns` 同口径 `[A-Za-z0-9_-]`） |
| `owner_agent` | 注册者（`agent_fp(by)` 派生身份） |
| `capabilities` | 能力标签数组（JSON） |
| `transport` / `exposure` | 传输（mcp/cli/http）；暴露档位（local/lan/global） |
| `status` | 生命周期状态：`registered` / `running` / `draining` / `stopped` |
| `session_listen_addr` / `session_token` / `session_pid` / `session_last_heartbeat` | 常驻会话四件套，全部落库持久化 |

存储层方法：`agent_service_upsert`（幂等 UPSERT）/ `patch_session` / `touch_heartbeat` / `get` / `list` / `delete`；引擎层 `FistEngine::agent_service_*` 六个转发方法（内存后端降级为显式 `Err`），MCP 层暴露为六个工具：`agent_service_register` / `start` / `stop` / `status` / `list` / `revoke`。

注意字段口径与安全性：**`agent`/`owner_agent` 等身份是调用方自报字符串，服务端无法验证**（BUG-430/S1 同族公告）；`session_token` 是会话令牌，**API-key 只存 sha256 哈希不落盘**。

### 2.2 常驻网关（scripts/fist_gateway.py）

`fist serve` 是 stdio、随客户端断开而退出，所以**常驻由一个独立 Python 进程托管**（零新依赖：`http.server` / `sqlite3` / `subprocess`）。单进程职责：

- **托管子进程**：spawn `node cmd/cli.js serve`（stdio MCP，`FIST_DB_PATH` 透传），读/写循环桥接；
- **认证门**：请求须带 `X-API-Key` 头，网关比对 sha256 哈希（`--api-key` 参数或 `--api-key-file` 文件模式）；无 key → 401；lan 档裸奔启动直接拒绝（绑定 0.0.0.0 必须配 key）；per-key 令牌桶限流（默认 60/min，超限 429）；
- **暴露三档**：`local → 127.0.0.1` / `lan → 0.0.0.0`（需 key + 防火墙检查）/ `global → 0.0.0.0:443`（前置 TLS，未启用）；
- **审计**：`--audit-log` append-only 记 `mcp_call` / `auth_fail`；
- **模型自动路由**：默认自动加入模型路由配置（`--no-join-model-router` 可退出），条目落 `model-router-default.json` 的 `agent_services` 数组，`/v1/models` 与 `/v1/chat/completions` 面据此把外部模型请求路由到已注册服务。

### 2.3 /health 与 /mcp 端点

网关 HTTP 面（ThreadingHTTPServer，默认如 `127.0.0.1:18640`）：

| 端点 | 语义 |
|---|---|
| `GET /health` | 活体探针：返回 `{"alive":true,"service_id":...}`——最轻的存活判定，也是 e2e A1 的验收点 |
| `POST /mcp` | JSON-RPC 转发：认证 → 限流 → 写入子进程 stdin → 读回响应（e2e A2：`initialize → tools/list` 两次握手） |
| `GET /gateway/status` | running 服务清单 + 子进程存活 |
| `/v1/models`、`/v1/chat/completions` | OpenAI 兼容模型路由面 |

### 2.4 watchdog 心跳

两个独立线程循环：

- **watchdog_loop**：子进程崩溃 → 自动重启，退避 **1s / 5s / 30s 封顶**，恢复后回写新 `session_pid` / `listen_addr` 并置回 running；
- **heartbeat_loop**：每 **60s**（= 心跳 TTL 300s 的 1/5）调用一次 `svc_heartbeat` 刷新 `agent_service.session_last_heartbeat`。心跳 TTL 判活是平台既有口径（phi_accrual 判活族），网关只负责周期上报。

## 3. MCP 协议调用链路

```
客户端（任意 agent / 脚本 / 模型路由）
   │  POST /mcp  JSON-RPC {method:"tools/call", params:{name, arguments}}
   │  Header: X-API-Key
   ▼
常驻网关 fist_gateway.py
   │  1. 认证：sha256(API-key) 比对（无 key → 401）
   │  2. 限流：per-key 令牌桶（超限 → 429）
   │  3. 审计：mcp_call 落 append-only 日志
   │  4. S3 挑战透传：X-S3-Challenge 头注入工具参数（验签/nonce 消费留在 fist serve）
   ▼
fist serve 子进程（node cmd/cli.js serve，stdio MCP）
   ▼
工具执行（FistEngine → SqliteStore）
   ▼
结果沿原路返回：子进程 stdout → 网关 → HTTP 响应 JSON-RPC result
```

要点：

- **网关是纯转发层**：不解析、不缓存工具语义，只做认证/限流/审计/转发；真正的工具执行、命名空间 ACL、S3 验签全在 fist serve 引擎内完成；
- **客户端断开不影响服务**：网关与子进程是常驻的，HTTP 请求结束只结束这一次调用；
- **子进程崩溃不影响可用性**：watchdog 拉起新子进程后，同一 `/mcp` 端点自动恢复服务（e2e A5 验证 old_pid → new_pid）。

## 4. 服务生命周期管理

状态机（plan §3.3 唯一退出路径）：

```
                    agent_service_register（幂等 UPSERT，登记即建独立 ns 库 + ACL 授权）
                          │
                          ▼
                    registered  ──agent_service_start（对应 agent 手动调用）──►  running
                          │                                                        │
                     revoke 拒绝                                          ① agent_service_stop
                  （须先 stop）                                             或 SIGTERM/SIGINT
                          │                                                        ▼
                          └────────────────────────── restored ── watchdog    draining（拒新任务，≤30s）
                                                                                   │ 优雅退出
                                                                                   ▼
                                                                                stopped
                                                                                   │ 重新 start / revoke
```

各阶段：

- **注册（register）**：静态登记，幂等；自动 `mstore.open(ns=service_id)` 建独立命名空间库并 `agents_acl_grant(can_write=true)`（ACL 失败仅记录 `acl_granted=false` 不阻断）；**不拉起进程**，状态停留在 `registered`。
- **启动（start）**：**必须由对应 agent 手动调用**（定案 §1.3：禁止网关自动拉起无头 agent CLI）。start 把 `listen_addr`（按 exposure 三档映射）、`session_token`、`pid`、`last_heartbeat` 落库；实际进程由常驻网关托管（网关侧回写 `session_pid` 为真实子进程 pid，P4 已统一两侧语义）。
- **运行中自愈**：watchdog 退避重启子进程；心跳每 60s 刷新；重启后网关 `restore_running` 从注册表恢复托管（fist-mbt 进程重启恢复，白盒锁 `agent_service_wbtest.mbt` 有对应行为格）。
- **停止（stop）**：**唯一中断途径**。`running → draining`（拒新任务）→ 终止子进程 → `stopped`；draining 超过 30s 未优雅退出 → force 强杀（审计记录）。stop 后 session 清空（token 失效），注册行保留，可再次 start。
- **撤销（revoke）**：须先 stop，`running`/`draining` 状态拒绝；删除注册行，命名空间库与 ACL 保留。

当前落地态（plan 收口注记）：P0/P1/P2 🟢，P3 atomcode 已上线实弹（`svc-atomcode @ 127.0.0.1:18640`，local 档 + `--api-key-file`），P4 安全加固 🟡（审计 + S3 透传已落，global 档完整闭环待公网），P5 ⚪ 待公网环境。e2e 判据：`python scripts/blackbox/e2e_agent_gateway.py`（A1~A8，A5 watchdog 臂 posix only）。
*（内容由AI生成，仅供参考）*
