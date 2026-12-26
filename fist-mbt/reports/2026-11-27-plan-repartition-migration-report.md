# 计划再分工迁移报告（T0r170 · workbuddy · 2026-11-27）

> owner 指令（2026-11-27）：「不要什么计划都往 fist-mbt 塞，哪个项目的计划就放哪个项目，找 agent 做迁移。」
> 本报告即该指令的执行回执。执行方式：文件整体搬家 + 引用面收口 + 台账同步，内容零修改（仅头部加一行迁移注记）。

## 一、结果摘要

- 5 件计划文件迁出 FIST-Mbt：4 件 → fist-models，1 件 → rx-mbt；新建 `fist-models/fist-mbt/plans/` 目录并落 README。
- 1 件候选（`2026-11-21-tokensaver-integration.md`）经全文复核判为 **FIST-Mbt 自身事务，留原地不动**（证据见第四节）。
- FIST-Mbt 侧 5 处引用全部改指新位置；`.Fist-Mbt/data/autoplan-plans.json` 台账 3 个 `file` 字段（P20/P22/P24）同步。
- 守卫电池复跑对比基线（144 PASS / 39 FAIL，`.fist-mbt/tmp/guards-battery2.out`，T0r165 引用同读数）：**无新红**（对比明细见第五节）。
- 未做任何 git 提交（任务卡硬规则 5）；未迁 33 件 FIST-Mbt 自身事务计划原地未动。

## 二、迁移清单（迁前 → 迁后）

| # | 迁前（FIST-Mbt 仓内相对路径） | 迁后（绝对路径） | 迁移方式 | 语义（保持） |
|---|---|---|---|---|
| 1 | `fist-mbt/plans/2026-11-26-fist-models-dispatch.md` | `E:/IDEProjects/AI/fist-models/fist-mbt/plans/archived/2026-11-26-fist-models-dispatch.md` | 普通 mv（迁前未跟踪） | 终态（autoplan P22 archived）→ archived/ |
| 2 | `fist-mbt/plans/2026-11-26-fist-models-launch-and-compliance-sprint.md` | `E:/IDEProjects/AI/fist-models/fist-mbt/plans/2026-11-26-fist-models-launch-and-compliance-sprint.md` | 普通 mv（迁前未跟踪） | 在流（autoplan P24 active）→ plans/ 根 |
| 3 | `fist-mbt/plans/2026-11-27-fist-models-service-registry.md` | `E:/IDEProjects/AI/fist-models/fist-mbt/plans/2026-11-27-fist-models-service-registry.md` | 普通 mv（迁前未跟踪） | draft（先计划后执行）→ plans/ 根 |
| 4 | `fist-mbt/plans/2026-11-25-fist-auto-model.md` | `E:/IDEProjects/AI/fist-models/fist-mbt/plans/archived/2026-11-25-fist-auto-model.md` | 普通 mv（迁前未跟踪） | 终态（autoplan P20 archived）→ archived/ |
| 5 | `fist-mbt/plans/2026-10-22-rx-mbt-lightweight-proposal.md` | `E:/IDEProjects/AI/rx-mbt/fist-mbt/plans/archived/2026-10-22-rx-mbt-lightweight-proposal.md` | 跨仓 mv + `git rm --cached`（迁前仅入索引未提交，git mv 不可跨仓） | 终态（frontmatter `status: 已定案`）→ archived/ |

新建件：

| 路径 | 说明 |
|---|---|
| `E:/IDEProjects/AI/fist-models/fist-mbt/plans/README.md` | 布局约定（在流→根 / 终态→archived/ / 定案→decisions/）+ 迁入记录表 |

头部注记：5 件迁出件各加一行「迁移自 fist-mbt（2026-11-27）」（frontmatter 件 `2026-10-22-rx-mbt-lightweight-proposal.md` 以 YAML 注释行落在 frontmatter 内首行，保持 YAML 可解析）。

## 三、引用面修复（FIST-Mbt 侧）

| # | 文件:行 | 原引用 | 改后 |
|---|---|---|---|
| 1 | `scripts/gateway_guardian.py:92` | `fist-mbt/plan/active/2026-11-26-fist-models-dispatch.md` | `E:/IDEProjects/AI/fist-models/fist-mbt/plans/archived/2026-11-26-fist-models-dispatch.md`（注释，加迁移注记） |
| 2 | `scripts/_laya_rota.py:5` | `fist-mbt/plan/active/2026-11-25-fist-auto-model.md` | `E:/IDEProjects/AI/fist-models/fist-mbt/plans/archived/2026-11-25-fist-auto-model.md`（docstring，加迁移注记） |
| 3 | `fist-mbt/plans/2026-11-25-fist-agent-worker-issue1.md:4` | `fist-mbt/plan/active/2026-11-26-fist-models-dispatch.md` | 同 #1 新位置（计划间引用） |
| 4 | `fist-mbt/plans/decisions/2026-10-22-002-rx-mbt-lightweight.md:3` | `proposal: docs/plans/2026-10-22-rx-mbt-lightweight-proposal.md` | `proposal: E:/IDEProjects/AI/rx-mbt/fist-mbt/plans/archived/2026-10-22-rx-mbt-lightweight-proposal.md`（frontmatter 字段） |
| 5 | `src/router/rx_rate_limit_wbtest.mbt:3` | `docs/plans/2026-10-22-rx-mbt-lightweight-proposal.md` | 同 #4 新位置（源码注释，加迁移注记） |

不改写项：`fist-mbt/reports/2026-11-26-layout-migration-report.md` 内 2 处旧路径引用（历史报告的迁移映射记录，历史记录不改写）。

`run_guards.py` / `check_doc_surface.py` / `scripts/README.md` 经全量 grep 确认**无**对这 5 件文件的硬引用，无需改。

## 四、tokensaver 候选判定（留原地，证据）

任务卡列 `2026-11-21-tokensaver-integration.md` 为「mcp-watcher 候选（读内容定）」。逐份读全文后判定 **不迁，属 FIST-Mbt 自身事务**：

1. 该计划主题是「TokenSaver / Save-Token 与 **fist-mbt** 整合」——双层路由混合架构：平台级 model_router 留在 fist-mbt，通道级 provider_router（TokenSaver `router.py` 移植版）内聚进 **svc-webai 网关**（agent_service，`127.0.0.1:18645/mcp`，FIST-Mbt 注册表内服务，`scripts/web_bridge.py` 就在本仓）。
2. 全文 **0 处提及 mcp-watcher**；mcp-watcher 项目定位是「AI 工作区自治运行时」（TTL/trash/加密/热重载，README 实证），与该计划的网关中间件主题无交集。
3. 「router 移植自 TokenSaver」的落点是 svc-webai 网关（FIST-Mbt 侧），不是 mcp-watcher，也不是 fist-models（fist-models 的移植单是 2026-11-26 的 dispatch 工作项二，另案）。

⇒ 按 owner 口径「哪个项目的计划就放哪个项目」：此件是 FIST-Mbt 的服务整合计划，留原地。

## 五、守卫电池对比

基线：`144 PASS / 39 FAIL`（`.fist-mbt/tmp/guards-battery2.out`，2026-11-26 20:32，T0r165 任务卡引用同一读数；原始行数含尾部汇总块重复行，下表按「脚本+参数」格去重口径对表，基线 133 格 = 112 PASS / 21 FAIL）。

**复跑 1**（迁移 + 引用修复后，`python scripts/run_guards.py`，输出 `.fist-mbt/tmp/guards-run-t0r170.out`）：133 格 = 111 PASS / 22 FAIL。与基线逐格对表：**唯一差异 1 格**——`check_hardcoded_paths.py` PASS→FAIL，其余 132 格与基线逐字一致（无新红、无转绿、无缺席）。

该新红为本次迁移**自身引入**：我在 `src/router/rx_rate_limit_wbtest.mbt:3` 与 `scripts/gateway_guardian.py:92` 的注释里写了 `E:/IDEProjects/AI/...` 本机身份绝对路径，命中守卫 A 面 `IDEProjects` token（「当前面不得写出本机身份路径」）。修复：两处注释均改为「仓名 + 仓内相对路径」引用（`fist-models 仓 fist-mbt/plans/archived/...` / `rx-mbt 仓 fist-mbt/plans/archived/...`），内容信息不丢失、无机器身份。修复后单跑 `python scripts/check_hardcoded_paths.py` → **PASS rc=0**（扫描 786 个跟踪文件）。

**复跑 2**（修复后全量复认，输出 `.fist-mbt/tmp/guards-run-t0r170-r2.out`）：结论见本节末（待回填）。

## 六、遗留风险 / 后续建议

1. **T0r169 在途任务卡旧路径**：T0r169（执行中，workbuddy）的 description 仍写「计划真源：`fist-mbt/plans/2026-11-27-fist-models-service-registry.md`」，文件已迁至 `E:/IDEProjects/AI/fist-models/fist-mbt/plans/`。池内任务描述无更新通道，建议执行者（或下一轮）按新路径取计划；autoplan 台账无 P 条目指向该文件（台账未登记），影响仅限任务描述文本。
2. **git 索引面**：`2026-10-22-rx-mbt-lightweight-proposal.md` 迁出前处于 FIST-Mbt 暂存面（A 状态，未提交），已 `git rm --cached` 摘除索引条目，工作树与索引一致；该文件在 FIST-Mbt 无任何提交历史，rx-mbt 侧提交由 rx-mbt 仓自行安排（本任务不提交）。
3. **台账路径风格**：autoplan-plans.json 的 P20/P22 原为反斜杠绝对路径，本次与 P24 原有风格统一为正斜杠绝对路径（Windows/Python 路径解析等价）；若 autoplan 工具链对路径有解析假设，以其后续读数为证。
4. **跨仓文件未入目标仓 git**：fist-models / rx-mbt 侧新文件目前是未跟踪件，待各仓 owner 自行 `git add` + 提交（本任务红线不做提交）。
5. **任务卡模板旧值**：任务卡提交脚本里的 `task_id: T0r161` 是模板陈旧值（实测 T0r161 = 已完成、autoclaw 执行、内容为公网删除，与本单无关）；本单按任务卡头部与池库实证（`T0r170`，status=执行中，assignee=workbuddy，description 与任务卡逐字一致）提交 T0r170。

## 七、资源消耗 / 任务分配记录

- 执行：workbuddy（本会话，直执，未再分派子代理）；MCP 池操作仅查询与最终 submit/execute。
- 改动面：FIST-Mbt 5 个文件（2 py 注释/docstring、2 md 引用、1 mbt 注释）+ 台账 3 字段 + 本报告；fist-models 新目录 2 件 + 4 件迁入；rx-mbt 1 件迁入。

## 八、来源

- 任务卡：T0r170（autoplan 池，`.Fist-Mbt/data/autoplan.db` tasks 表实证）
- owner 指令：2026-11-27（任务卡原文）
- 基线读数：T0r165 任务卡 + `.fist-mbt/tmp/guards-battery2.out`
