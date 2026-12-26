# all-projects-standards-sweep（全项目标准清扫）

> 重建于 2026-11-23（原文件缺失）
> status: active（与 autoplan-plans.json 账本登记一致）

背景（用户指令 2026-11-22）：各仓项目按统一标准清扫——散落文件/计划/临时文件一律收编归位，临时文件进各仓私有 tmp，根目录禁止散落 PLAN-*.md，盘点/对表报告统一归档到 reports/。工具是 dev，规范先行。

- [ ] 盘点各仓散落文件/计划/临时文件（FIST-Mbt、mcp-watcher、rx-mbt、actus、vools、tnr、lz、nodea、pentad、zi），按 AI-DEVELOPMENT-STANDARD.md 全面对表，产出收编清单
- [ ] 迁移归位：散落计划收编到 `<repo>/fist-mbt/plan/{draft,active,done}/`，散落文件按规范迁移到对应目录
- [ ] 临时文件清理：各仓临时文件进私有 tmp（不入库），根目录禁止散落 PLAN-*.md，存量迁移或登记
- [ ] 报告归档：盘点/对表报告统一归档到 `.fist-mbt/data/reports/`（或对应 reports/ 目录），产出对表报告入 done 区
- [ ] 守卫：check 计划文件位置对表（散落目录有新计划即红），登记进 run_guards + check_registration_numbers
- [ ] 门禁：单测覆盖迁移校验/守卫；native/js 全绿
? 存量迁移方式 | 选项：A=git mv 物理迁移 + 提交注明 / B=原地保留 + 映射登记表 | 建议：A（一次性收编干净，历史 git mv 可溯）
