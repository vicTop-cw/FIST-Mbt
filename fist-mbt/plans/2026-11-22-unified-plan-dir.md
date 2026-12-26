# 统一计划文件规范：各仓计划通通收编 fist-mbt/plan/

背景（用户指令 2026-11-22）：计划文件不能 workbuddy 用 workbuddy/plan、trae 用 trae/plan 各自乱写——通通采用 `<repo>/fist-mbt/plan/{draft,active,done}/` 统一目录；工具是 dev，规范先行。

- [ ] 规范正文：AI-DEVELOPMENT-STANDARD.md 增补「计划文件规范」条——目录形状 `<repo>/fist-mbt/plan/draft|active|done/`，文件名 `YYYY-MM-DD-<slug>.md`，与 autoplan drop 对接
- [ ] autoplan.py drop 强制校验：plan_path 不在 `<repo>/fist-mbt/plan/draft/`（或已归位 active/）时给出归位提示并可 `--force` 跳过；finalize 后自动登记到 active
- [ ] 存量收编：盘点各仓散落计划目录（FIST-Mbt/docs/plans、mcp-watcher/workbuddy/plan 等），迁移或建映射登记，不丢任何计划
- [ ] 守卫：新增 check 计划文件位置对表（散落目录有新计划即红），登记进 run_guards + check_registration_numbers
- [ ] 文档同步：project-standards-skill.md / proposal-process.md 补统一目录条款；USAGE 提及
- [ ] 门禁：单测覆盖 drop 校验/归位/守卫；native/js 全绿
? 存量计划迁移方式 | 选项：A=git mv 物理迁移 + 提交注明 / B=原地保留 + 映射登记表 | 建议：A（一次性收编干净，历史 git mv 可溯）
