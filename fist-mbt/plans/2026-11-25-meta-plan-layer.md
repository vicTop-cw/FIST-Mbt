# P12 元计划层：目标注册表 + 覆盖对表 + 自动起草闸

## 落建进展（T0r160 · 2026-11-26）

**状态：结构层已落建，schema 与首批目标在位；对表逻辑本已存在，本单未新增实现。**

| 项 | 落点 | 状态 |
|---|---|---|
| meta 目录 | `fist-mbt/plan/meta/` | ✅ 已建（公开侧，非 gitignored） |
| schema 骨架 | `fist-mbt/plan/meta/_schema.example.yaml` | ✅ 含本卡点名字段 `goal_id/title/status/derived_from/retired/children` + draft 原字段 |
| 首批目标 | `cross-machine-pools.yaml`、`upstream-elimination.yaml` | ✅ 已落 |
| schema 说明 | `fist-mbt/plan/meta/README.md` | ✅ 含校验口径 / 新建 / 退役流程 |
| 对表实现 | `scripts/_bughunt_patrol.py`：`load_meta()` / `draft_draft_goal()` / `meta_reconcile()` | ⚠️ **落建前已在位**（`META_DIR = fist-mbt/plan/meta`），本单未改动 |
| 本文件回填 | 本节 | ✅ |

**实测读数**：`python scripts/_bughunt_patrol.py --selftest` rc=0（该自检 4+2 格覆盖台账解析/
选片/去重/锁，**不含元计划模块** ⇒ 不构成对 meta 面的覆盖声明）；
`load_meta()` 实读目录得 4 个条目中 3 个 YAML（README.md 不在扫描面），三字段校验全过，
其中 **`active` 目标 2 个**、骨架示例 `_schema.example.yaml` 因 `status: retired` 被
对表面排除（刻意设计：模板不得给自己起草 draft）；
缺字段变异与顶层非映射变异各实测一次，均抛 RuntimeError（不静默跳过），临时变异文件已清理。

**未做（超本单范围）**：第三个目标 `execution-chain-closure` 未落（卡外字段集不含其派生口径，
且 draft §4 的三目标是设计意图而非本卡验收项）；`USAGE` 增「元计划对表」一节未做（属工作项[6]，非本卡验收）；
未动 `autoplan.py` 命令面；未做 git 提交。

**分析**：
① 布局判定：仓内既有形状是 `fist-mbt/plan/{draft,active,done,decisions}`（`plan/README.md` 记 2026-11-24 T0r27
统一收编），任务卡允许的 `plans/meta` 新布局不存在 ⇒ 按旧布局落 `plan/meta/` 正确。
② 关键发现：消费方**早已存在**——`scripts/_bughunt_patrol.py` 已有 `META_DIR = fist-mbt/plan/meta`、
`load_meta()` / `draft_draft_goal()` / `meta_reconcile()`，即 P12 的对表+起草实现先于数据面落地；
本单补的是它等待的数据与 schema 文档，故**未新增实现**。
③ 自纠一处缺陷：初版骨架写成 `status: active`，而 `load_meta()` 无「示例豁免」规则
⇒ 模板会被当活目标自动起草垃圾 draft；已改为 `status: retired` + `retired.reason` 自陈模板身份
（校验仍约束它、对表面排除它）。
④ 红线核对：改动面仅 `fist-mbt/plan/meta/`（新增）与该 draft（回填），均在公开侧且非 gitignored；
`scripts/autoplan.py` 的工作树 M 状态 mtime 早于本单操作，非本单所改。

**缺口与风险**：
① **schema 口径分歧未裁决**：本卡字段集是 `retired`(对象) + `children`(对象)，draft §1 是
`derived_plans` / `derived_tasks`（扁平列表）；骨架取**并集**（两组都在，语义不冲突）。
但消费方 `load_meta()` 实际只硬校验 `goal_id/title/status` ⇒ 两组字段当前都不构成强制约束，
分歧暂不落地为红，而**两份口径并存会漂移**，需人定案取一。
② **对表语义未齐**：draft §2 的「进度对表」（acceptance 逐条实证）与「饱和判定 candidate_saturated」
两拍在现有 `meta_reconcile()` 中**不存在**（只做覆盖对表 + 起草）⇒ 结构已建而语义缺一半。
③ 首批第 3 个目标 `execution-chain-closure` 未落（卡外，且卡内未给其派生口径）；
工作项[6] 的 USAGE「元计划对表」一节未做（属 P12 后续工作项，非本卡验收）。
④ `check_plan_location` 现存 1 红（`docs/proposals/2026-11-22-longrun-upgrade-proposal.md` 缺 `status`），
属既有问题、与本单无关；后续提交时勿误记为本单回归。
⑤ **投递通道缺陷（本单实测）**：任务卡指定的 `submit` 调用把 `deliverable` 当参数传入，
但服务端 `submit` 工具面只有 `task_id`/`namespace`/`agent` 三个键（`src/server/server.mbt`
注册处只读这三个）⇒ **`deliverable` 被静默丢弃**，任务状态推进到「待验收」而摘要未落库
（池库 `tasks.deliverable` 仍为 claim 时的 73 字符；`task_events` 只有 claimed/submitted 两条）。
四个段落的完整摘要因此以本节为权威留痕；若要补写进 `deliverable`，合法路径是
`reject`（→已打回）→ `retry`（→执行中）→ `execute{deliverable}` → `submit`（→待验收），
该往返会在审计面留下「打回」记录，故留待指挥官/owner 定夺。

## 背景与动机（2026-11-25 用户提议）

现有体系缺一层「跨计划的意图连续性」：P1-P11 均由问题/issue/指令驱动，
方向性依赖人脑记忆；接力棒解决执行连续性，元计划解决**意图连续性**（正交，不重叠）。

裁定口径（与用户讨论定案）：
- 必须建成**决策层**而非文档；静态清单无意义
- 机器可读（结构化文件），patrol 直接加载做覆盖对表
- 单向派生：元计划 → 计划 → 任务，只准向下；执行层状态不回写污染
- 可退役：目标三态，saturated/retired 不参与对表，防无限膨胀
- **自动起草 + 人工 finalize 闸**：元计划只产 draft，禁止自动入池（防低质灌池）
- 复用既有口径：priority 用池内字段、验收标准映射为门禁判据，不发明第二套词汇

## 设计

### 1. 目录与 schema（每个目标一个文件）

`fist-mbt/plan/meta/<goal_id>.yaml`

```yaml
goal_id: cross-machine-pools      # 稳定标识，小写连字符
title: 跨机四池真接线
priority: 高                        # 对齐池内 priority 口径（高/中/低）
status: active                     # active | saturated | retired
vision: 一句话泛化目标（不做具体实现描述）
acceptance:                        # 可判定的验收标准，逐条映射为门禁判据
  - 云机器以 fist agent serve 拉起 worker 并与本机互操作
  - scripts/crosspool_bridge.py 双向投递 rc=0
derived_plans: [P11]               # 本目标派生出的计划（文件名 slug）
derived_tasks: []                  # 直接派生的任务 id（可为空）
notes: 可选备注
```

硬规则：
- schema 校验失败的目标文件 → patrol 报「元计划文件非法」，不静默跳过
- `acceptance` 每条必须可判定（含「可观测证据」措辞），否则视为非法
- goal_id 全仓唯一；同一 goal_id 多文件即冲突，报出来

### 2. patrol 对表逻辑（复用 butler_patrol.py 既有函数）

每轮新增第 4 拍「元计划对表」（放在复位之后）：
1. `load_meta()`：读 plan/meta/*.yaml，按 status 过滤（active 才参与）
2. **覆盖对表**：每个 active goal → 其 derived_plans 里是否存在 state=active 的计划？
   若计划全 done/archive 或不存在 → 标记 `need_new_plan`
3. **进度对表**：goal 的 acceptance 逐条检查是否有对应的已完成任务实证
   （读池面 + 文件 mtime/grep），未满足数 > 0 → 输出 gap 列表
4. **缺口动作**：对 `need_new_plan` 的 goal → 生成 draft 计划骨架
   （写入 plan/draft/YYYY-MM-DD-<goal_id>-<slug>.md，含背景+工作项占位+红线），
   **仅落 draft，不 finalize、不入池**；日志记 `meta: 建议起草 <goal>`
5. **饱和判定**：goal 的 acceptance 全部满足且无派生活跃计划 → 提示 `candidate_saturated`
   （仅提示，不自动改 status；由管家/owner 确认）

### 3. 安全与幂等

- 元计划目录**只读**（patrol 不改任何 meta 文件），唯一写动作是落 draft 计划
- 自动起草去重：同 goal_id 存在未 finalize 的 draft 则跳过（不重复产）
- 无新锁：复用 butler_patrol.py 的 acquire_lock 语义（触发式与轮询并发时只跑一份）
- 起草产物走既有 autoplan 位置守卫与 gitignore 规则

### 4. 初始内容（首批 3 个目标，从真实依赖反推，不凭空列）

- `cross-machine-pools`：跨机四池真接线 ← 派生 P11/T0r89
- `upstream-elimination`：上游计划消灭（rx-mbt/mcp-watcher 发布版对齐）← 派生 P9
- `execution-chain-closure`：执行链闭环（longrun 接力棒 + 会话内嵌 worker + 巡检三件套）
  ← 派生 P6/P10/P11

## 工作项

- [ ] meta schema + 校验器：scripts/butler_patrol.py 增 load_meta()/validate_goal()；
      非法文件报错不跳过；--selftest 增 schema 判据（合法/非法/缺字段各一例）
- [ ] 对表逻辑：覆盖对表 + acceptance 进度对表 + need_new_plan/candidate_saturated 判定
      输出到 patrol 简报（第 4 拍）；--selftest 覆盖三分支
- [ ] 自动起草闸：need_new_plan → 生成 draft 骨架（去重 + 仅 draft）；
      起草模板含「背景/工作项/红线」固定节，禁止自动 finalize
- [ ] 首批 3 个目标文件落盘 plan/meta/*.yaml（schema 全字段 + acceptance 可判定）
- [ ] 门禁：对表黑盒（造一个全 done 的目标 → 必须产出 need_new_plan 与 draft；
      造一个全满足目标 → 必须产出 candidate_saturated）；js 门全绿
- [ ] 文档：plan/meta/README.md（schema 说明 + 何时新建目标 + 退役流程）
      + USAGE 增「元计划对表」一节

## 红线

- **不自动 finalize**：元计划永远只能产 draft，入池必须经人/管家显式 finalize
- **元计划单向派生**：meta 文件不得由执行层回写（执行 agent 禁止改 plan/meta/）
- **不膨胀**：目标数上限不设但每次新增需在 notes 写理由；saturated/retired 及时清理
- Marvis 未提交文件面不动；全程无窗；复用既有 priority/验收口径不造新词
