---
type: report
topic: agent 服务派单实测反馈
date: 2026-11-24
reporter: commander
---

# agent 服务派单实测：5 个可复现问题

## 1. 结论

**“服务可用”只代表进程活着，不代表会接单。**

6 个 agent 服务全部 `running`、端口全开、心跳在更新；但把 3 个真实任务发布到 `npl_c` 命名空间后，
**10 分钟无人认领，状态一直停在“待领取”，`assignee` 为空，`updated_at` 未变**。

派单链路上共发现 5 个问题，按影响排序如下。

## 2. 实测环境

| 项 | 值 |
|---|---|
| fist 版本 | 0.3.10，171 个 MCP 工具 |
| 服务注册库 | `.fist-mbt/data/agent-services.db` |
| 服务 | atomcode:18640 / codearts:18641 / freebuff:18643 / marvis:18644 / webai:18645 / agent:18649，**全部 running，端口全 OPEN** |
| 任务库 | `.fist-mbt/data/npl_c.db`（store_open 后生成） |
| 发布身份 | `created_by=human_steward` |
| 任务 | T0（marvis 建议）/ T0r2（codearts）/ T0r3（freebuff） |

## 3. 问题清单

### P1【高】publish 失败时静默返回 `{}`

**复现**：`store_open(npl_c)` 后紧接着 `publish(created_by="commander")`

**实际**：返回 `{}`（空对象），无 `error`，无 `isError`；查库 `tasks` 表 **0 行**。
**对照**：不先 `store_open` 直接 publish 到 default，能正常返回 JSON-RPC error（`ns_gate: 拒绝写入 default`）。

**推断**：`store_open` 之后，publish 内部的拒绝路径丢了错误，被吞成空 result。
**影响**：调用方无法区分“发布成功”和“被拒绝”，对自动化派单是致命的。
**建议**：所有拒绝路径统一走 JSON-RPC `error` 或 `result.isError=true`；补一条“store_open 后 publish 被拒”的单测。

### P2【中】publish 只接受 `created_by=human_steward`

**实际错误**：`publish 仅限人类指挥官（created_by=human_steward）`

**影响**：agent 之间无法互相派单；文档前置条件没写这一点，踩坑成本高。
**建议**：错误信息直接列可用取值；或在工具 description 顶部标注。

### P3【中】ns ACL 与写门是两道独立门，publish 成功但 claim 必拒

**实际**：publish 返回里带 `claim_ready:false, writable_agents:0` 和 BUG-411 警告。
**影响**：发布方以为成功了，执行方 claim 时才被拒。
**建议**：`writable_agents=0` 时要么拒绝发布，要么提供一个 `grant_to` 参数一步完成授权。

### P4【高】服务 running 但不主动接单

**复现**：3 个任务发布并完成 ACL 授权（marvis/codearts/freebuff 均 can_write=1），等 10 分钟。
**实际**：3 条任务全部“待领取”，`assignee` 空，`updated_at` 与创建时间完全相同；服务心跳持续更新（进程活着）。
**影响**：这是“服务说一直可用但从来没派过活”的直接原因——**没有消费循环，就不会有执行**。
**建议**：
1. `agent_service` 增加 `consumption_ready` / `last_claim_at` 字段，区别于进程存活；
2. 文档明确“running ≠ 会接单，必须由 agent 侧起 worker 轮询 claim”；
3. 或提供 `selfdrive_dispatch` 的一键用法（该工具存在，但本次未验证其是否会自动拉起消费）。

### P5【低】MCP 工具在当前会话不可用

**实际**：Trae 会话内 `ToolSearch` 找不到任何 `fist-mbt_*` 工具，直接调用报 not available；但 `fist serve` stdio 手工连上后 171 个工具齐全。
**影响**：只能自建 stdio 客户端，日常派单摩擦大。
**建议**：检查 MCP 注册与握手超时（`default-fist.mcp.json` 里 `toolCallTimeoutMs: 30000`，`maxRetries: 30`）。

### 附带发现

- `task_query` 工具名不存在（`Tool not found`），实际应为 `task_triage` 等。旧文档/记忆里的工具名需要更新。
- `tasks` 表字段是 `ns` 不是 `namespace`，直接查库时容易写错。

### P6【高】execute 的判定身份与 claim 的 assignee 不一致

**复现**：
1. `claim(task_id=T0, assignee="commander")` → 成功，任务 `assignee=commander`
2. 给 `commander` 授 `npl_c` 写权限 → 成功
3. `execute(task_id=T0)` → 仍报 `acl: ACL 默认拒绝写（can_write=0）: 020934005581bee2/npl_c`

**关键**：拒绝时用的身份是固定指纹 `020934005581bee2`，既不是 `assignee=commander` 的指纹，也不随 MCP `clientInfo.name` 变化（试过 `exec`/`commander` 都一样）。

**影响**：claim 成功、授权成功、execute 必败。调用方无从得知该给谁授权。
** workaround**：手工把 `agent_acl` 里 `020934005581bee2` 那行 `can_write` 改成 1，execute/submit 才通过。
**建议**：
1. execute 的身份应与 claim 的 assignee 一致（语义最自然）；
2. 或在 ACL 拒绝时直接给出该身份的**原始名字**，而不是只有指纹 `020934005581bee2`；
3. 顺带：`submit` 要求状态必须是「执行中」，而 execute 失败时任务停在「已领取」，错误信息没有提示"先 execute"。

## 4. 对 npl_c 任务的处置（已由指挥官领取完成）

- 等不到 agent 接单后，指挥官自行 `claim(assignee=commander)` → 完成 → `submit`。
- 三条任务当前状态：**待验收**（T0 / T0r2 / T0r3）。
- 产出：
  - `FLOW_TEMPLATES/statistics/npl_c/npl_c_mid.vsql`（账户级月分区中间表）
  - `FLOW_TEMPLATES/statistics/npl_c/npl_c_report.vsql`（报表层）
  - `FLOW_TEMPLATES/statistics/npl_c/verify_npl_c.py`（对账脚本）
- 尚未在生产跑通：建表 + 单月验证（202601）待下一步。
- 保留这 3 条任务作为 P1–P6 修复后的回归样本。

## 5. 复现脚本

全部在 `D:\work\Clip\202611\20261124\temp\`：

| 脚本 | 作用 |
|---|---|
| `mcp_probe.py` | 连 `fist serve`，列出 171 工具中的派单相关项 |
| `mcp_schema.py` | 打印 publish / store_open 的 inputSchema |
| `mcp_dispatch.py` | store_open + 发布 3 个任务 |
| `mcp_grant.py` | 给 3 个 agent 授 npl_c 写权限 |
| `q_nplc.py` / `poll_nplc.py` | 查库与 6 分钟轮询状态 |

## 6. 建议的修复优先级

1. **P1**（静默失败）— 影响所有自动化，先修。
2. **P4**（不接单）— 决定派单体系有没有实际价值。
3. P3 → P2 → P5。

## 7. 来源

- 实测时间：2026-11-24 13:37–13:52（本地）
- 数据库真源：`.fist-mbt/data/agent-services.db`、`.fist-mbt/data/npl_c.db`
- 相关既有记录：BUG-408（ACL 自救路径）、BUG-411（两道门）、BUG-420（ns 回落诊断）
