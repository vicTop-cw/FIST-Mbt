# 群聊 GUI M1（群模型与消息域）实施报告 · 2027-01-01

## 结果摘要
- **M1 全量落地并验证**：提交 `b2de5ef2f` 已推双远端（origin / gitcode 均 `995f988a6..b2de5ef2f`）。
- 新增 4 个 MCP 工具：`chat_group_create` / `chat_group_member_add` / `chat_group_send` / `chat_group_history`（200→204，19→20 组）。
- 新增两张表：`chat_groups`（群登记，members JSON 列）+ `chat_messages`（消息账本，`INTEGER PRIMARY KEY AUTOINCREMENT`）。
- @ 才回裁决（定案裁决 3）服务端落地：`chat_resolve_mentions` 纯函数，边界完整匹配（前后边界字符均不在 `[A-Za-z0-9_-]`），mentions 非空 ⇒ `delivered=1`，无 @ ⇒ 静默 `delivered=0`。
- 全量验证：**2225/2225**（基线 2209 + 16 新白盒格）；格式门 PASS；gen_plugins 重投影 OK（204 工具 / v0.3.17）。

## 资源消耗
- 全量测试 ×2、定点测试 ×2、gen_plugins ×2、moon fmt/info ×1；单会话连续作业，无外派。

## 任务分配记录
- 指挥官亲做（三层连续编辑链不宜拆分外派）；无可逆性风险操作。

## 遗留风险
- 搭车面测试读数 2204 落后于实测 2225（他人 WIP 逐字保留未覆盖，下轮文档收口统一刷）。
- S1 身份自报不可验证（BUG-430/464 族）在群聊工具面同样成立：`by`/`sender` 字段无验证，M5 门禁收口时对齐。
- 群数据落主库（default.db），多租户 namespace 隔离未做（M1 范围外，M3 编排前补）。

## 后续建议
- M2：chat_to_task 转换层（混合转换：模板路由 + LLM 兜底，定案裁决 4）。
- M3：编排执行；M4：GUI 承载；M5：门禁收口（含 S1 对齐）。

## 超额内容
- 无超范围改动；搭车面为同主题既有 WIP 的收口（见提交信息「搭车面」段）。

## 来源
- 定案：`fist-mbt/plans/2026-11-22-chatgroup-gui.md` + `decisions/2026-12-31-chatgroup-gui.md`（提交 995f988a6）。
- 三层实现模式锚点：store_sqlite.mbt 建表数组 / engine.mbt 薄委托样板 / server.mbt instrumented_tool 注册样板。
- 当日过程日志：`memory/2027-01-01.md`。
