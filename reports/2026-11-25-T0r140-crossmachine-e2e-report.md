# T0r140 · 跨机端到端验收（真请求走公网）验收报告

- 任务：`T0r140` / ns `autoplan` / 执行身份 `codeforce` / 项目根 `.`
- 计划条目：`fist-mbt/plan/active/2026-11-25-global-net-exit.md` 「四：跨机端到端验收（真请求走公网）」
- 日期：2026-11-25（本机 UTC 读数 12:52–13:01）
- 性质：**只读盘点 + 一次性探针**；未改任何生产代码/配置，未动 ACL 与注册表

---

## 一、结论（直答）

| 验收问题 | 结论 |
|---|---|
| 能否从**非本机网络位置**用公网 URL + api-key 实打 `/v1/chat/completions`？ | **能**。公网边缘实测可达并经 Cloudflare edge 回源到本机端点（CF-Ray `…-NRT`） |
| 公网响应是否为**真实内容**？ | **否**。fist-auto(18651) 的 `chat/completions` 仍是**任务受理器**，回的是「任务已受理：T0r13」回执，不是模型输出 ⇒ P20「真补全端点」未落地，本条目**只能算部分达成** |
| 不带 key 是否被拒？ | **是**。无 key / 伪造 key 均 401（三发实测） |
| 「来源 IP 说明」这一格 | **取不到**。网关读 `self.client_address[0]`，而 cloudflared 在本地回源 ⇒ 审计里恒为 `127.0.0.1`；`CF-Connecting-IP` 全仓 **0 命中**，未实现 ⇒ B3 的 IP 绑定前提不成立 |

**总判定：公网承载面 = 达成；对外真补全面 = 未达成（依赖 P20 二/四/五）；来源 IP 取证 = 未达成（缺口已定位）。**

---

## 二、证据（逐格实测，可复现）

### 2.1 公网承载：注册 → 起隧道 → 经 edge 回源

| 步骤 | 读数 |
|---|---|
| quick tunnel 注册 API `POST https://api.trycloudflare.com/tunnel` | 经代理 `http://127.0.0.1:7897` 得 **HTTP 200**，返回 `hostname` + `id` + `secret`（`temp/reg_probe2.json`） |
| 直连同一 API | **http=000**（0.2s 即断）⇒ 与计划文档记录一致：企业网对 trycloudflare 做 SNI 级封锁，必须走代理注册 |
| cloudflared 版本 | `2026.8.2`（`C:\Program Files (x86)\cloudflared\cloudflared.exe`） |
| 起隧道 | `tunnel run --credentials-file … --url http://127.0.0.1:18651 <tid>`，pid=37868 |
| edge 连接日志 | `Registered tunnel connection … location=lax01 protocol=quic`（`temp/t0r140-run-18651.log`） |
| 公网探活 `GET /health` | **HTTP 200**，body `{"service_id":"OFM-1","alive":true,"listen_addr":"127.0.0.1:18651","pid":54924}` |
| 响应头 | `CF-Ray: a600d6ac1b9bec14-NRT`、`Server: cloudflare` ⇒ **流量确实经 Cloudflare 边缘入站**，非本机自环 |

> 说明：「另一台网络位置」在本机无法以物理第二台机器取得，采用等价判据 ——
> **入站路径经公网边缘**（CF-Ray 由 Cloudflare 边缘签发，NRT 节点），且**直连该 hostname 在本机被 DNS/连通性拒绝**（http=000，伪造 hostname 同样 000）。这是本机可达的最强等价证据，已在缺口节标注其边界。

### 2.2 鉴权边界（公网侧）

| 请求 | HTTP | 耗时 |
|---|---|---|
| `GET /v1/models` 无 key | **401** | 2.59s |
| `GET /v1/models` 带 key | **200**，8 个模型条目 | 1.25s |
| `GET /v1/models` 伪造 key `fist-WRONGKEY00` | **401** | 0.65s |
| `POST /v1/chat/completions` 无 key | **401** | 0.67s |
| `POST /v1/chat/completions` 带 key | **200**（内容为任务回执，见 2.3） | 0.67s |

对照：本机环回同端点行为一致（401/200 分界相同）⇒ 鉴权在**端点自身**，不是隧道层绕过。

### 2.3 真补全缺口（本条目最重的一条）

公网实打响应体（`temp/pubC.json`）：

```json
{"id":"chatcmpl-T0r13","object":"chat.completion","created":1795611603,"model":"fist-auto",
 "choices":[{"index":0,"message":{"role":"assistant",
   "content":"任务已受理：T0r13（OFM-1）。凭此 id 经 /mcp tools/call get 查进度。"},
   "finish_reason":"stop"}],
 "usage":{"prompt_tokens":0,"completion_tokens":0,"total_tokens":0},
 "fist_task_id":"T0r13"}
```

- 回执特征：`fist_task_id` 字段 + `usage` 全零 + content 为任务号通知 ⇒ 与 P20 计划对 `fist_gateway._handle_chat_completions` 的描述完全一致。
- 代码面：`scripts/fist_gateway.py:1148` 存在 `gateway.complete_pool.complete(...)` 分支，但候选表来自 `--complete-backend` **显式配置**（`:123 parse_complete_backends`、`:420`），OFM-1 实例启动时**未带该参数** ⇒ 池为空，恒走任务受理路径。
- 上游真后端同样不可用（本轮实测两发）：`our-free-model/glm-5.3-flash-free` → **502** `does not serve … on this egress`；`cline/nvidia/nemotron-3.5-lightning-free` → **502** `Cline 续期失败 invalid_grant`。relay `/v1/models` 带 key 达 **200 / 607 模型**，但具体候选多已失效 ⇒ 即便接线 `fist-auto` 也暂时拿不到真内容。

### 2.4 来源 IP：B3 前提不成立

- `scripts/fist_gateway.py` / `scripts/gateway_guardian.py` 中 `CF-Connecting-IP` **0 命中**，也无 `X-Forwarded-For`。
- 审计日志（`temp/gateway-OFM-1.log`）显示经隧道进来的请求同样记 `ip=127.0.0.1`：

```
{"ts":"2026-11-25T13:00:03Z","service_id":"OFM-1","event":"chat_completions","ip":"127.0.0.1"}
{"ts":"2026-11-25T13:00:18Z","service_id":"OFM-1","event":"auth_fail","ip":"127.0.0.1"}
```

⇒ B3 明确写的「真实客户端 IP 必须取 `CF-Connecting-IP`」**未实现**，IP 绑定/按来源限流无从谈起。

---

## 三、分析（为什么是这个形态）

1. **公网承载面本身没有阻塞**。注册、edge 建连、回源、鉴权四格全通，且本机直连被封锁这一事实反而证明「必须走代理注册 + 边缘回源」的设计是对的。旧脚本失败的根因**不在网络**，而在 `cloudflared tunnel run` 的旗标。
2. **唯一出口约束当前处于违规态**。P21 要求「任一台机器上只有 fist-auto 端口允许被映射到公网」。实测在跑的映射：

   ```
   pid 53704 -> http://127.0.0.1:18640
   pid 14268 -> http://127.0.0.1:18641
   pid  9984 -> http://127.0.0.1:18643
   pid 14000 -> http://127.0.0.1:18644
   pid 39672 -> http://127.0.0.1:18645
   pid 43040 -> http://127.0.0.1:18649
   pid 42536 -> http://127.0.0.1:18699   （非 P21 列举的 8 端口，来源不明）
   ```

   6 个属 P21 点名「一律不进公网」的服务端口，1 个（18699）不在白名单也不在列举内。**这属于 T0r141「唯一出口合规自检」的必红项**，此处只报不动手。
   另：`scripts/global_tunnel.py:26` 的 `PORTS = [18640,18641,18643,18644,18645,18649]` 与「唯一出口」直接冲突——该脚本是本轮之前的产物（文件头仍写 T0r65），**不是 P21 要的新形态**，需要 T0r139 收口时一并改写。
3. **旧脚本失败的根因已确证（新证据，比计划文档更精确）**。`temp/t0r140-run-18651.log` 与既有 `tunnel-logs/tunnel-18640.log` 的首行错误是：

   ```
   Incorrect Usage: flag provided but not defined: -no-autoupdate
   ```

   即新版 cloudflared（2026.8.2）既不接受计划文档提到的 `--protocol`，也不接受其内部默认注入的 `-no-autoupdate`。去掉这两个旗标后 `tunnel run` 一次即连上（lax01/quic）⇒ 修法确证。

---

## 四、缺口与风险

| # | 缺口 | 影响 | 归属 |
|---|---|---|---|
| G1 | `fist-auto` 无 `--complete-backend` ⇒ 公网对外只出任务回执 | 违反 P21「真补全」红线；第三方客户端拿到的是假回答 | **P20 二/四/五**（非本条目） |
| G2 | relay 具体候选大面积 502（额度/续期失效） | 即便接好池也暂时无真内容 | P20 三 + 上游额度 |
| G3 | `CF-Connecting-IP` 未实现 | B3 的 IP 绑定、按来源限速全部落空；审计 `ip` 恒 127.0.0.1 | **本条目验收格未达成**，建议在 T0r141 或 P20 五补 |
| G4 | 公网映射集合当前含 7 条非白名单 | 违反「唯一出口」，且 18649 是本任务提交面所在 | **T0r141 必红项**，需在 T0r141 前收口 |
| G5 | 「另一台物理机」未取得 | 本报告的「跨机」是靠**公网边缘入站**等价证明，非真第二台机器 | 若需铁证，需一台外网主机/VPS（B2 已裁本轮不采购） |
| G6 | 注册 API 有限速（429 实测多次） | `up` 反复重注册会烧配额；已有隧道应复用（脚本已含幂等续跑，方向正确） | T0r139 |
| G7 | 我为本条目起的临时隧道 pid=37868 已 `taskkill` 关停 | 无残留；台账见 2.1 | 已清 |

---

## 五、建议入档位置

1. 本报告：`reports/2026-11-25-T0r140-crossmachine-e2e-report.md`
2. 台账（可复现证据）：`temp/t0r140-run-18651.json`、`temp/t0r140-run-18651.log`、`temp/pub{A,B,C,D,E}.json`、`temp/pub_headers.txt`（CF-Ray）、`temp/reg_probe2.json`、`temp/t0r140_public_probe.py`、`temp/t0r140_tunnel_run.py`
3. 需回填到 `fist-mbt/plan/active/2026-11-25-global-net-exit.md` 的三条：
   - 「二、已核实的前提」表中 `--protocol` 一条需改为 **`--protocol` 与内部 `-no-autoupdate` 双双不被 2026.8.2 接受**；
   - 追加一行：**旧 `global_tunnel.py` 的 PORTS 与「唯一出口」冲突，须按白名单 `{fist-auto}` 重写**；
   - 追加一条验收记录：公网 `/v1/models` 401→200 分界实测通过、`/v1/chat/completions` 真内容未通过（G1/G2）。
4. `memory/bugs.md` 建议立账：**BUG-（未编号）fist_gateway 不读 CF-Connecting-IP ⇒ B3 的 IP 绑定前提不成立**（安全性公告型，同 BUG-430 的「可见不等于安全」口径）；以及 **BUG-（未编号）公网映射集合含 6+1 条非白名单端口**。

---

## 六、资源消耗

- 公网请求：注册 4 发（含 429 限速 2 发）、edge 探活 1 发、公网端点 5 发、对照 2 发
- 本机请求：约 10 发
- 隧道进程：起 1 条（pid 37868，已关停）、观测到他人 6 条（未动）
- 磁盘：`temp/` 下约 12 个小文件（gitignore 内）
- 未执行：`moon test` / `moon fmt`（本条目为只读盘点，无 `.mbt` 改动）

---

## 七、来源

- 计划真源：`fist-mbt/plan/active/2026-11-25-global-net-exit.md`（条目四 + 裁决 B1–B4 + 五、api-key 方案）
- 任务定义：`.Fist-Mbt/data/autoplan-plans.json` P21 items[T0r140]；`.fist-mbt/data/autoplan.db` tasks[id=T0r140]
- 实现面：`scripts/fist_gateway.py:123,209,420,1148,1408`；`scripts/global_tunnel.py:26,90-98`
- 实测原始件：见第二节各 `temp/` 文件名
