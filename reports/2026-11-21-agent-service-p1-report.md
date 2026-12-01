---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 9f2a11add43fbf12a546606fb2b962ab_12af0f1de5b111f1a9b8525400f8a581
    ReservedCode1: l0E2sijuvxZKFwH+8arxStjLzRzgjviA4vfBwCvys6V3CcDvQUY+V3HZKGSx6cObDaUsUQgVITPF0KnOLpTac1nvQqnwcY3DddiRsc8hKvN4uYpWrm4ex2sgWx6f4r2m4P9wm3aCBl9IkjiAFxtX8xD6Z8u1ljvO0dvr26nxVE/SANiI48Ks/GXvDPA=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 9f2a11add43fbf12a546606fb2b962ab_12af0f1de5b111f1a9b8525400f8a581
    ReservedCode2: l0E2sijuvxZKFwH+8arxStjLzRzgjviA4vfBwCvys6V3CcDvQUY+V3HZKGSx6cObDaUsUQgVITPF0KnOLpTac1nvQqnwcY3DddiRsc8hKvN4uYpWrm4ex2sgWx6f4r2m4P9wm3aCBl9IkjiAFxtX8xD6Z8u1ljvO0dvr26nxVE/SANiI48Ks/GXvDPA=
---

# FIST-Mbt Agent Service Platform — P1「常驻网关」实施报告

- 日期：2026-11-21
- 阶段：P1「常驻网关」（P0「注册表与生命周期」已完成）
- 状态：✅ 完成，E2E 全部通过（网关层 10/10、进程层 6/6），`moon build` 0 Error

## 一、改动文件清单

| 文件 | 类型 | 说明 |
|---|---|---|
| `scripts/fist-gateway.py` | 新增（约 717 行） | 常驻网关主脚本：HTTP/SSE 转发 + 内置服务 watchdog + 启动恢复 running |
| `scripts/fist-gateway-supervisor.ps1` | 新增（51 行，纯 ASCII） | 网关进程层守护：检测 fist-gateway.py 退出后自动重启（退避 1s/5s/30s） |
| `src/store/store_sqlite.mbt` 等 | P0 已落地 | P1 复用，未改动 moon 源码 |

> 注：supervisor 脚本须保持纯 ASCII 编码，PowerShell 5.1 默认按 GBK 解析无 BOM 的 UTF-8 中文会导致语法错误（ParserError: MissingArrayIndexExpression），曾踩坑并已修复。

## 二、架构与网关启动流程

```
┌─────────────────────────────────────────────────────────────┐
│ scripts/fist-gateway-supervisor.ps1（进程层 watchdog）         │
│   检测 gateway 进程退出 → 退避 1s/5s/30s → Start-Process 拉起   │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ scripts/fist-gateway.py [port]（常驻网关，单进程）              │
│  ┌─ HTTP/SSE 端点（复用 run_fist_mbt_http.py 转发模式）         │
│  │   GET  /health → {"status":"ok"}                          │
│  │   GET  /gateway/status → running 服务 + gateway_child_alive │
│  │   POST /svc/{service_id}/mcp        （JSON-RPC，token 校验） │
│  │   GET  /svc/{service_id}/events     （SSE 流，15s 心跳）    │
│  │   GET  /svc/{service_id}/tools       │ POST /svc/{id}/tools/{name}/call │
│  ├─ RegistryDB：读写主库 agent_service 表（心跳/回写 pid/恢复）  │
│  ├─ ServiceHost：每 running 服务一个 stdio MCP 子进程           │
│  │    spawn `node cmd/cli.js serve`（FIST_DB_PATH 透传主库）    │
│  └─ Gateway：restore_running / watchdog_tick / status / shutdown│
└──────────────────────────┬──────────────────────────────────┘
                           ▼
             stdio 子进程：node cli.js serve（namespace=service_id）
```

**启动命令**
```powershell
# 手动启动（推荐经 supervisor 守护）
python scripts\fist-gateway.py 3137
# 或进程层守护启动
powershell -ExecutionPolicy Bypass -File scripts\fist-gateway-supervisor.ps1 -Port 3137
```

**环境变量**
| 变量 | 默认 | 说明 |
|---|---|---|
| `FIST_GATEWAY_DB` | 探测主库 | 根目录 fist-mbt.db → .fist-mbt/data/fist-mbt.db |
| `FIST_GATEWAY_TICK_SEC` | 10 | watchdog 周期 tick 间隔 |
| `FIST_GATEWAY_TTL_SEC` | 300 | 心跳 TTL（§3.2） |
| `FIST_GATEWAY_ALLOW_INSECURE` | 空 | =1 时 lan/global 档跳过网关层认证（开发开关） |
| `FIST_GATEWAY_WAIT_SEC` | 600 | 子进程 JSON-RPC 等待超时 |

启动时 `restore_running()` 遍历注册表 `status='running'` 的行（P0 已持久化 session_token / last_heartbeat / pid），逐服务 spawn 子进程并回写真实监听地址与子进程 pid。

## 三、守护流程（三层）

1. **服务子进程层**（fist-gateway.py 内置 `watchdog_tick`，每 TICK_SEC 周期）：
   - 遍历 `running_services()`，`host.alive()` 判定子进程存活；
   - 存活 → `touch_heartbeat` 刷新 `session_last_heartbeat`（等价 `svc_heartbeat` 语义）；
   - 心跳超 TTL 但进程存活 → 仅 log 标记异常**不终止**（§3.1，无超时自杀）；
   - 进程被杀/崩溃 → `ensure_service` 自动拉起（fail_count 退避 1s/5s/30s），成功后 `_publish(restarted)` 并恢复 running。
2. **网关进程层**（supervisor.ps1）：检测 `fist-gateway.py` 进程消失后自动重启（退避 1s/5s/30s 防抖动）；新网关启动时按注册表恢复所有 running 服务。
3. **客户端断开不退出**：SSE 断开仅终止 HTTP 请求处理，ServiceHost 子进程与网关均不退出（E2E 已验证）。

## 四、验收点与结果

| # | 验收点 | 结果 |
|---|---|---|
| 1 | `python -m py_compile scripts/fist-gateway.py` | ✅ PY_OK |
| 2 | `moon build` 编译零错误（P1 未改 moon 源码，确认无回归） | ✅ EXITCODE=0，0 Error / 22 Warning（既有） |
| 3 | `temp/p1_gateway_e2e.py` 网关层 E2E（注册→start→恢复托管→token 转发→SSE 断开存活→杀子进程自动拉起→清理） | ✅ 10 PASS / 0 FAIL |
| 4 | `temp/p1_gateway_supervisor_e2e.py` 进程层 E2E（杀网关→端口不可达→supervisor 拉起→恢复 running） | ✅ 6 PASS / 0 FAIL |

E2E 关键证据：
- start → running，返回 session_token（16 位），listen_addr 127.0.0.1:0；
- 网关恢复托管后回写 `session_listen_addr=127.0.0.1:3180`、`session_pid=<真实子进程 pid>`；
- 无 token 请求 `/svc/verify/mcp` 返回 401；带 token 转发成功（agent_service_status 返回 running）；
- 杀服务子进程后 watchdog 拉起新子进程（old_pid → new_pid，alive=True）；
- 杀网关进程后端口不可达，supervisor 拉起新网关并恢复 verify 为 running。

## 五、遗留项（P2+）

- lan/global 档的 API-key 认证、per-key 限流（复用 `cost_budget_check`）、S3 挑战签名（`agent_issue_challenge`）与 HTTPS TLS1.2+ 属网关层职责，P1 以 `FIST_GATEWAY_ALLOW_INSECURE` 开发开关放行并打日志；
- local→lan→global 逐级升级校验；
- 服务暴露能力发现（capabilities 路由）与全局 API-key 发放机制。
*（内容由AI生成，仅供参考）*
