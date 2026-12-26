# T0r120「修复闭环门禁」交付报告

- **任务**：T0r120 · ns=`autoplan` · P19《BugHunter 自治环》工作项「修复闭环门禁」
- **执行身份**：workbuddy（接力棒派发，`created_by=human_steward`）
- **日期**：2026-11-25
- **口径真源**：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md` L44-46
- **约束遵守**：只读盘点 + 最小改动；**未碰 `.git`**（P19 红线 L48-55 逐字含此条）⇒ 本任务不做 git 提交，交付物全部落盘。

## 结果摘要

给「已派修复项」落了一个**管家侧可执行的验收口径**，把 P19 的三格要求变成每轮巡检能真跑的判据：

> 修复后 `moon test --target js` 全绿 ＋ 新增回归锁（变异对照必红）＋ 对应 `memory/bugs.md` 条目标 FIXED 并留证据链接。

- 新建 `scripts/check_fix_acceptance_gate.py`：三格交叉核对，**只读池 + 只读账本**（`mode=ro`），零写盘、零网络、零子进程。
- **不是第三份写侧实现**：写侧硬门已在 `src/server/bugreport.mbt::bug_fix`（R105 二选一）与 `gen_plugins.ledger_status`（FIXED↔小记互锁四门）；本件只做交叉核对，正则经 importlib **复用** `RE_BUG_HEAD` / `RE_BUG_STATUS` / `RE_FIXED_IDS`，不另造第二份（判例「同一规则多份实现」）。
- 现状读数 `PASS_EMPTY`（验收面合法为空）rc=0：池内唯一写 BUG 号的修复单 `T0r123`（BUG-652）仍是**待领取**，未到终态 ⇒ 不判红、只计数。

### 产出物路径

| 形态 | 路径 | 说明 |
|---|---|---|
| 判据（新增） | `scripts/check_fix_acceptance_gate.py` | 413 行；`--selftest` / `--db` / `--bugs` / `--list-face` |
| 电池执行面 | `scripts/run_guards.py` `SPECIAL_CASES` L387-388 | 无参格 + `--selftest` 格，各 `expect=0` |
| 索引登记 | `scripts/README.md` 新条目（`fist_gateway.py` 条目前） | 防落库后被 `check_scripts_index` 点名缺登记 |
| 本报告 | `reports/2026-11-25-T0r120-fix-acceptance-gate-report.md` | — |

## 三格判据（缺一即红，逐格点名）

| 格 | 口径 | 数据源 |
|---|---|---|
| ① 全绿读数 | 该任务 `specs(spec_type='check')` 最新一条 `status=='passed'`，且 `created_at >= 任务 created_at`（**旧绿不算数**） | `.fist-mbt/data/autoplan.db` |
| ② 回归锁 | 账本该条目段内出现锁 token（`_test.mbt` / `_wbtest.mbt` / `回归锁`；或按 R105 写明「不需锁 / 不需要锁 / 无回归锁」） | `memory/bugs.md` |
| ③ 标 FIXED | 抬头状态 == `FIXED`，且存在点名该编号的 `### FIXED(... / BUG-n)` 小记 | `memory/bugs.md` |

**入面口径（定死）**：`status ∈ {已完成, 待验收}` ∩ **任务描述里点名 `BUG-n`**（只认正向关联）。未完成的一律不入面但**计数报出** —— 门禁管闭环不管派发，否则每轮都被一张还没人认领的单染红。

**为何刻意不收账本 `- task_id:` 反向关联**：实测 143 行 / 去重 97 个 tid，落在本池 45 个、其中终态 43 个，但 `T0r2`…`T0r51` 是**编号复用的历史任务**（早已不在池里），收进来等于把「存量回溯」当「已派修复项闭环」，19 条会立刻因缺格① 判红。

## 证据（实测读数）

判据三档 rc 契约，逐档真跑：

| 跑法 | 读数 | rc |
|---|---|---|
| `--selftest` | `SELFTEST OK（16 格：反向对照 2 / 三格违例 7 / 变异对照 4 / 自拒与解析 3）` | 0 |
| 真跑现状 | `验收面任务：0 条（池内共 138 条）` + `T0r123(待领取,['BUG-652'])` + `PASS_EMPTY` | 0 |
| `--definitely-not-real` | `[FATAL] 未知参数 …（rc=2）` | 2 |

**违例路径**（临时合成库副本，未碰真库）：A 缺读数+账本 OPEN ⇒ rc=1（点名格①③×2）；B 补新鲜 passed 但仍 OPEN/无小记 ⇒ rc=1（点名格③×2）；C 段内本无锁 token ⇒ 正确判合规（该条 `- 修复方向` 行本来就写了 `store_fb_test.mbt`，属账本真实内容）。

**一处真缺陷已修**：段边界原取「到下一条 BUG 抬头为止」，会把账本里 **39 处跨段落款**（历史补录，如 BUG-73 段内连续落款 BUG-61~66）整块吞进**前一条**正文，格② 于是能拿邻条的话充数。量化口径差落在 **113 条**条目上（不是理论边角）⇒ 边界改为取「下一条抬头」与「下一个 `### FIXED(` 小记」之**更早者**，并补两格变异对照锁住它（抽掉/退化即红）。

**外部门**：

- `check_fmt_gate.py` → `moon fmt --check rc=0` / `PASS 格式干净`（本任务零 `.mbt` 改动，该门仍跑）rc=0
- `check_arg_face_strict.py` → `PASS 参数面全部严格：102 把判据遇到未知旗标都拒绝出绿（rc≠0）`
- `check_selftest_hermetic.py` → 本件**零命中**（自检静态链不触及 `__file__` 派生真仓锚点）

**基线对照（用于归因，不是自我表扬）**：HEAD 版 `run_guards --list` 与工作树读数**逐项相同**（`rulers=174 ci=49 battery=130 missing=2`，差值全 0）——因为电池宇宙取 **git 跟踪面**，本脚本未跟踪 ⇒ 尚未计入尺数；两格已由直接运行验证 expect=0（无参 rc=0、`--selftest` rc=0）。

## 资源消耗

- 单 agent（workbuddy）直接执行，未派子代理（最小改动 + 只读盘点，无可分流的独立子任务）。
- 未跑 `moon test`：本任务**零 `.mbt` 改动**，改动面为纯 Python 判据与两处文档/登记；`moon test` 对本改动不提供任何信号（不为凑验证而跑全量）。
- token / 耗时：以会话实际为准，未单独计量。

## 任务分配记录

| 角色 | 任务 | 结果 |
|---|---|---|
| workbuddy（本 agent） | 只读盘点三面 → 定口径 → 写判据 → 登记电池/索引 → 自检与基线对照 | 完成 |

## 遗留风险

1. **`run_guards --selftest` 当前红 1 格**：`repo-current-has-no-orphan-guard got=1 want=0`。点名对象是 `pack_exe_to_md.py` 与 `blackbox/e2e_web_agent_p1.py`（他方 WIP），**HEAD 版同格逐字复现同两条** ⇒ 既有红，非本任务引入；本任务的两格在电池面、不在缺面。
2. **`scripts/README.md` 的 `BATTERY-REGISTRATION` 锚点**（`rulers=171 battery=129 …`）现读落后于工作树（`174/130`）。差值经 HEAD↔工作树对照确认**全来自他方 WIP 的两份未跟踪脚本**；我的两格要等落库才进尺数 ⇒ 按 P19 红线「不动未提交改动面」，**不代他方追这个数**，留待该 WIP 收口或下笔落库时同批追。
3. **格② 只判 token 存在，不校验 token 与修复的语义绑定**。段边界已修（不得借邻条），但同段内若有多条锁提及，本判据不分辨「哪条锁对应本次修复」。这是判据的已知力量上限，写进了 docstring。
4. **「由管家巡检验收」尚未接线**：`scripts/butler_patrol.py` 正被他方大改（+311 行 WIP），本任务**不接**，避免带走他人改动。判据本身已是可被任意调用方直接跑的形态。
5. **验收面当前为空 ⇒ 判据的「真红」路径只被合成夹具证明过**，池里还没有走到终态的修复单来实弹检验格①。`T0r123`（BUG-652）认领并完成后，本判据会首次遇到真面。

## 后续建议

1. `T0r123`（BUG-652）进入终态后，跑一次 `python scripts/check_fix_acceptance_gate.py` 做**首次实弹**；若它判红，先自查是不是账本 `- 修复方向` 的计划性文字被当成了锁证据（本次 C 格已暴露这一形状）。
2. 落库那笔提交**同批**追 `scripts/README.md` 锚点，并顺手核 `check_battery_count_doc`（它因上述两份他方缺面而自检红）。
3. 若要兑现「管家巡检验收」，在 `butler_patrol.py` 收口后加一格调用本判据（它已具 `--list-face` 可观测输出）。

## 超额内容

- 修复判据自身缺陷：段边界跨段落款吞并（113 条口径差 + 39 处越界落款），并补 2 格变异对照。
- 自检汇总行改为**从已执行格子名反解**（去掉手写旧计数，对齐 J10「自述==实现」）。
- 删掉收窄口径后已无人使用的 `TASK_ID_RE` 常量与「双向关联」旧自述。

## 来源

- 口径真源：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`（L44-46 三格；L48-55 红线）
- 台账：`.fist-mbt/data/autoplan-plans.json`（`items[5].task_id=T0r120`）、`.fist-mbt/data/autoplan.db`（138 条任务 / `specs`）
- 账本：`memory/bugs.md`（642 抬头 / 585 FIXED / 470 条 `### FIXED(` 小记）
- 复用面：`scripts/gen_plugins.py`（`RE_BUG_HEAD` L101 / `RE_BUG_STATUS` L109 / `RE_FIXED_IDS` L114）
- 写侧真源：`src/server/bugreport.mbt::bug_fix`（L853-970，R105 evidence 硬门）
