---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 9f2a11add43fbf12a546606fb2b962ab_0bb7ecbce67b11f184bd52540072b1e8
    ReservedCode1: VeNlcPQDBEz6jkQhiOBcxie7yE6+UA86dr5bDh4U/WWjxnTKURgA8Ew/CNTRAZk8mA/BI4EmWDzWV+c81Y192xG0wn2D54dRYVPwhQKC93b5FBm6OZyvB8pidpc6FL9eWN1giAZW0gJywB7u1jhaEqquntu9CAL0DcA1GZK2so+CYbfsbx8x/JJTGlI=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 9f2a11add43fbf12a546606fb2b962ab_0bb7ecbce67b11f184bd52540072b1e8
    ReservedCode2: VeNlcPQDBEz6jkQhiOBcxie7yE6+UA86dr5bDh4U/WWjxnTKURgA8Ew/CNTRAZk8mA/BI4EmWDzWV+c81Y192xG0wn2D54dRYVPwhQKC93b5FBm6OZyvB8pidpc6FL9eWN1giAZW0gJywB7u1jhaEqquntu9CAL0DcA1GZK2so+CYbfsbx8x/JJTGlI=
---

# 聊天群 GUI —— fist-mbt 角色聊天群 + 聊天式发布任务（定案）

> 状态：**已定案**（2026-12-31，owner 会话明示「按建议办」——6 项裁决全部按初稿建议拍板；
> 定案记录留痕见 [decisions/2026-12-31-chatgroup-gui.md](decisions/2026-12-31-chatgroup-gui.md)）
> 初稿出处：2026-11-22（autoplan 初稿区）；本文件由初稿升格，裁决项改记结论，工作项按分期细化
> 关联：[2026-11-22-autoplan.md](2026-11-22-autoplan.md)（autoplan v2 四区，已落地 `scripts/autoplan.py`）、
> [2026-11-22-longrun-baton-p0.md](2026-11-22-longrun-baton-p0.md)（长程接力，已落地，正交）

## 背景摘要

用户诉求：给 fist-mbt 做一个 GUI 聊天群——默认注册一批角色当聊天群成员；用户以聊天方式发布任务；后台由 dsh super agent 静默编排干活；fistagent 拉起服务时可选择入哪个群、注册什么角色。

竞品调研结论：AI 群聊协作不是空白市场，产品形态已验证（智群 AgentTeam、AI 信息中转工作台）；可借鉴 AutoGen GroupChat（RoundRobin/Selector + GroupChatManager 主持）、ChatDev（虚拟软件公司多角色研讨会）、AgentMsgr（跨平台代理聚合层）。用户底牌：常驻 Agent 服务托管平台（agent_service 表 + 常驻网关 + API-key 认证 + 自动路由）、dsh super agent 静默编排、fistagent 带身份入群机制、MCP 工具底座（计数以 `docs/AGENTS-mcp-inventory.md` 为权威，不在此抄数）。

## 底座现状（2026-12-31 定案核对，初稿写成时均未落地）

| 底座 | 现状 | 对本计划的意义 |
|---|---|---|
| 常驻 Agent 服务托管平台 | **已上线**：`agent_service_register/start/stop/status/list/revoke` 六工具（P0 定案 §1.2/§1.3/§3.3）+ `scripts/fist_gateway.py` 常驻网关 + watchdog | 群成员即已注册 service；入群/退群复用注册表，不另建身份体系 |
| 长程接力 | **已落地**：`fist_longrun_checkpoint/baton/resume/guard` 等工具族（双阈值熔断 + 幂等键） | 跨会话任务直接复用，裁决 6 的「接口对齐」已有实体 |
| autoplan v2 | **已落地**：`scripts/autoplan.py`（drop/finalize/abort/sweep/decisions/resolve/feedback 四区生命周期） | 本计划自己就是 autoplan 初稿→定案流程的实例；消息→任务转换层复用其计划卡格式 |
| 模型路由 | **已落地**：`model_route` / `model_router_status` / `model_router_reset`（免费优先 + 5h 滚动窗口，只问不消耗） | 转换层 LLM 兜底的模型决策入口 |
| fist-agent worker | P0 骨架（`cmd/cli/agent.mbt`，未接线）；工作原理见 `docs/fist-agent-principle.md` | M3 编排执行侧的 agent 实体；接线不在本计划关键路径 |
| Web 面板 | M0 已有 | M4 聊天群页挂在同一承载路径，不另起新前端线 |

## 裁决结果（6 项，2026-12-31 全部落定）

| # | 裁决问题 | 结论（按初稿建议拍板） | 一句话理由 |
|---|---|---|---|
| 1 | GUI 技术形态 | **Web 内嵌页**（复用常驻网关） | 网关 + `transport=http` 档已上线，挂页不新增进程/端口；桌面端与 TUI 各是一条新维护线 |
| 2 | 默认角色清单 | **复用 agent_service 现有角色 + 常用缺省** | 群成员 = 已注册 service 按能力标签入群；PM/架构/前端/后端/测试/审查六缺省只作建议注册清单（文档/模板），不硬编码进引擎 |
| 3 | 发言控制 | **@ 才回 + 无 @ 静默**（服务端裁决） | 成本可控、防刷屏；全局广播（stop/熔断通知）不适用此限 |
| 4 | 任务转换层 | **混合**：模板路由优先 + LLM 兜底 | 确定性路径为主，LLM 只兜底且经 `model_route` 决策、由编排层执行（server 不出网） |
| 5 | 终止控制 | **双轨**：stop 命令 + 熔断自动停 | stop 映射 `agent_service_stop`（唯一中断途径 running→draining→stopped）；熔断映射 `fist_longrun_guard` 双阈值，`allowed=false` 时编排层停派并群内广播 |
| 6 | 与 longrun 的关系 | **独立推进、接口对齐** | 群聊是交互面不是长程执行面，域不同；复用 `fist_longrun_*` 不重写，互不阻塞 |

## 工作项（分期；每项按 FIST 任务包格式：目标/边界/验收标准）

### M1 群模型与消息域（服务端新工具 + 群账本）

- **目标**：群登记/成员管理/消息账本。新增 MCP 工具族 `chat_group_create` / `chat_group_member_add` / `chat_group_send` / `chat_group_history`；store 层新增群与消息两张表；发言控制（裁决 3）在服务端消息写入路径裁决。
- **边界**：只动 `src/store`（新表 + 写入点）、`src/engine`（账本逻辑）、`src/server`（工具注册面）；不改任务池九态机构；不新增认证面（成员身份自报走既有 ACL/审计账，S1 边界不扩大）。
- **验收标准**：每个新工具 schema required/properties 有白盒锁；「@ 才回 + 无 @ 静默」裁决有变异对照格（@ 在场必回 / 无 @ 静默 / @ 非本角色静默）；`check_store_tables_wired` 过（新表有写入点）。

### M2 消息 → 结构化任务转换层

- **目标**：`chat_to_task` 纯函数——模板路由（关键词/正则命中任务模板 → 确定性任务 JSON）优先；未命中输出 LLM 抽取提示 + `model_route` 模型建议，由编排层执行 LLM，抽取结果回填校验后才入池。
- **边界**：纯函数不外呼（server 无出网）；LLM 兜底失败 → 显式「待结构化」态留群账本，绝不静默降级成空任务；抽取产物必须过既有任务池预执行审计门。
- **验收标准**：模板命中/未命中/歧义三格 + 兜底降级格 + 抽取结果格式校验格，全部带变异对照。

### M3 编排与执行（dsh super agent 静默编排）

- **目标**：转换出的任务走既有任务池 claim→execute→submit→verify 流转；群内只回结果与关键进展（进度广播节流）；支持 @插队（对 @ 目标任务的认领优先级提示）。
- **边界**：编排脑在 DSH（外部件），本仓只提供工具面与群账本；server 进程内不 spawn 子进程（服务端 spawn 全断是已知边界，见风险表）；跨会话任务复用 `fist_longrun_*` 不重写（裁决 6）。
- **验收标准**：黑盒 e2e——合成群消息 → 任务池九态流转 → 结果广播回群，全程零 spawn 依赖；与接力棒状态机三事实兼容（claim→execute{deliverable}→submit 链）。

### M4 GUI 承载（Web 内嵌页）

- **目标**：聊天群页挂常驻网关后（复用 Web 面板 M0 的承载路径），页面只读写 `chat_group_*` 工具面，不新开端口、不新增进程。
- **边界**：静态资源 + 网关路由；不做独立桌面端、不做 TUI（裁决 1）；页面自身不带凭据，走网关既有 API-key 认证。
- **验收标准**：`mcp_smoke` 起服后页面可达；网关不在时给明确降级提示（不白屏不假绿）。

### M5 门禁收口

- **目标**：新工具计数三面同步（AGENTS 面 + `docs/AGENTS-mcp-inventory.md` + CLI 帮助，`check_tools_sync` / J14 / J19 判据面）；USAGE 追加章节；`.mbti` 同步；插件态投影同批（`gen_plugins.py`，cl7）。
- **边界**：不新增 `scripts/*.py` 则无 run_guards 注册变化；若新增脚本必须同批给执行面（判例-5）；不触碰他人工作树面。
- **验收标准**：`moon fmt` → `moon info && moon fmt` → `moon test --target js` 全绿（判绿以汇总行 `Total tests: N, passed: N, failed: 0` 为准）；工具计数三面一致；`check_plugin_sync` 过。

## 边界与红线

1. 不新增认证/身份体系——群身份复用 agent_service 注册表与既有 ACL/审计账。
2. 任务池九态机构零改动（autoplan v2 同款红线）。
3. server 不出网、不 spawn——LLM 兜底与后台执行都在编排层（DSH/agent 侧）。
4. 插件目录禁止手改——工具面变更一律走真源重投影。

## 已知风险与边界（如实）

| 风险 | 事实依据 | 对策 |
|---|---|---|
| 群成员身份自报不可验证（S1） | BUG-430/464 族安全公告 | 不新增信任假设：群内行动仍走 ACL/审计账；S3 落地前群身份=自报，GUI 不展示「已验证」类暗示 |
| server 进程内 spawn 全断 | T0r123/T0r151 实测（PATH 近空，标记文件法实证子进程从未执行） | 后台执行全部走任务池认领，编排层不依赖 server spawn；`run_check` 口径已知 |
| MCP 瞬时 HTTP 000 | 连接层偶发（t≈0.006） | 长命令 `--data-binary @file` + 前置探活重试 |
| DSH super agent 为外部件 | 编排脑不在本仓 | 降级路径：DSH 不可用时用户在群里直接发指令，纯人驱动照常可用（工具面自洽） |
| Windows native 不跑 | BUG-527 现状 | 权威验证门 = JS（Node ≥ 24），与全仓口径一致 |

## 验收门禁（总）

- 每期收口跑 `python scripts/moon_test_env.py --target js`，以汇总行判绿；
- 新工具有白盒 schema 锁 + 行为锁（含变异对照），复用 `server_longrun_baton_wbtest` 的薄壳锁形态；
- M5 收口后全仓守卫族（工具计数/插件态/文档面 J 系）零新增红。

## 关联件

- [2026-11-22-autoplan.md](2026-11-22-autoplan.md) —— autoplan v2 四区生命周期（已落地 `scripts/autoplan.py`）；本计划的初稿→定案流程即其实例
- [2026-11-22-longrun-baton-p0.md](2026-11-22-longrun-baton-p0.md) —— 长程接力（已落地，正交）
- [2026-11-21-fist-agent-service-platform.md](2026-11-21-fist-agent-service-platform.md) —— Agent 服务托管平台 P0 定案（已落地六工具 + 网关）
- `docs/agent-service-skill.md` / `docs/fist-agent-principle.md` / `USAGE.md` §11 —— 服务化能力面与操作面
- 定案记录：[decisions/2026-12-31-chatgroup-gui.md](decisions/2026-12-31-chatgroup-gui.md)

*（内容由AI生成，仅供参考）*
