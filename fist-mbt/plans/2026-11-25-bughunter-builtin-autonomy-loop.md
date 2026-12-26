# BugHunter 方法学内建 + fist-mbt 寻虫自治环（learning & autonomy）

## 背景与目标

`E:\IDEProjects\AI\Claude-BugHunter`（84 技能，六阶段工作流）是外源方法论库，技能已分发到
`~/.atomcode/skills/`（AtomCode/Trae 各一份，运行中的编码服务可直接加载）。
2026-11-24 已用它对 FIST 系跑过一次自驱狩猎：3 路子代理并行 → 7 条通过 triage-validation
7-Q 门的可复现缺陷（含 HIGH×1：`fb_txn` ROLLBACK 只 prepare 不 execute），产出
`reports/2026-11-24-bughunter-selfhunt-findings-report.md`。

**问题**：这次成功完全靠人工临时组织，成果停在报告层——7 条缺陷未入 `memory/bugs.md`、
未派修复、未纳入覆盖清单；fist-mbt 仓内没有任何承载物把这套方法固化为可重复、可自动触发的环。
本计划的**目标**：把 BugHunter 的方法学沉淀为 fist-mbt 的常驻能力——三件套（方法提示词 +
覆盖台账 + 触发巡检）+ 一轮清欠（已有 7 条发现入账修复）+ 扩面狩猎 + 修复后回归门禁。

## 工作项

- [ ] **三件套一：方法提示词固化**
  在 fist-mbt 内新增猎虫方法提示词文件（如 `_fist_meta_prompts/bug_hunt_prompt.md`），
  把 BugHunter 六阶段中与本地项目自猎相关的部分收敛成 fist 口径的操作说明：
  ① `bb-methodology` 五阶段（scope→recon→hunt→validate→capture/report）映射到 fist 的
  任务池生命周期；② `triage-validation` 7-Q 门逐条改写成本仓语境的自查清单（Q1 可复现 /
  Q2 真实影响 / Q3 目标仓内 / Q4 无需特权 / Q5 未入档 / Q6 已实证 / Q7 非已知无效类）；
  ③ `redteam-mindset`（攻击者视角、假设驱动、变异对照）与 `evidence-hygiene`（证据卫生）
  的本地等价纪律。要求：引用既有技能名而非复制全文，可被探索/管家会话直接消费
- [ ] **三件套二：覆盖台账**
  建立覆盖清单（建议 `reports/bughunter-coverage.md`），按 src 目录 × 审查状态登记：
  本轮自猎已覆盖的（store/engine 抽样、server/ops/router 表层）、报告里列明的 7 处覆盖
  缺口（engine_rsv 后段、engine.mbt 状态机穷举、两后端方法级等价性、并发 race、router
  pick_inner、其它 moonbit 项目扩面），每条带 owner 与轮次标记，作为下一轮派发依据
- [ ] **三件套三：触发式巡检入口**
  接进现有自转机制：把「寻虫轮」登记为周期性动作（对齐已有 explore 看门狗口径，无窗无闪烁），
  每轮按覆盖台账取一个未审切片派发到空闲身份，产物走标准报告 + 7-Q 门自检格式，
  结果回写覆盖台账。落点复用 `scripts/` 既有触发框架，不自造新调度器
- [ ] **清欠：已有 7 条发现入账 + 优先修复**
  把 `2026-11-24-bughunter-selfhunt-findings-report.md` 的 BUG-652~657（FIST-Mbt）与 BUG-5
  （rx-mbt）按本仓编号规范追加进 `memory/bugs.md`（注意该文件体量已大，追加须精确锚点、
  不重写全文）；同时把 HIGH 级 BUG-652 立为修复任务派发（改 `store_sqlite.mbt` 两处
  `ignore(db.prepare("ROLLBACK"))` 为 execute+finalize，并补失败路径回归锁）
- [ ] **扩面狩猎一轮**
  按覆盖台账派发至少一轮新狩猎，覆盖报告列出的缺口中最关键的 1-2 处
  （优先级：`engine.mbt` 状态机非法转移 / `engine_rsv.mbt` challenge-nonce-verdict 链），
  子代理须加载 bb-methodology/triage-validation 技能，产出走 7-Q 门并注明假阳性丢弃
- [ ] **修复闭环门禁**
  给已派修复项定义验收口径：修复后 `moon test --target js` 全绿 + 新增回归锁（变异对照必红）+
  对应 bugs.md 条目标 FIXED 并留证据链接；由管家巡检验收，不亲力亲为

## 红线

- **只产 draft，不自动 finalize**；入池前需人工过闸（与 P12 元计划红线一致）
- 猎虫子代理**只读不写**代码：狩猎阶段禁止改 src（避免半截 WIP 污染工作树），修复单独走任务派发
- 7-Q 门一个 NO 即 KILL：宁缺毋滥，假阳性一律记录丢弃原因（透明度）
- 不碰 `.git`、不动未提交改动面、不改构建产物；bugs.md 属 tracking 面，只允许追加式精确编辑
- 运行态/报告不进 git、不上远端；技能分发沿用既有的 `~/.atomcode/skills/` 面，不在仓内复制 84 技能全文
- 计划 = Markdown 清单；finalize = 拆弹器；publish = 入池闸口
