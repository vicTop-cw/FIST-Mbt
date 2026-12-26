# T0r54 · fist_longrun_baton 交接包：生成/消费契约

> 状态：契约定稿（只读盘点产出，零代码改动）· 2026-11-25
> 执行者：AtomCode（fist-mbt 任务池，ns=autoplan）
> 前置：T0r53 已落 longrun P0 最小闭环（checkpoint/resume），core 已预置 `Task::with_baton`（core_task.mbt:328 注释点名供 `fist_longrun_baton` 复用）。

## 1. 定位与现状

`fist_longrun_baton` 是长程接力的**第三件**（P1 入口）：T0r53 的 `fist_longrun_checkpoint` 写快照（任务体整包），`fist_longrun_resume` 恢复执行；本工具负责**单独更新接力棒**——不写快照、不动预算，只把「下一个执行者需要的东西」挂到任务行。

现状盘点（本轮只读实证）：

| 面件 | 状态 | 位置 |
|---|---|---|
| core 写入口 `Task::with_baton` | ✅ 已备 | `src/core/core_task.mbt:329`（更新 last_baton + updated_at，**预算不变**） |
| 幂等键 `Task::idempotency_add` | ✅ 已备 | `src/core/core_task.mbt:354`（append-only，重复键返 false） |
| 存储列 `last_baton` / `idempotency_keys` | ✅ 已备 | `src/store/store_sqlite.mbt:692/695`（TEXT / JSON 数组文本） |
| JSON 投影 | ✅ 已备 | `src/core/core_task.mbt:1084,1088`（last_baton / idempotency_keys 随任务体可见） |
| engine 层 baton 入口 | ❌ 未落 | `src/engine/engine.mbt` 无 baton 方法 |
| server 层工具注册 | ❌ 未落 | `src/server/server.mbt` 仅 checkpoint(:3599)/resume(:3649) |

## 2. 交接包 JSON 契约（唯一权威）

`last_baton` 是 UTF-8 JSON 文本（`""` = 无接力棒）。**字段齐全才可交接**——缺任一必填字段的包由消费端拒绝（fail-closed，不做尽力猜测，与 `parse_snapshot` 同风格）：

```json
{
  "format": "fist-longrun-baton-v1",
  "task_id": "<任务id，必填>",
  "written_at": "<ISO8601 时间戳，必填>",
  "written_by": "<交接方 agent 身份，必填>",
  "context": {
    "summary": "<当前所处阶段与局面的自解释描述，必填>",
    "checkpoint_path": "<关联快照路径，可空串=无快照>",
    "artifacts": ["<本轮产出物路径，逐条列，没有则空数组>"]
  },
  "progress": {
    "done": ["<已完成步骤，必填（可为空数组但键必须在）>"],
    "remaining": ["<未完成步骤，必填>"],
    "budget_used": <任务行 budget_used 读数回显，整数>
  },
  "next_step": {
    "instruction": "<下一步指令（可直接执行的一句话），必填>",
    "entry_hint": "<恢复入口提示，如先 fist_longrun_resume 再 claim，必填>",
    "acceptance": "<下一步的验收标准，必填>"
  },
  "idempotency_key": "<本次交接唯一键，必填，推荐 `baton-<task_id>-<序号或时间戳>`>"
}
```

### 字段裁决

| 字段 | 必填 | 消费端缺它时 |
|---|---|---|
| format | ✅ | 拒绝（不是本工具的包） |
| task_id | ✅ | 拒绝（无法确认归属） |
| written_at | ✅ | 拒绝（无法审计交接时序） |
| written_by | ✅ | 拒绝（自报身份口径同 BUG-430 公告，仅审计用） |
| context.summary | ✅ | 拒绝（无上下文即无可接力性） |
| progress.done / remaining | ✅ | 拒绝（进度不完整） |
| next_step 三键 | ✅ | 拒绝（无下一步指令不叫接力棒） |
| idempotency_key | ✅ | 拒绝（无法防重复交接副作用） |
| context.checkpoint_path / artifacts | ⬜ | 空值合法 |

## 3. 生成契约（写侧）

1. **入口形态**（P1 接线时）：`fist_longrun_baton(task_id, baton_json, agent?)`。
2. server 层职责：参数面 + ACL + 回执（同 checkpoint 模式，server.mbt:3599 范式）；裁决下沉 `src/longrun/longrun.mbt` 纯函数（判例-29）。
3. engine 层职责：`get_task` → **校验 baton_json 契约**（§2 全必填字段 + `task_id` 一致）→ `Task::with_baton(baton_json, now)` → `update_task` 落库。**不写快照、不改 budget_used**（那是 checkpoint 的事；`with_baton` 语义已钉死，longrun_wbtest.mbt:285 有格）。
4. 幂等：交接键按 §2 生成；写入前查 `has_idempotency_key`，命中则原样返回成功（重复交接不产生第二次写入）；未命中则 `idempotency_add(key)` 同批落库。
5. 审计：`task_event_log(ns, task_id, "longrun_batoned", agent, "", ts)`（对齐 checkpoint 的 `longrun_checkpointed`，server.mbt:3642）。

## 4. 消费契约（读侧）

1. 消费端 = 接任执行者。入口：`task_query` 读回任务体的 `last_baton` 字段（JSON 投影已可见），或 resume 后从任务行取。
2. 消费前三道门（顺序即契约）：① `last_baton != ""`；② JSON 可解析且 `format == "fist-longrun-baton-v1"`；③ §2 必填字段全齐且 `task_id` 与当前任务一致。任一不过 ⇒ **不得开始执行**，报错点名缺哪层。
3. 消费副作用顺序：`fist_longrun_resume`（若状态非已领取）→ 读 baton → 按 `next_step.instruction` 执行 → 完成一步用同一 `idempotency_key` 前缀（如 `<key>-step1`）登记，防中断重入后重做。
4. 消费端**不删不改** `last_baton`：它由下一次交接覆盖（with_baton 语义），历史接力链靠 task_events 审计面回溯。

## 5. 验收与回归锚点（给 P1 接线轮）

- 白盒：`with_baton` 不动预算（已有）；baton 契约校验纯函数（缺各必填字段必红 + 合法包不误红，变异对照必配——判例-30/31）。
- 幂等格：同键二次写入 `has_idempotency_key` 命中、budget_used 不变。
- 集成格：checkpoint→baton→resume 全链后 `last_baton` 为新包且 `checkpoint_path` 仍在（baton 不抹快照）。

## 6. 交接包（本任务的交付自证）

```json
{
  "format": "fist-longrun-baton-v1",
  "task_id": "T0r54",
  "written_at": "2026-11-25T00:00:00+08:00",
  "written_by": "atomcode-autoplan",
  "context": {
    "summary": "longrun_baton 生成/消费契约定稿；现状盘点证实 server/engine 层 baton 工具未落，core/store 面已全部就绪",
    "checkpoint_path": "",
    "artifacts": ["docs/plans/2026-11-25-longrun-baton-handover-contract.md"]
  },
  "progress": {
    "done": ["盘点 core/store/engine/server 四层现状", "定稿交接包 JSON 契约与字段裁决", "写生成/消费两侧契约与 P1 验收锚点"],
    "remaining": ["P1 接线：engine baton 入口 + server 工具注册 + 白盒/集成测试（按 §5 锚点）"],
    "budget_used": 0
  },
  "next_step": {
    "instruction": "按 §3/§5 在 engine 层落 FistEngine::longrun_baton 并注册 fist_longrun_baton 工具",
    "entry_hint": "先 fist_longrun_resume 取回上下文；契约真源以本文档 §2 为准",
    "acceptance": "moon test --target js 全绿且新增白盒含变异对照"
  },
  "idempotency_key": "baton-T0r54-20261125"
}
```
