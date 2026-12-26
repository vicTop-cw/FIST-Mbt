---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 9f2a11add43fbf12a546606fb2b962ab_fb00c260e5b911f1a9b8525400f8a581
    ReservedCode1: RC6PPJ6mjkS7pATv3i5U8AJpH08Oics/mfRPcM8YY2gpbN9QPmxYgaKq2HODm5aPVhwCr0dP6Reg91wMl8Ms7NlIb66lS7fBnKtafu/aaDNXVHAUrVnPt7qVxtJtt2GdacffG2nGTWP9GPWNxnQPpkh9WH8fLYTCu3IvCenjOCRw/uuwv3MpBSQtZOg=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 9f2a11add43fbf12a546606fb2b962ab_fb00c260e5b911f1a9b8525400f8a581
    ReservedCode2: RC6PPJ6mjkS7pATv3i5U8AJpH08Oics/mfRPcM8YY2gpbN9QPmxYgaKq2HODm5aPVhwCr0dP6Reg91wMl8Ms7NlIb66lS7fBnKtafu/aaDNXVHAUrVnPt7qVxtJtt2GdacffG2nGTWP9GPWNxnQPpkh9WH8fLYTCu3IvCenjOCRw/uuwv3MpBSQtZOg=
---

# 网页版 Agent 常驻服务接入与部署指南

> 配套计划：`docs/plans/2026-11-21-web-model-agent-service.md`
> 适用：把网页版 AI（DeepSeek 网页版 / 腾讯元宝）接入 fist-mbt，作为可调用的常驻 Agent 服务，主打网页资源搜索。

## 1. 架构总览

```
客户端（fist-mbt / 任意 OpenAI 兼容客户端 / MCP 客户端）
        │  X-API-Key 认证（sha256 比对）
        ▼
fist_gateway 式网关 scripts/web_bridge.py（常驻 127.0.0.1:18645）
        │  /mcp（JSON-RPC 2.0）  /v1/models  /v1/chat/completions
        ▼
CDP 驱动（Chrome --remote-debugging-port=9222）
        │  Runtime.evaluate 注入 JS
        ▼
网页版 AI（https://chat.deepseek.com/ 或 https://yuanbao.tencent.com/）
```

- 网关：`scripts/web_bridge.py`（Python，依赖 requests / websockets）
- 注册：`agent_service_register(name=svc-webai, transport=mcp, exposure=local)`，命名空间 `ns=svc-webai`
- 路由：`model-router-default.json` 的 `agent_services` 已挂载 `svc-webai`
- 会话：`.fist-mbt/data/webai-session.json`（logged_in / provider / last_heartbeat）
- API-key：`.fist-mbt/data/svc-webai.apikey`（明文仅存此处，网关比对 sha256）
- 审计：`temp/gateway-svc-webai.log`（mcp_call / auth_fail / chat_completions）

## 2. 端口与文件

| 项 | 值 |
|---|---|
| 网关监听 | 127.0.0.1:18645（端口红线：勿用 18640/18641/18643/18644） |
| CDP 调试端口 | 9222 |
| 服务 ID | svc-webai |
| 版本 | 0.2.0 |

## 3. 部署步骤

### 3.1 一键启动（推荐）

```powershell
cd E:\IDEProjects\AI\FIST-Mbt
powershell -ExecutionPolicy Bypass -File scripts\start-svc-webai.ps1
```

脚本做的事：自检 → 杀掉 18645 旧进程 → 拉起网关（后台）→ 打印健康状态。

### 3.2 手动启动

```powershell
cd E:\IDEProjects\AI\FIST-Mbt
python scripts\web_bridge.py --selftest   # 8 项断言全过
python scripts\web_bridge.py --serve --port 18645 --provider deepseek --cdp-port 9222 --audit-log temp\gateway-svc-webai.log
```

常用参数：
- `--provider deepseek|yuanbao`：默认会话 provider
- `--offline`：仅起网关、不拉起调试 Chrome
- `--rate-limit N`：per-key 每分钟令牌数（默认 60）

### 3.3 首次登录（关键一步，需人工一次）

1. 确保调试 Chrome 已由网关拉起（`--cdp-port 9222`，profile 位于 `.fist-mbt\data\webai-chrome-profile`）。
2. 在调试 Chrome 中打开 `https://chat.deepseek.com/`（或元宝 `https://yuanbao.tencent.com/`），完成登录。
3. 登录态会保存在该 profile 中，之后网关重启无需再登录。
4. 验证登录态：`python scripts\web_bridge.py --selftest` 或直接调用 chat 工具。

> 说明：驱动层不依赖 playwright 硬抓 DOM，走 CDP 注入 JS + 真实浏览器渲染；登录会话完全由你自己掌控，不落任何凭据到 fist-mbt。

## 4. 客户端接入示例

### 4.1 MCP JSON-RPC（fist-mbt 路由同款）

```bash
# 健康检查
curl http://127.0.0.1:18645/health

# 认证（无 key 返回 401）
curl -X POST http://127.0.0.1:18645/mcp \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <svc-webai.apikey 内容>" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'

# 调用 chat 工具
curl -X POST http://127.0.0.1:18645/mcp \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <key>" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"chat","arguments":{"prompt":"用一句话介绍你自己"}}}'
```

工具面契约：
- `web_search(query, max_results?)` → title/url/snippet 列表
- `web_extract(url, question?)` → 提炼要点 + 来源
- `chat(prompt, history?)` → 网页版 AI 的回答

### 4.2 OpenAI 兼容端点（任意 OpenAI 客户端可直接接）

```
GET  /v1/models               → {"data":[{"id":"agent:http://127.0.0.1:18645/mcp",...}]}
POST /v1/chat/completions     → body: {"model":"svc-webai","messages":[{"role":"user","content":"..."}]}
```

认证同 MCP：`X-API-Key` 或 `Authorization: Bearer <key>`。

### 4.3 Python 调用（中文 prompt 推荐，规避 curl 编码坑）

```python
import json, urllib.request

key = open(r"E:\IDEProjects\AI\FIST-Mbt\.fist-mbt\data\svc-webai.apikey", encoding="utf-8").read().strip()
req = urllib.request.Request(
    "http://127.0.0.1:18645/mcp",
    data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                     "params": {"name": "chat", "arguments": {"prompt": "你好"}}}).encode(),
    headers={"Content-Type": "application/json", "X-API-Key": key},
)
print(json.load(urllib.request.urlopen(req, timeout=120)))
```

## 5. 运维

| 操作 | 命令 |
|---|---|
| 健康检查 | `Invoke-RestMethod http://127.0.0.1:18645/health`（alive + pid） |
| 看审计 | `Get-Content temp\gateway-svc-webai.log -Tail 20` |
| 重启 | `powershell -ExecutionPolicy Bypass -File scripts\start-svc-webai.ps1` |
| 换 provider | 用 `--provider yuanbao` 重启；或手动在调试 Chrome 打开元宝页面 |
| 清理登录态 | 删除 `.fist-mbt\data\webai-chrome-profile` 后重新登录 |

## 6. 故障排查

| 现象 | 原因与处理 |
|---|---|
| `401` | key 不匹配或未带 `X-API-Key`；核对 `.fist-mbt\data\svc-webai.apikey` |
| `429` | 超过 per-key 限流（默认 60/min），稍后重试或 `--rate-limit` 调大 |
| chat 返回「页面未找到输入框」 | 调试 Chrome 未打开目标站或未登录；按 3.3 登录一次 |
| `RemoteDisconnected` | 网关未起来或端口被占；先 `Get-NetTCPConnection -LocalPort 18645` 确认 |
| 根路径 GET 404 | 正常，网关只暴露 /health、/mcp、/v1/* |

## 7. 验收清单（P4 端到端）

- [ ] `python scripts\web_bridge.py --selftest` 8 项通过
- [ ] `/health` 返回 alive
- [ ] 无 key 调 `/mcp` 返回 401
- [ ] 带 key `tools/list` 返回 web_search / web_extract / chat
- [ ] `/v1/models` 返回 svc-webai 条目
- [ ] 登录 chat.deepseek.com 后 `chat` 工具返回真实回答
*（内容由AI生成，仅供参考）*
