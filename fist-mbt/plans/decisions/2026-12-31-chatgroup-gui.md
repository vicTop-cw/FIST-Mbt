---
date: 2026-12-31
decided_by: human_steward
plan: fist-mbt/plans/2026-11-22-chatgroup-gui.md
---

# 裁决：聊天群 GUI —— 角色聊天群 + 聊天式发布任务

> 出处：owner 在 2026-12-31 会话明示「按初稿弄成定案，就按你的建议办」——6 项裁决全部按
> 初稿建议拍板，agent 代笔落档。定案权属 human_steward（plans/README.md 硬规则 3），
> 本记录为留痕，非 agent 自裁。

## 决定（6 项）

| # | 裁决问题 | 结论 |
|---|---|---|
| 1 | GUI 技术形态 | Web 内嵌页（复用常驻网关） |
| 2 | 默认角色清单 | 复用 agent_service 现有角色 + 常用缺省（六缺省只作建议清单，不硬编码进引擎） |
| 3 | 发言控制 | @ 才回 + 无 @ 静默（服务端裁决；全局广播不适用此限） |
| 4 | 任务转换层 | 混合：模板路由优先 + LLM 兜底（兜底经 model_route 决策，由编排层执行） |
| 5 | 终止控制 | 双轨：stop 命令（映射 agent_service_stop）+ 熔断自动停（映射 fist_longrun_guard） |
| 6 | 与 longrun 的关系 | 独立推进、接口对齐（复用 fist_longrun_* 不重写） |

## 落地方式

按初稿工作项分五期实施（M1 群模型与消息域 → M2 消息→任务转换层 → M3 编排与执行 →
M4 GUI 承载 → M5 门禁收口），每期目标/边界/验收标准已细化进计划卡本体。
任务发布走 autoplan `finalize`（未定案禁发布门禁已解除）。

## 为什么不是别的选项

- **独立桌面端 / TUI**：各要一条新维护线，且不复用网关认证与路由；Web 内嵌页挂在已上线的
  `fist_gateway.py` 后（transport=http 档），零新进程零新端口。
- **群内自由发言**：token 成本不可控且无主持人裁决；白名单角色失去开放性，且与 agent_service
  能力标签重复。@ 才回让成本与意图一一对应。
- **纯 LLM 抽取 / 纯模板路由**：前者把不确定性放进主路径（失败面不可测），后者对自然语言
  变化覆盖率低。混合：确定性优先，LLM 只兜底，兜底失败显式留「待结构化」态不静默降级。
- **仅 stop / 仅熔断**：无人盯守时熔断缺位（预算烧穿才发现）；只有熔断则用户主动意图无法
  即时落地。双轨各管一头。
- **并入 longrun**：群聊是交互面，longrun 是长程执行面，域不同；接口对齐（复用
  checkpoint/baton/resume/guard）则互不阻塞。

## 验收条件

- 每期收口 `moon test --target js` 全绿，判绿以汇总行 `Total tests: N, passed: N, failed: 0` 为准；
- 新工具有白盒 schema 锁 + 行为锁，发言控制与转换层降级格必须带变异对照；
- 新表有写入点（`check_store_tables_wired`）；工具计数三面同步（`check_tools_sync` / J14 / J19）；
- 插件态投影同批（`check_plugin_sync`）；全仓守卫族零新增红。
