# T0r98 报告：修正 `execute_exit_hint` 的 Completed 态文案

- 任务：T0r98（ns=autoplan）
- 执行身份：atomcode
- 日期：2026-11-25
- 状态：已完成并自我提交（commit `c71404529`）

## 一、结果摘要

`Task::execute_exit_hint` 对「已完成」态给出的出路文案把 `reopen_task` 的目标状态写成
「→待领取」，与引擎实落态不符。已改为与实现一致，并补上进入执行中的下一步动作。

**改动路径（唯一）：`src/core/core_task.mbt:718`**

改前：

```
"已完成→原地更正交付物请 reopen_task（→待领取）后重新走链路，勿新建任务覆盖旧账"
```

改后：

```
"已完成→原地更正交付物请 reopen_task（→已领取）再 execute（→执行中），勿新建任务覆盖旧账"
```

## 二、证据（file:line）

文案必须对齐的三处实现，逐条读过：

| 位置 | 内容 | 结论 |
|---|---|---|
| `src/core/core_task.mbt:798-805` | `Task::reopen`：`Archived` 拒绝；`Rejected`/`Paused`/其余分支一律 `Ok({ ..self, status: Claimed })` | 实落 **已领取** |
| `src/engine/engine.mbt:1341-1342` | 函数注释「回滚/重派：任意非归档任务 -> 已领取」+ `FistEngine::reopen_task` | 同上，engine 层无第二落点 |
| `src/core/core_task.mbt:693-704` | `Task::execute` 收 `Splitting \| Claimed \| Executing` | reopen 落到已领取后需再 execute 才入执行中 |

同表其余四行的目标状态串也逐条核对过，与 core/engine 实态一致，未改：

- 待领取 → claim（`Task::claim`）
- 已打回 → retry（→执行中）（`core_task.mbt:942-944`）
- 待验收 → reject（→已打回）再 retry（→执行中）（`reject_task` / `retry`）
- 已暂停 → resume（→已领取）（`core_task.mbt:972-974`）

## 三、分析

原缺陷形状是「文案说 A、实际 B」：调用方按「→待领取」预期，reopen 后发现任务已在自己
名下（已领取且 assignee 被清），与文案不符，排障时被误导；同时原句「后重新走链路」没点明
第二步是 `execute`，而这正是 reopen 后唯一能让任务进入可执行态的动作。

本次选择**只改文案不改实现**：`reopen` 落「已领取」是既有的公共状态机语义（heal /
watchdog / supervisor 都依赖它做重派），改落点等于改一条公共迁移，影响面远大于文案。

## 四、验证（实测读数）

```
python scripts/moon_test_env.py --target js src/core
→ 汇总：Total tests 43 / passed 43 / failed 0
```

既有白盒锁 `src/core/core_task_execute_hint_wbtest.mbt` 三锁全部仍然成立：
9 态非空、已完成/已归档含 `reopen_task`、可执行三态句式统一。未新增断言——该文件的
锁 2 只校验动作名存在，不校验目标状态串，若要钉住「文案里的状态串 == 实态」需要另立
断言（本次超出最小改动范围，见缺口）。

## 五、资源消耗

| 项 | 值 |
|---|---|
| 代码改动 | 1 文件 / 1 行（+1 −1） |
| 提交 | `c71404529`（`fix(core): 修正 execute 出路的 Completed 状态文案（T0r98）`） |
| 测试 | `src/core` JS 目标 43/43 |
| 工具链 | moon 本机钉版；`moon fmt` 未改动本文件；`.mbti` 只含签名不含文案，无需同步 |

## 六、遗留风险与缺口

1. **同族漂移仍在别处（未修，超出本单边界）**：同样的错误口径还出现在
   - `src/longrun/longrun.mbt:260`：「已完成→如需续做请 reopen_task（→待领取）」
   - `docs/AGENTS-mcp-inventory.md:26`：`reopen_task` | 重开已归档/已完成任务（回待处理）

   本次只改了任务点名的 `core_task.mbt`。这两处建议另立任务收口，否则同一错误口径仍有两个出口。

2. **没有回归锁钉住这个一致性**：现有白盒锁只验动作名，不验目标状态串。要把「文案里的
   状态串 == engine 实态」变成硬门，需要在 `core_task_execute_hint_wbtest.mbt` 增加一格
   断言（例如断言 `execute_exit_hint(Completed)` 含「已领取」且不含「待领取」）。
   本单为最小改动未加，建议作为后续收口项。

3. **`Completed` 行未提及 `pause` 之外的其他出路**：与本单无关，仅记录现状。

## 七、提交纪律说明（过程留痕）

`src/core/core_task.mbt` 工作树版本混有**他方未提交 WIP**（T0r53 longrun 恢复面，
7 个 hunk，含新字段与新函数）。为避免裸 `git commit -- <path>` 把整份工作树版本落盘带走
他人工作，采用了精确隔离流程：

1. 备份工作树全文 → `temp/core_task.worktree.t0r98.bak`（sha256 `8ef891fe4…`）
2. `git checkout -- src/core/core_task.mbt` 回退到 HEAD 干净态
3. 只重放我的单行改动（此时 `git diff HEAD` 恰好 1 个 hunk）
4. `scripts/commit_scoped.sh temp/t0r98_msg.txt src/core/core_task.mbt`
   → 6 道校验通过，落盘面与申报面逐字相等
5. 提交后把备份全文写回工作树（sha256 与备份一致 `8ef891fe4…`），T0r53 的 7 个 hunk 完好

核对：`git show --stat HEAD` 只含 1 个文件；`HEAD:src/core/core_task.mbt:533` 为新文案。
