# 三：候选池装配 · 候选清单（T0r126 · ns=autoplan · 执行身份 codearts）

- **任务**：`fist-auto` 计划工作项三「候选池装配（集成现有所有可用服务/API）」
- **执行时间窗（UTC）**：2026-11-25T12:16Z – 2026-11-25T12:33Z（全部读数为本轮实测，非引用旧数）
- **口径来源**：`fist-mbt/plan/active/2026-11-25-fist-auto-model.md`（工作项三 + 裁决 A1~A4 + 红线）
- **本清单性质**：只读盘点产物（draft）。未改任何服务启动参数、未动 ACL、未动注册表既有条目；未 finalize。

---

## 一、结论摘要

1. **可作同步补全后端的真后端只有 1 个通道族**：DSH chanGateway relay `http://127.0.0.1:18326/v1`
   （OpenAI 兼容、Bearer key、`/v1/models` 实测 **607** 个模型、`/v1/chat/completions` 非流式与 SSE 流式均实测出真实内容）。
2. **9 个 FIST 网关（svc-* / OFM-1..3）的 `/v1/chat/completions` 全部是任务受理器**：回执形如
   `任务已受理：<task_id>（<service_id>）。凭此 id 经 /mcp tools/call get 查进度`，响应带 `fist_task_id`。
   按裁决 **A2**，它们一律**不进补全池**，只作「工具侧候选」（MCP 通道）。
3. **计划文件里的两处现场事实已漂移**，本清单以实测为准（详见第四节）：relay 模型数 152 → **607**；
   「`web_bridge` 走 CDP」在当前运行实例上不成立（18645 实为 `fist_gateway.py`）。
4. **`18647` 是本轮新发现的运行中服务** `svc-autoclaw`（登记册 status 由 `registered` 变 `running`）。
5. **端口 `18649` 存在登记冲突**：`svc-agent`(stopped) 与 `svc-codeforce`(running) 同址；实际持有者是 svc-codeforce。
6. `laya_decide.py --probe` 本轮实测 **rc=0（可用）** ⇒ 工作项四的 Laya 软提示前置成立。

---

## 二、候选清单（逐条含最近一次探活时间与结果）

### 2.1 真后端候选（可作同步补全 → 进补全池）

| # | 候选 id | kind | endpoint | credential_ref | 最近探活（UTC） | 探活结果 | 进补全池 |
|---|---|---|---|---|---|---|---|
| P1 | `ofm-relay` | `openai_compatible` | `http://127.0.0.1:18326/v1` | env `FIST_OFM_KEY`（真源 `~/.dsh/our-free-model/settings.json` 的 `chanGateway.relay.key`，**不入仓**） | 2026-11-25T12:30Z | `/v1/models` **200 / 607 模型**；`/v1/chat/completions` 非流式 **200**，content=`pong`，t≈0.9s，usage 有真 token（prompt 24 / completion 72）；SSE `stream:true` **200** 且逐块 `delta.reasoning_content` | **✅ 是（唯一）** |

P1 补充实测（同一轮）：

| 探测 | 读数 |
|---|---|
| `our-free-model/openrouter/free` 非流式 | HTTP 200，content `'pong'` |
| `trae/glm-5.3-flash` 非流式 | HTTP 200，content `'pong'` |
| `deepseek-official/deepseek-flash` | HTTP **402** `QUOTA`（Insufficient Balance）⇒ **该 provider 余额耗尽，必须能跳过** |
| `our-free-model/glm-5.3-flash-free` | HTTP **502** `UPSTREAM_DOWN`（该 egress 不服务此名） |
| 鉴权形态 | 仅 `Authorization: Bearer <relay key>` 生效；无 key / 错 key 回 **401** `missing or invalid relay key` |

> **这就是「额度耗尽自动顺延」的现成实证场景**：同一个 relay 端点内，不同 `provider/model` 的可可用性不一致
> （607 个模型名里至少有一个 402、一个 502）。⇒ 轮转不能只做到「服务级」，必须落到 **model 级**
> （工作项四的数据结构需含 `model` 字段，见第五节建议）。

### 2.2 任务受理器（kind=mcp_task，不进补全池，单列工具侧候选）

统一形态：`/health` 200；`/v1/models` 200（返回 7 条 `agent:<endpoint>/mcp`，是**路由发现面不是模型目录**）；
`/v1/chat/completions` 200 但 content 恒为任务回执；`/mcp` JSON-RPC 200。

| # | service_id | kind | endpoint | credential_ref | 最近探活（UTC） | `/health` | `/v1/models` | `cc` 语义 | 工具面 |
|---|---|---|---|---|---|---|---|---|---|
| M1 | `svc-atomcode` | mcp_task | `http://127.0.0.1:18640/mcp` | `.fist-mbt/data/svc-atomcode.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | 197 工具 |
| M2 | `svc-codearts` | mcp_task | `http://127.0.0.1:18641/mcp` | `.fist-mbt/data/svc-codearts.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | 197 工具 |
| M3 | `svc-freebuff` | mcp_task | `http://127.0.0.1:18643/mcp` | `.fist-mbt/data/svc-freebuff.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | — |
| M4 | `svc-marvis` | mcp_task | `http://127.0.0.1:18644/mcp` | `.fist-mbt/data/svc-marvis.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | — |
| M5 | `svc-webai` | mcp_task | `http://127.0.0.1:18645/mcp` | `.fist-mbt/data/svc-webai.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | 197 工具 |
| M6 | `svc-workbuddy` | mcp_task | `http://127.0.0.1:18646/mcp` | `.fist-mbt/data/svc-workbuddy.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | — |
| M7 | `svc-autoclaw` | mcp_task | `http://127.0.0.1:18647/mcp` | `.fist-mbt/data/svc-autoclaw.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | — |
| M8 | `svc-codeforce` | mcp_task | `http://127.0.0.1:18649/mcp` | `.fist-mbt/data/svc-codeforce.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | — |
| M9 | `svc-xiaoquan` | mcp_task | `http://127.0.0.1:18650/mcp` | `.fist-mbt/data/svc-xiaoquan.apikey` | 2026-11-25T12:31Z | 200 | 200 | task-receipt | — |
| G1 | `OFM-1` | mcp_task | `http://127.0.0.1:18651/mcp` | `.fist-mbt/data/OFM-1.apikey` | 2026-11-25T12:32Z | 200 | 200 | task-receipt | — |
| G2 | `OFM-2` | mcp_task | `http://127.0.0.1:18652/mcp` | `.fist-mbt/data/OFM-2.apikey` | 2026-11-25T12:32Z | 200 | 200 | task-receipt | — |
| G3 | `OFM-3` | mcp_task | `http://127.0.0.1:18653/mcp` | `.fist-mbt/data/OFM-3.apikey` | 2026-11-25T12:32Z | 200 | 200 | task-receipt | — |

> **注意**：M5 `svc-webai` 在计划文件里被记为「CDP 驱动的真补全」（`web_bridge._handle_chat_completions`
> → `send_question`）。**当前运行实例不是它**：18645 的回执形状是 `chatcmpl-<task_id>` + `fist_task_id`
> （`fist_gateway` 的形状），而 `web_bridge` 源码定义的形状是 `chatcmpl-webai-<毫秒时间戳>` 且**无** `fist_task_id`
> ⇒ 18645 上跑的是 `fist_gateway.py`。CDP 通道本轮**不可用**（`9222/9223/9229/9221` 全部拒连，
> 本机 9 个 chrome.exe 无一带 `--remote-debugging-port`）⇒ **cdp 类候选当前为空，不得计入补全池**。

### 2.3 其它上游通道（非 FIST 服务，作为补全池的「外部上游」候选）

| # | 通道 | endpoint | credential_ref | 最近探活（UTC） | 结果 | 进补全池 |
|---|---|---|---|---|---|---|
| X1 | DSH forward | `http://127.0.0.1:18899/v1` | env `forwardKey`（同源 settings.json，不入仓） | 2026-11-25T12:32Z | `/health` 200 `{"ok":true,"service":"our-free-model"}`；`/v1/models` 200 / **48 模型**；`/v1/chat/completions` **502** `TRANSPORT`（免费车道推理需本机 Bun） | **❌ 否**（当前不可用；Bun 就位后具备真补全资格，可复评） |
| X2 | DSH forward LAN | `http://127.0.0.1:18898/v1` | `forwardLanKey` | 2026-11-25T12:32Z | `/health` 200；`/v1/models` **401** | **❌ 否**（鉴权形态未取到，另需 LAN key；不入池） |

---

## 三、可达性总表（本轮 netstat + 探活对齐）

实际监听（LISTENING）：`18326`(relay, pid 24068) · `18640`(10324) · `18641`(9144) · `18643`(48764) ·
`18644`(33436) · `18645`(41860) · `18646`(50588) · `18647`(23680) · `18649`(4740) · `18650`(19596) ·
`18651`(54924) · `18652`(58260) · `18653`(54968) · `18898` · `18899`。

| 端口 | 归属 | 状态 |
|---|---|---|
| 18326 | DSH chanGateway relay | running（真后端，需 relay key） |
| 18640/18641/18643/18644/18645/18646/18647/18649/18650 | 9 个 FIST agent 网关 | running |
| 18651/18652/18653 | OFM-1/2/3 模型自动路由网关 | running |
| 18649 | ⚠️ `svc-agent`(stopped) 与 `svc-codeforce`(running) **登记同址** | 实际持有 = svc-codeforce（pid 4740） |
| 18647 | `svc-autoclaw`（登记册原 `registered` 无端口，现已 running/12:30:15Z 心跳） | 本轮新纳入 |
| 18898/18899 | DSH our-free-model forward（LAN / 本机） | running |
| 9222+ | Chrome CDP 调试口 | **无监听** ⇒ cdp 候选当前不存在 |

---

## 四、对计划文件的三处事实修正（实测 vs 记述）

| # | 计划文件记述 | 本轮实测 | 影响 |
|---|---|---|---|
| C1 | relay `/v1/models` 「**152 模型**」 | **607 模型**（2026-11-25T12:30Z） | 仅数量漂移，不影响结论；入池时用动态拉取而非钉死数字 |
| C2 | 「`scripts/web_bridge.py`（`/v1/models`、`/v1/chat/completions`），走 CDP `send_question`」暗示 18645 是真补全 | 18645 实测为 `fist_gateway` 形状的任务回执；CDP 端口全拒连 | **cdp 类候选本轮为空**；工作项二的「其次其它真后端」目前只剩 relay 一条腿，需写明 |
| C3 | 「实册 7 个服务」 | 实册 **10 条**，其中 **9 个 running**（新增 `svc-autoclaw`；`svc-agent` stopped 且与 codeforce 撞端口） | 候选骨架应为 9 + 3(OFM) + relay = **13 条**，本清单即按 13 条出 |

---

## 五、给后续工作项的输入（不在本轮实现范围）

1. **工作项二（真补全端点）**：唯一可用真后端 = relay `http://127.0.0.1:18326/v1`。
   Trae 接入须填**完整端点** `http://127.0.0.1:<port>/v1/chat/completions`（A1 已定独立端口 18651；
   注意现网 18651 已被 OFM-1 占用，实施前需重新确认端口归属）。
2. **工作项四（轮转）**：候选条目字段建议 `{id, kind, endpoint, model, credential_ref, last_used,
   fail_count, cooldown_until}` —— 因为 **relay 内部就是 model 级的可用性差异**（607 名中实测到
   402/502 两种失败），只按服务端轮转会把同一端点的坏 model 当成好候选。
   `fail_count` 的递增判据应对齐 `src/router/ofm_failure.mbt` 的六态归因（`BAD_REQUEST`/`INVALID_CREDENTIAL`/
   `RATE_LIMIT`/`UPSTREAM_DOWN`/…），本轮实测到的 `QUOTA`(402) 与 `TRANSPORT`(502) 应各有确定档位。
3. **红线复核**：本清单未做任何「省积分」表述；本地计数未参与判定；补全池成员表即 A2 所述的
   「能真返回 `choices[].message.content` 的后端」集合，当前 = {`ofm-relay`}。

---

## 六、缺口与风险（诚实标注）

| 缺口 | 说明 |
|---|---|
| **补全池只有一条腿** | 除 relay 外无可用的真同步补全后端；X1(18899) 差 Bun、X2(18898) 差鉴权、CDP 无监听。⇒ 「一来一回换一个可用空闲服务」在当前现场**退化为同一端点内换 model**，跨服务顺延尚无法实测。 |
| **未验证 relay 的额度语义** | 402 出现在付费 provider（deepseek-official），免费 lane 正常；是否按 key 限额、是否可观测剩余量，本轮未测。 |
| **`svc-agent` 与 `svc-codeforce` 端口撞车** | 登记册层面未修（红线：不动注册表既有条目）；若 svc-agent 被拉起会 bind 失败或造成歧义。 |
| **`svc-autoclaw` 归属** | owner_agent=autoclaw，进程来自 `E:\AutoClaw2\resources\vendor\python\`（非本仓 python），仅本仓写权内做只读登记，未干预其进程。 |
| **探活窗口短** | 全部读数为 2026-11-25T12:16–12:33Z 的单次窗口；心跳类存活可能随后变化（`svc-workbuddy` 心跳 12:29:41Z 略早于其它）。 |

---

## 七、来源

- 计划与验收口径：`fist-mbt/plan/active/2026-11-25-fist-auto-model.md`
- 登记册真源：`.fist-mbt/data/agent-services.db` 表 `agent_service`（10 条，读于 12:30:44Z）
- 凭证：`.fist-mbt/data/*.apikey`（13 份）+ 进程环境 `FIST_OFM_KEY` / settings.json `forwardKey`（值不落任何产出文件）
- 语义判据源码：`scripts/fist_gateway.py`（`_handle_chat_completions`）、`scripts/web_bridge.py:798-840`
- 归因档位参照：`src/router/ofm_failure.mbt`；既有路由构件：`src/router/model_router.mbt`
- 历史参照（**其读数已被本轮修正，勿再引用**）：`reports/2026-10-31-ofm-relay-fullchain-report.md`
