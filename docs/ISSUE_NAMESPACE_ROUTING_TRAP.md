# fist-mbt 问题报告：`store_open` 打开的命名空间对 read **与 write** 工具**都不生效**（namespace 路由静默陷阱）

- **报告时间**：2026-10-24
- **报告人**：Pentad 统帅（在 Pentad 项目 `E:\IDEProjects\AI\Pentad` 中跑 fist-mbt 全链路自驱时发现）
- **fist-mbt 版本**：`0.3.10`（`E:\IDEProjects\AI\FIST-Mbt`）
- **严重度**：**高（隐蔽性）**——`publish` 成功回显 task_id 与 namespace，但紧接着 `get`/`task_plan_deep` 报
  `task not found`，且 `claim`/`execute`/`verify`/`archive` 同样受影响。**看起来像任务凭空消失**，
  实为查错库。**写入落错库比读错库更危险**（数据被写到无关库而不报错）。任何 `store_open → publish →
  claim/execute/verify/archive` 闭环的 MCP 客户端都会踩中。

## 复现

### 读工具（R37 实测）

```python
store_open(namespace="diag-probe", scratch=true)
#   → {"active_namespaces":["diag-probe"], ...}
publish(project_dir="/proj/demo", namespace="diag-probe",
        description="测试任务", created_by="human_steward")
#   → {"task_id":"T0", "namespace":"diag-probe", "message":"已发布根任务"}
get(task_id="T0")                                    # ← 不带 namespace
#   → {"error":{"code":-32000,"message":"task not found: T0"}}    ❌
get(task_id="T0", namespace="diag-probe")            # ← 显式带 namespace
#   → 命中任务 ✅
```

### 写工具（R41 实测）——**BUG-407 影响面扩大**

```python
claim(task_id=T0, assignee="pentad-commander")                     # ← 不带 ns
#   → {"error":{"code":-32000,"message":"task not found: T0"}}    ❌
claim(task_id=T0, assignee="pentad-commander", namespace="diag-probe")   # ← 带 ns
#   → 命中 ✅
```

`execute`/`verify`/`archive` 同样需要显式传 `namespace`，否则 `task not found`。

**实际踩坑**：`scripts/award_demo.py`（fist-mbt 全链路能力链 demo）在
`publish → task_plan_deep` 环节报 `RuntimeError: task_plan_deep: task not found: T0`。

### 仓库自带 DEMO 脚本的同类遗漏（R44 实测）

`scripts/award_demo.py` 已给 `store_open`/`publish`/`status_summary`/`board_ascii`/`health_check`/
`circuit_*`/`task_triage`/`selfdrive_pick_next`/`project_health` 传 `namespace=NS`，
但 **`task_plan_deep`/`get`/`claim`/`execute`/`submit`/`verify`/`task_challenge`/`evolve_critic`/
`reserve_scope`/`reserve_check`/`dag_cost_route`/`executor_route`/`cost_budget_split`/
`executor_auction`/`progress_gate`/`phi_accrual`/`saga_register`/`saga_repair`/`plan_revise`/
`goal_drift_check`/`tx_contract`/`eval_feedback` 均缺 `namespace=NS`**。
这就是 R37 我跑 `award_demo.py` 时在 `publish → task_plan_deep` 报
`RuntimeError: task_plan_deep: task not found: T0` 的直接原因。

**结论**：BUG-407 的根在服务端（默认 ns="default" + 静默回退），但**本仓库自带的 DEMO 脚本**
也没能绕开它——说明"显式传 namespace"这一契约对内部调用者也不透明，脚本作者本人都会漏。

## 根因（已定位到具体代码）

- `src/server/server.mbt` 的 **read 与 write** 工具参数 `namespace` **默认 `"default"`**：
  - `get`（L2118-2120）：`"namespace": string_prop("可选：目标命名空间（默认 default；…）")`
  - `task_plan_deep`（L2197-2199）：同上，`默认 default`
  - `claim` / `execute` / `verify` / `archive` / `submit` 等 write 工具：同样 `默认 default`
- `engine_for_ns(ns)`（L63-72）：`ns==""||ns=="default"` → 默认库；其他合法 ns 若**尚未 open** → **静默回退默认库**。
- 于是 `store_open` 打开的 ns 只**回显**（`active_namespaces` 数组里能看到），**但不改变**后续 read/write
  工具生效的 ns。调用方若只按回显以为"已切到该 ns"，再调 `claim(task_id)`（不带 ns）→ 落进 `default` 库 →
  `task not found`。

**关键**：`active_namespaces` 是**状态回显**，不是**生效承诺**。schema 里写的是"默认 default"，
**没有警告**"用 store_open 打开的 ns 不会自动生效，必须显式传入"——这就是静默陷阱。

**比读错库更危险的是写错库**：若 `default` 库里恰好有一个同名 `task_id`（如 `T0`），
`claim(T0)`（不带 ns）可能**对别的项目**的 T0 生效——跨项目污染。

## 建议修法（择一）

- **A（推荐，最小侵入）**：`store_open` 把打开的 ns 记为 **session 当前 ns**；read/write 工具
  （`get`/`list`/`task_plan_deep`/`claim`/`execute`/`verify`/`archive`/`board_ascii`…）未显式传 `namespace`
  时默认用它；显式传 `default`/空 仍回退（保留旧语义与跨库显式指定）。
- **B**：read/write 工具 `namespace` 缺省时不再静默回退默认库，而是**先查 session active ns**，
  无则提示"先用 store_open 或显式传 namespace"（fail-loud，避免静默错库）。
- **C（文档侧）**：至少把 read/write 工具 schema 的 namespace 说明改成
  "⚠ 默认 default；用 store_open 打开的 ns **不会自动生效**，必须显式传入"，
  并在 `store_open` 回显里点一句"后续 read/write 请显式带 namespace=…"。

## 判据（验收标准）

> `store_open(ns=X)` 后 `get(task_id=<X 中刚发布的任务>)`（**不带** namespace）应命中；
> 且 `claim(task_id, assignee)`（**不带** namespace）应命中；
> 或 fail-loud 提示缺 ns，而不是静默 `task not found`。
