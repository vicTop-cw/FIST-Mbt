# T0r99 · 五态提示目标状态串自证报告

日期：2026-11-25 ｜ 任务号：T0r99 ｜ namespace：autoplan ｜ 执行身份：freebuff

## 结果摘要

为「执行被拒出路文案」`Task::execute_exit_hint`（`src/core/core_task.mbt:708-722`）补上**文案自证**：
在既有白盒锁文件 `src/core/core_task_execute_hint_wbtest.mbt` 中新增两格，把文案里的
**目标状态串**与域迁移方法的**真实落态**逐条对表，并附一格变异对照。

R145 原有三格只钉「9 态非空 / 动词名存在 / 可执行三态同句」—— 这些格子**挡不住方向错**：
`contains("retry")` 对 `"retry（→已领取）"` 照样绿，而真实落态是执行中，用户照做仍然失败。
本次补的正是这一层。

产出物路径（仅 1 份改动，最小面）：

| 路径 | 作用 |
|---|---|
| `src/core/core_task_execute_hint_wbtest.mbt` | 新增 `task_of()` 夹具 + **锁 4**（目标串↔实际落态对表）+ **锁 5**（源码变异对照） |

未改动任何生产代码；`src/core/core_task.mbt` 保持他方 WIP 原样（工作树 diff 197 行非本任务所加）。

## 关键设计决定

1. **对表基准选域对象，不选 engine 包装**。`engine.reopen_task` / `retry` / `resume_task`
   都是 `pub fn`，但签名要 `FistEngine` + 已落库 task_id + `store.get_task`，
   而状态迁移本身全部委托给域对象（`engine.mbt:1350` `t.reopen()` / `:1386` `t.reject(...)`
   / `:1412` `t.retry()` / `:1462` `t.resume_task()`，四处各一处、无第二份实现）。
   ⇒ 域对象即引擎层的唯一真源，拿它对表等价且不引跨包依赖。判例-29 同族：
   机制格要对准**机制所在的那一层**，不是对准最外层包装。
2. **`待领取` 行不写 `（→…）`**，只给动词 `claim`；它的目标态由对表段用域方法钉住，
   文案侧沿用锁 1/2 的非空 + 动词名。不为了凑形式给该行硬加括号串。
3. **`已完成` 行有两个目标串**（`reopen_task（→已领取）` + `execute（→执行中）`），
   两格都进 cases —— 只断言第一个会漏掉第二个漂移。
4. **夹具走 `from_db`**（与既有 `st_of` 同路），不直接构造枚举变体。

## 证据（实测读数）

| 项 | 读数 |
|---|---|
| `moon test --target js src/core` | **Total tests: 45, passed: 45, failed: 0** |
| `moon test --target js src/longrun` | **Total tests: 20, passed: 20, failed: 0**（无回归） |
| `python scripts/check_fmt_gate.py` | **PASS**（rc=0，格式干净） |
| 变异对照（临时把 `Paused` 分支改成 `（→执行中）`） | 锁 4 + 锁 5 **同时变红**（43/45）；恢复后回 45/45 |

变异对照自证：改坏被测代码后新加的两格确实红，证明它们真在读文案而非空转
（判例-29/判例-30 要求；改完已即时还原，`core_task.mbt` 与 HEAD 的 197 行 diff 全部是他方 WIP）。

## 资源消耗

单 agent 会话一轮完成；命令面：`moon test` × 4（含 1 次变异）、`check_fmt_gate.py` × 2、
`moon fmt` × 2、MCP submit/run_check×2/verify×1。

## 任务分配记录

| 角色 | 内容 |
|---|---|
| 指挥官 | 分流、任务包下发（T0r99） |
| 执行（freebuff，本会话） | 盘点 + 加格 + 变异自证 + 提交验收 |

## 遗留风险与后续建议

1. **同族第二处漂移仍在**（本任务红线外，未擅动）：`src/longrun/longrun.mbt:260`
   `resume_exit_hint` 的 `Completed` 行写着「reopen_task（**→待领取**）」，
   而 `engine.reopen_task` 实际落「已领取」——与 core 侧 `:718` 是同一条病灶的**两份实现**
   （判例「同一规则多份实现」）。该函数目前 `pub` 面无测试覆盖（`grep` 全仓仅定义处 +
   `:244` 调用处），建议下一单按本文件的对表手法补一格。
2. 本仓惯例：新增「文案目标串」类断言时，宜同步在 longrun 侧补齐，否则两处文案会各自漂移。

## 超额内容

无。未新增生产代码、未改 `.mbti`（白盒测试不进接口面）、未触碰计数面（故不需要 `gen_plugins.py`）。

## 来源

- 计划：`fist-mbt/plan/active/2026-11-25-dispatch-and-stale-gaps.md` 工作项 2
- 真源：`src/core/core_task.mbt:708-722`（`execute_exit_hint`）、`:798`（`reopen`）、
  `:900`（`reject`）、`:942`（`retry`）、`:972`（`resume_task`）、`:638`（`claim`）
- 引擎委托点：`src/engine/engine.mbt:1350 / :1386 / :1412 / :1462`
