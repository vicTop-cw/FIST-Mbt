# 群聊 GUI M2 · chat_to_task 消息→结构化任务转换层 · 汇报

> 2027-01-01 · FIST 指挥官模式（金条五）· AIGC 元数据块见同族 M1 报告口径

## 结果摘要

- **交付**：commit `55c13e040` 推双远端（origin/gitcode 均 `b2de5ef2f..55c13e040`），33 文件 +1151/-58。
- **全量验证**：`moon_test_env.py --target js` 2241/2241 全绿（2225 基线 + M2 新 16 格）；格式门 `check_fmt_gate.py` PASS；`gen_plugins.py` 重投影 OK（206 工具 / v0.3.17）。
- **功能面**：MCP 工具 204→206，聊天群组 4→6（新增 `chat_to_task` / `chat_struct_resolve`）。
- **架构**（混合转换，定案裁决 4）：
  - store：第三张表 `chat_pending_struct`（LLM 兜底失败留显式态，绝不静默降级成空任务）+ 四函数（SELECT MAX 回读自增）。
  - engine：`chat_to_task` 三态纯函数（唯一命中⇒Hit 确定性草稿 / 未命中⇒NeedLLM 抽取提示 / 多命中⇒Ambiguous 显式歧义）+ `chat_struct_validate`（title 占位符与 audit_execute_gate 同口径整串判定、priority 枚举、ns 过 safe_ns）+ `chat_default_templates` 内置通用模板（业务模板经 templates 参数注入，不硬编码进引擎）。
  - server：两工具注册；need_llm 回执带 pending_id+hint+model_hint（模型建议由编排层调 model_route 取，薄壳纪律不真调）；回填校验不过回 invalid、留痕保持 pending 可重试。
- **白盒锁 12 格**：三态变异对照（大小写不敏感 + 负样本）+ 校验六格（含「done x」整串口径负样本）+ store pending 往返 + schema/接线锁（needle 短锚，判例-29/30 纪律）。

## 资源消耗

- 单会话单模型（glm-5.3-flash）自主推进；定点编译 4 轮（store/engine/server/复验）、全量测试 1 发（2241/2241）、gen_plugins 2 发（首轮被 README 分组和自证门拦截，分组行 4→6 归位后通过）、fmt/info 各 2 发。
- 无外部 API 调用、无子代理派发（本轮为多文件连续交付，指挥官按轻中任务自行执行）。

## 任务分配记录

| 步骤 | 执行者 | 结果 |
|---|---|---|
| 研读对接点（model_route_impl / audit_execute_gate） | 指挥官 | 完成（M2 裁决输入） |
| store/engine/server 三层实现 + 白盒锁 + 同步面 | 指挥官 | 完成（5 个编译错误当场修：created_at 标签 / priority 标签 / read-only struct pub(all)） |
| 全量验证 + 提交推送 | 指挥官 | 完成（双远端 55c13e040） |
| 日志 + 本报告 | 指挥官 | 完成 |

## 遗留风险

- S1 身份自报不可验证不变（BUG-430/464 族）；M2 工具未接 challenge 面（与 M1 同界，M5 对齐）。
- NeedLLM 的 LLM 兜底执行是 M3 编排层职责：工具面只给 pending_id+hint+model_hint，不真调 model_route。
- `chat_pending_struct` 的 status 迁移守卫在 server 层（终态拒绝），store 层允许覆盖——若出现旁路调用 store 的调用方需自行守卫（当前全仓仅 server 一处调用）。
- 他人 WIP 常驻脏面（约 200+ 项）未触碰；本轮提交面精确 33 路径（暂存面用 `git diff --cached --name-only` 核过）。

## 后续建议

- **M3 编排执行链**：need_llm → model_route（LLM 抽取）→ chat_struct_resolve 回填 → publish 入池（claim→execute 链自然过预执行审计门，M2 已不重复实现）。
- **发布前置核对**：发布新版 FIST-Mbt 时上游依赖 rx-mbt、mcp-watcher 必须使用发布版（owner 要求，悬置主线）。
- BUG-662 方案 A 实施仍为悬置主线。

## 超额内容

- 无超额：本轮全部工作都在「继续推进 10 轮」授权与 M2 任务包（定案文件 :56-60 区）范围内。

## 来源

- 定案权威：`fist-mbt/plans/2026-11-22-chatgroup-gui.md`（M2 任务包）+ `decisions/2026-12-31-chatgroup-gui.md`。
- 提交：`55c13e040`（双远端）；当日日志：`memory/2027-01-01.md` M2 段。
- M1 前序：`reports/2027-01-01-chatgroup-m1-report.md`。
