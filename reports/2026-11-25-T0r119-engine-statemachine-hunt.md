# T0r119 扩面狩猎 · engine.mbt 状态机 / engine_rsv.mbt challenge 链

- 轮次：四模式流水线自我迭代 · Round（T0r119「扩面狩猎一轮」，P19 缺口 3/4）
- 执行：codearts · 2026-11-25
- 红线遵守：**只读 src**（`engine.mbt.bak` 为唯一一次备份、未改动 src）；未动 `.git`、未动 `moon.mod`、未跑 `gen_plugins.py`
- 取证面：JS 产物 `_build/js/debug/build/cmd/cli/cli.js` + 隔离库（`FIST_DB_PATH` → `.fist-mbt/tmp/hunt_r119_probe/*.db`）
- 探针：`.fist-mbt/tmp/hunt_r119_probe/probe_state.py`（cases A/B/C/D）
- 结论：**1 条新缺陷（HUNT-119-A，中危）+ 1 条覆盖缺口（恒绿锁）**；另有 4 条候选经实证丢弃（见 §4）

---

## 1. HUNT-119-A：父任务不处于可 execute 态时，「最后一个子任务的 verify」静默丢掉归并，且回执报错指向无关迁移

### 1.1 现象（实测）

前置形态：根任务 `T0r9` 被 claim → plan(1) 拆出唯一叶子 `T0r9.1`，随后**父任务自己又走了 execute → submit**，落到「待验收」。
此时叶子走完整生命周期后验收：

```
[kid.verify] is_error=True ::            ← MCP 层报工具错误
kid final status   = 已完成 completed_by=human_steward
parent final status= 待验收 deliverable='父自述交付' assignee='worker-A'
```

JSON-RPC 错误原文：

```
{"jsonrpc":"2.0","id":14,"error":{"code":-32000,
 "message":"非法迁移: submit 要求状态 [执行中]，当前是 [待验收]"}}
```

重试同一子任务（调用方最自然的自救动作）：

```
{"jsonrpc":"2.0","id":17,"error":{"code":-32000,
 "message":"非法验收: 任务处于 [已完成]，需先 submit"}}
```

人工验收父任务**可以**成功（`VERIFY parent is_error=False` ⇒ 父转「已完成」）。

### 1.2 根因（代码定位）

`src/engine/engine.mbt:996-1043`（`FistEngine::verify` 的向上归并分支）：

```moonbit
if self.all_subtasks_completed(parent) {
  let original_status = parent.get_status().to_string()
  let pe = match parent.execute() {     // L1003
    Ok(x)  => x
    Err(_) => parent                    // L1005 ★ 静默回落：丢掉归并，且不带原因
  }
  ...
  match pe.submit() {                   // L1024 ★ 在"回落成原态"的父上再 submit
    Ok(p2)  => { ...update_task_if_status...; Ok(c2) }
    Err(e)  => Err(e)                   // L1036 错误冒泡给调用方
  }
}
```

- 域守卫（真源 `src/core/core_task.mbt`）：`execute` 只接受 `拆分中 | 已领取 | 执行中`（L693-704），`submit` 只接受 `执行中`（L726-）。
- ⇒ 只要父任务当时**不在**上述三态之一（实测 `待验收` 命中），`parent.execute()` 必 Err，`Err(_) => parent` 把父**还原成原样**，紧接着的 `pe.submit()` 又必然 Err（原态仍非「执行中」）⇒ 该 Err 一路冒到 MCP 层，成为 `verify(叶)` 的错误回执。
- 而叶子自身的 `complete()` 与落库发生在 L985-993，**早于**归并分支 ⇒ **叶子已是「已完成」、claim item 已释放，父任务却停在原态**，且错误文案只说「submit 要求状态 [执行中]」——既不提归并、也不提父任务 id，调用方无法据文案定位。

### 1.3 影响面

- 触发条件完全在正常流程内：**任何**「父任务先自己执行并提交、再去等子任务」的拆解树（指挥官审阅期的常见做法），只要**最后一个**子任务完成时父已处「待验收」，归并即被静默丢弃。
- 后果不是数据损坏（无并发覆盖，BUG-184 的 CAS 仍在），而是**流程静默脱轨 + 误导性报错**：
  - 叶子显示「已完成」，父任务永不自动进入待验收 ⇒ 递归拆解的自动归并链断裂；
  - 重试 verify 只会得到第二条同样无指向性的错误（子任务已终态）；
  - 唯一出路是人工 `verify(父)`（本次实测可用），但报错文案没有任何提示，属 BUG-59 的**同族残留**（BUG-59 修的是「提升后交付物为空导致三条门互锁」，未覆盖「提升本身被丢弃」）。
- 严重度建议 **medium**（不可逆性无、有出路、影响自动化编排正确性）。

### 1.4 对照格（干净输入不误伤）

同一探针 case C：父任务**不**提前 execute/submit（停在「拆分中」）⇒ 归并正常发生：

```
parent before leaves = 拆分中
CTRL kid.verify is_error=False
CTRL parent final    = 待验收 deliverable='[T0r10.1] 叶子交付C'
```

⇒ 缺陷只在「父不处于可 execute 态」时出现，非普遍性回归。

### 1.5 修法建议（本单不改 src，仅出方案）

1. **最小**：把 L1005 的 `Err(_) => parent` 改成显式分支 —— 父处「待验收」时视为**已经达成归并目标**（幂等返回 `Ok(c2)`，可附一条 note），其余不可 execute 态返回带父 id 与出路的 `Err`。
2. **更贴合语义**：归并前先把父 `reopen`/`resume` 到可执行态再走 execute→submit（会改变父的 `assignee`/交付物语义，需 commander 裁决）。
3. **文案**：无论哪种，`Err` 必须点名「父任务 X 处于 Y，归并未发生」，不得复用 `submit` 的迁移文案顶替。

回归锁建议：在 `src/engine/engine_promote_r6_test.mbt` 补一格「父处待验收时最后一个叶子 verify ⇒ 不再返回 Err 且父终态符合预期」。

---

## 2. 覆盖缺口：既有 BUG-59 回归锁对本缺陷**恒绿**

`src/engine/engine_promote_r6_test.mbt` 第二条（L70-95）正是「父节点已有交付物」形态，第 92 行写的是：

```moonbit
p6_finish_leaf(e, kids[0], "唯一叶子的交付", 3)
```

而 `p6_finish_leaf`（L25-36）内部对 `verify` 的结果 **`ignore(...)`** 直接丢弃：

```moonbit
ignore(e.verify(task_id=id, verifier="verifier", now~))
```

⇒ 该测试只断言最终 `status == "待验收"` 与 `deliverable` 未被覆盖；当归并中途 Err 时父仍停在原态，**断言照样通过**。这与 BUG-59 修前「5 个父节点全卡死却无人知晓」是同一类失效：**锁的存在不等于锁在看**。判例-29「机制格 ≠ 实现路径格」在此处的具体形态 = 用 `ignore` 把被测的失败吞掉。

修法建议：`p6_finish_leaf` 改为返回 `Result` 或让调用点断言 `verify` 为 `Ok`；否则该文件对「归并真的发生了」零覆盖。

---

## 3. 取证可复现命令

```bash
cd E:/IDEProjects/AI/FIST-Mbt
python .fist-mbt/tmp/hunt_r119_probe/probe_state.py A   # 缺陷形态（ns=hunt-r119，隔离库）
python .fist-mbt/tmp/hunt_r119_probe/probe_state.py C   # 对照格（父停拆分中 ⇒ 归并正常）
HUNT_RAW=1 python .fist-mbt/tmp/hunt_r119_probe/probe_state.py A   # 打印 JSON-RPC 原始 error
```

探针只写 `.fist-mbt/`（已被 `.gitignore` 覆盖），不触碰仓库跟踪面。
