# FIST-Mbt 使用文档（USAGE）

> 版本：`vicTop-cw/fist-mbt@0.3.17`（MoonBit，MCP Server）
> 日期：2026-09-12 ｜ 定位：**实操调用手册**。README.md 是项目概览，本文件是「如何真正用它」的手把手文档，
> 全部示例均来自本机实机运行（JSON-RPC over STDIO）的真实输出，非凭空构造。
>
> **覆盖边界（2026-09-26 明示，BUG-30）**：本手册演示的是到 0.2.3 为止的调用面。0.2.4 起新增的
> **四模式流水线（寻虫→修复→验证→打磨）、`issue_scan` / `report_bug` / `call_log` / `output_validate` /
> `laya_decide` / Omega 强验证**等能力**不在本文件**——用法看 `AGENTS.md` 的工具表与
> `templates/pipeline_mode_*.md`（那才是当前主用法的权威叙述）。按本手册学不到本轮实际在跑的那套流程，这是有意的分工，不是遗漏。

---

## 1. 它是什么

**定位一句话**：fist-mbt 是 **AI 自驱式开发的项目管理者**——一等的打磨对象是**自驱**与**递归拆解**，
并且用它自己的这两件能力迭代自己（README.md 首行同源，此处不另起口径）。

FIST 指挥官任务分配体系（原 Python 版 FIST）的 **纯 MoonBit 原生重写 + MCP 化** 作品
（2026 MoonBit 九月黑客松）。对外暴露一个 **STDIO 传输的 MCP Server**（也支持 HTTP/SSE 桥接），
任何 MCP 客户端拉起可执行文件后，即可通过标准 `tools/call` 完成任务的
**发布 → 认领 → 拆分 → 执行 → 提交 → 验收 → 归档** 完整闭环。

协议层使用 [`colmugx/mcp`](https://mooncakes.io/colmugx/mcp)（Apache-2.0，协议版本 `2026-07-28`）。

> **证据面**：本手册的示例是本机实跑，但"这套编排真的更好"这件事由伴生仓 **fist-evidence**
> <https://github.com/vicTop-cw/fist-evidence> 承担——三组受控实验（A/B 编排对照 / 三方合并裁决 /
> 复杂度阶梯含裸跑幻觉实锤）+ 十份真实项目驱动实例（覆盖八项目），报告/日志/裁判测试一字可回溯。
> 引用实验结论请以该仓 `stories/experiment-0*.md` 与 `stories/evidence/` 原件为准（该路径属伴生仓，本仓无 `stories/`）。

---

## 2. 前置与构建

依赖：MoonBit 工具链 ≥ `0.1.20261207`（本仓使用 `is` 模式匹配表达式，更早的工具链在 `moon check` 阶段即红）。

```bash
moon check                  # 类型检查
moon build --target native  # 原生后端
moon build --target js      # JS 后端（Node 运行）
moon test                   # 全部测试（148 项）
```

本机常用启动产物：

| 后端 | 产物路径 |
|---|---|
| JS | `_build/js/debug/build/cmd/cli/cli.js`（`node` 运行） |
| native | `_build/native/debug/build/cmd/cli/cli.exe` |

---

## 3. 启动一个 MCP Server

```bash
# 方式 A：JS 后端（Node）
node _build/js/debug/build/cmd/cli/cli.js

# 方式 B：原生后端
./_build/native/debug/build/cmd/cli/cli.exe

# 方式 C：HTTP/SSE 桥接（可选）
FIST_MCP_PORT=3000 python scripts/run_fist_mbt_http.py
```

- 启动后进程在 **STDIO** 上按行读取 JSON-RPC 2.0 请求、按行回写响应，直到 EOF 退出；
- 数据库内建为 SQLite，文件名为 `fist-mbt.db`，落在 **当前工作目录**（已被 `.gitignore` 的 `*.db` 忽略，不污染仓库）；
- 如需隔离数据，可在一个新空目录下启动（本文件第 7 节实录即在隔离目录完成）；
- **落盘日志（BUG-538）**：serve 把关键生命周期事件（server 启动 / spawn 起止 / 崩溃钩子）追加写
  `<FIST_DB_PATH 所在目录>/server.log`（db 路径是裸文件名时退 **cwd**；真源 `SqliteStore::default_db_path()`）。
  `FIST_SERVER_LOG=<路径>` 显式覆盖；`FIST_SERVER_LOG=off`（大小写不敏感）关闭。
  日志**只写文件、绝不碰 stdout/stderr**（MCP STDIO 纯净性，`check_mcp_stdio_purity` 同口径）；IO 失败静默降级，不影响服务。

---

## 4. 协议接入要点（易踩坑）

FIST-Mbt 的 `tools/call` 等请求，`params` 中 **必须携带 `_meta` 字段**，且键名必须带
`io.modelcontextprotocol/` 前缀（不带前缀会报 `Missing required _meta field`）：

```json
{
  "io.modelcontextprotocol/protocolVersion": "2026-07-28",
  "io.modelcontextprotocol/clientCapabilities": {},
  "io.modelcontextprotocol/clientInfo": {"name": "my-client", "version": "0.1.0"}
}
```

> 本机实测：直接调 `tools/list` / `tools/call` 即可工作，无需先走完整的 `initialize` 握手。
> `initialize` / `notifications/initialized` 会返回 `Method not found`，可忽略。

Node + Python 最小驱动框架：

```python
import subprocess, json, os
proc = subprocess.Popen(
    ["node", "_build/js/debug/build/cmd/cli/cli.js"],
    cwd=".",
    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    text=True, encoding="utf-8", errors="replace", bufsize=1,
)
META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientCapabilities": {},
    "io.modelcontextprotocol/clientInfo": {"name": "my-client", "version": "0.1.0"},
}
def rpc(method, **payload):
    params = {"_meta": META}
    params.update(payload)
    req = {"jsonrpc":"2.0","id":"1","method":method,"params":params}
    proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())
```

---

## 5. 最小调用示例

发布一个根任务（仅限人类指挥官）：

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{
  "name":"publish",
  "arguments":{
    "project_dir":"/proj/demo",
    "description":"示例根任务",
    "created_by":"human_steward"
  },
  "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}
}}
```

真实响应：

```json
{"task_id":"T0","message":"已发布根任务"}
```

### 最小端到端三步（评审 1 分钟内可复现）

任意 MCP 客户端以 STDIO 拉起 `moon run cmd/cli`，依次发三个请求即可验证 server 可用：

**Step 1 · 列出工具**
```json
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}
```
→ 返回 `{"tools":[{"name":"publish",...}, ...]}`（当前注册表实测：**206 个工具**；
   这个数**不写死在文档里当契约** —— 唯一真源是 server 注册表，`scripts/mcp_smoke.py` 逐次与之对表，
   本手册内一切计数自述由 `scripts/check_usage_tool_count.py` 同步对表（BUG-525 守卫面））

**Step 2 · 发布一个根任务**
```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"publish","arguments":{
  "project_dir":"/proj/demo","description":"示例根任务","created_by":"human_steward"},
  "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}
```
→ `{"task_id":"T0","message":"已发布根任务"}`

**Step 3 · 查询该任务**
```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get","arguments":{"task_id":"T0"},
  "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}
```
→ 返回该任务详情（状态：待领取）

三步跑通即 MCP server 端到端可用、环境就绪。

> 成功输出示例（rc=0；任务 id 与扫描数随运行变化，当前工具计数由守卫对表）：`python scripts/mcp_smoke.py` 输出**四行 `PASS` + 末行 `MCP-SMOKE PASS`** ——
> `PASS tools/list → 206 个工具（含 publish/selfdrive_publish_next 等）` /
> `PASS issue_scan → 扫描 1 文件，命中 2 条` / `PASS publish → T0r16` / `PASS get → T0r16 [待领取]`。
> ⚠️ 本节标题曾写「三步 = 该脚本的内部逻辑，二者完全一致」——**不成立**：脚本在 `tools/list` 与 `publish`
> 之间还有一步 `issue_scan`（源码 Step 1b），所以是四行不是三行。文档给的三步是**评委手工复现的最小面**，
> 不是脚本的逐步镜像；「两者完全一致」那句是旧口径，已删。
> 写入面：该自检默认改道到 `temp/` 沙箱库（BUG-122），**不动根台账** —— 2026-10-31 跑完后
> `find . -maxdepth 3 -name '*.db' -mmin -12` 只命中 `./temp/mcp_smoke.db`，根 `fist-mbt.db` 不在结果里。

---

## 6. MCP 工具手册（**手册，不是清单**）

> 本节按组给「怎么调 + 踩坑点」，**不承诺覆盖全量工具**；逐项权威表在
> [`docs/AGENTS-mcp-inventory.md`](docs/AGENTS-mcp-inventory.md)（与 README「功能全景」的分组同源，
> 真源是 server 注册表本身；`scripts/mcp_smoke.py` 只对「运行态 `tools/list` ↔ 源码真源」，
> 本手册的计数与 §6 参数列对表归 `scripts/check_usage_tool_count.py`）。
> 标题里原来那个「140+ 个」既不是实测数也不是上限，已去掉 —— 写一个含糊的数，等于给下一次漂移留位置。

> 参数表取自本机 `tools/list` 返回的真实 Schema。

### 6.1 生命周期（对应九态状态机）

| 工具 | 说明 | 参数 |
|---|---|---|
| `publish` | 发布根任务（仅 human_steward/human） | project_dir(必) description(必) created_by(选,默认human_steward) namespace(选,默认default) level(选,默认6) |
| `claim` | 认领任务（待领取→已领取） | task_id(必) assignee(必) agent(选) namespace(选) inject(选) challenge(选) challenge_sig(选) |
| `plan` | 对已认领任务拆出一层子任务 | task_id(必) split_n(选,默认3) by(选) namespace(选) inject(选) |
| `execute` | 记录执行交付物（→执行中），向后兼容旧接口，支持 executor/model/tokens/cost 元数据 | task_id(必) deliverable(必) agent(选) namespace(选) executor(选) model(选) tokens_in(选) tokens_out(选) cost(选) duration_ms(选) rate_limited(选) failure_reason(选) |
| `submit` | 提交验收（→待验收） | task_id(必) agent(选) namespace(选) |
| `verify` | 验收通过（→已完成，父任务自动上卷） | task_id(必) verifier(必) namespace(选) docs_check(选) |
| `reject` | 验收拒绝（→已打回） | task_id(必) reason(选) by(选,默认human_steward) namespace(选) |
| `retry` | 打回后重试（→执行中） | task_id(必) agent(选) namespace(选) |
| `pause` | 暂停任务（任意活跃→已暂停） | task_id(必) agent(选) namespace(选) |
| `resume` | 恢复任务（已暂停→已领取） | task_id(必) agent(选) namespace(选) |
| `archive` | 归档（仅人类指挥官） | task_id(必) by(选) namespace(选) force(选) |
| `delete` | 删除已归档任务 | task_id(必) agent(选) namespace(选) |

### 6.2 查询

| 工具 | 说明 | 参数 |
|---|---|---|
| `list` | 列出全部任务，可按状态过滤 | status(选,中文状态名) namespace(选) resolve_from_main(选,默认false) |
| `get` | 查询单个任务详情 | task_id(必) namespace(选) resolve_from_main(选,默认false) |

### 6.3 深拆与运维

| 工具 | 说明 | 参数 |
|---|---|---|
| `task_plan_deep` | AO 式递归拆解，拆出整棵多层子任务树并写库 | task_id(必) split_n(选,默认3) by(选) spec(选) namespace(选) omega_strong_verify(选) gradient(选) gradient_dag(选) boundary_probe(选) calibrate(选) laya_auto(选) decide_by(选) decide_difficulty(选) decide_reason(选) decide_split_n(选) reinject_context(选) |
| `conflicts_check` | claim 冲突检测（认领前检查是否已被他人/本人持有） | task_id(必) assignee(必) namespace(选) |
| `heartbeat` | 活动信号上报（超时静默将触发 heal 回滚） | task_id(必) signal(选) namespace(选) |
| `heal` | no_signal 看护：心跳超时静默的任务回滚为已领取待重派 | timeout_sec(选) namespace(选) |
| `task_cleanup` | 归档清理：删除超保留期的已归档任务 | retention_days(选,默认30) namespace(选) |
| `phi_accrual` | Phi Accrual 概率式故障检测（R89，Hayashibara 2004）：按心跳间隔历史分布算怀疑度 φ，替代固定 timeout——φ≥threshold(默认8) 判 suspect 否则 healthy | intervals(必,秒数组) elapsed(必,秒) threshold(选,默认8) |
| `tx_contract` | 迁移契约检查（R109，Design by Contract 蒸馏）：对 (task, action) 只读预检 precondition/invariant/postcondition 三件套，任一失败 verdict=rejected 整笔拒绝、状态 A 回稳（不落库）；全通过 allowed（建议仍走正式生命周期工具执行） | task_id(必) action(必,claim/split/execute/submit/reject/retry/pause/resume/reopen/complete/archive/mark_decomposing) assignee(选,默认agent) completed_by(选,默认human_steward) namespace(选) force(选) |
| `eval_feedback` | 反馈收敛（R111，Evaluator-Optimizer schema 蒸馏）：把自由文本反馈归一为 Defects/Evidence/Fix/Acceptance 四段式契约 + 确定性 verdict——无缺陷且 acceptance 非空 → pass 可收敛；否则 fail + flags（缺证据/缺修复/缺段）；与 plan_revise 反馈修订互补 | feedback(必,含 ## Defects/Evidence/Fix/Acceptance 段，各段 - 列表项) task_id(选) |

**task_plan_deep 语义化深拆**：`spec` 传 JSON 字符串
（`{"laws":[...],"fingerprint":"..."}`，用 `json.dumps(ensure_ascii=False)` 生成），
子任务会按 `laws` 数组语义化拆分（如「通读文档/调研/搭骨架/实现/写文档」）；
不带 `spec` 时退化为机械的「子任务单元 N」默认切片。

**运维纪律（AO 看护）**：执行前/执行中周期性 `heartbeat` 上报；静默超时由 `heal` 回滚；
已归档任务超保留期由 `task_cleanup` 清理。

### 6.4 DAG 依赖图

| 工具 | 说明 | 参数 |
|---|---|---|
| `dag_critical_path` | 返回当前最长依赖链（关键路径） | namespace(选) |
| `dag_parallelism` | 返回当前可并行执行的任务数（待领取且依赖已满足） | namespace(选) |
| `dag_ascii` | 返回当前命名空间任务的 ASCII 依赖结构图 | namespace(可选，默认default) |
| `dag_check` | 检查某任务的依赖是否全部完成 | task_id(必) namespace(选) |
| `dag_ready` | 列出所有依赖满足、可领取的任务 | namespace(可选) |
| `dag_sort` | 对任务列表按依赖深度拓扑排序 | task_ids(JSON 数组，必填) namespace(选) |
| `board_ascii` | 实时任务看板：按状态分组 + 深度缩进渲染，一眼看项目全貌 | namespace(可选，空=全部), group_by(可选 status\|butler) |
| `status_summary` | 项目脉冲：{version,total_tasks,by_status,active_namespaces}，一次调用读项目健康 | namespace(可选，只统计该 ns) |
| `tool_search` | 工具搜索：按关键词检索全部已注册 MCP 工具 + CLI 子命令（多关键词 AND、大小写不敏感，命中名优先排序；空 keyword=浏览全部） | keyword(必) limit(选,默认20) |
| `reserve_scope` | 预订工作作用域防并发编辑冲突（空/超时/同 agent 可占；他人占用返回持有者） | scope(必) agent(必) ttl_until(必) challenge(选) challenge_sig(选) namespace(选) |
| `reserve_check` | 查询作用域是否可编辑（空闲可用） | scope(必) namespace(选) |
| `reserve_release` | 释放自己的作用域（仅持有者有效） | scope(必) agent(必) namespace(选) |

> **使用建议**：在 `claim` 前先调 `dag_ready` 查看可领取任务，或 `dag_check` 验证依赖是否满足，
> 避免死锁。`dag_ascii` 可快速可视化当前任务依赖关系；`board_ascii` 纵览整个项目"哪些任务、什么状态、在树哪层"。

### 6.5 审计与权限

| 工具 | 说明 | 参数 |
|---|---|---|
| `audit_permission` | 查询某角色是否可执行指定操作 | role(必) action(必) |
| `audit_log` | 查看追加式审计日志 | filter_actor(选) filter_task_id(选) |

**Role 枚举**：`human_steward`（人类指挥官）、`leader`（AI 指挥官）、`agent`（执行者）

**Action 枚举**：`publish`、`archive`、`delete`、`claim`

**权限矩阵**：

| 角色 \ 操作 | publish | archive | delete | claim |
|---|---|---|---|---|
| human_steward | ✅ | ✅ | ✅ | ✅ |
| leader | ❌ | ❌ | ❌ | ✅ |
| agent | ❌ | ❌ | ❌ | ✅ |

### 6.6 多租户命名空间

| 工具 | 说明 | 参数 |
|---|---|---|
| `store_open` | 打开（或复用）命名空间。非 default ns 的 data_dir 默认 `.fist-mbt/data`；default/空 ns 始终是主库（`FIST_DB_PATH` 或默认主库路径），不是该目录下的命名空间库 | namespace(必) data_dir(选,非default库根目录,默认.fist-mbt/data) scratch(选) migrate(选) |
| `store_list` | 列出当前已打开的命名空间及任务数 | 无 |
| `store_close` | 关闭指定命名空间（不删除物理库文件） | namespace(必) |

### 6.7 Omega 验证闭环（M6 金条八）

| 工具 | 说明 | 参数 |
|---|---|---|
| `omega_verify` | 批量验证 spec JSON：schema + fingerprint 校验，accuracy < 100% 一票否决 | specs(JSON 数组) |
| `omega_verify_fix` | 失败 spec 根因分类 → 定向修复 → 回归验证（3 轮循环） | specs(JSON 数组) max_rounds(选) |

**Omega 验证示例**：

```json
{"jsonrpc":"2.0","id":10,"method":"tools/call","params":{
  "name":"omega_verify",
  "arguments":{
    "specs": [
      {"name":"规范A","laws":["规则1","规则2"],"fingerprint":"abc123"},
      {"name":"规范B","laws":[],"fingerprint":""}
    ]
  },
  "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}
}}
```

真实响应（第二个 spec 因为 laws 为空 + fingerprint 为空而 accuracy=0%，一票否决）：

```json
{
  "results": [
    {"name":"规范A","accuracy":1.0,"errors":[]},
    {"name":"规范B","accuracy":0.0,"errors":["laws 不能为空","fingerprint 不能为空"]}
  ],
  "pass_count": 1,
  "fail_count": 1,
  "verdict": "FAIL",
  "failed_names": ["规范B"]
}
```

```json
{"jsonrpc":"2.0","id":11,"method":"tools/call","params":{
  "name":"omega_verify_fix",
  "arguments":{
    "specs": [
      {"name":"规范B","laws":[],"fingerprint":""}
    ]
  },
  "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}
}}
```

真实响应（自动补全 laws 模板 + 生成 fingerprint，3 轮内收敛到 accuracy=1.0）：

```json{
  "rounds": 2,
  "final_results": [
    {"name":"规范B","accuracy":1.0,"errors":[]}
  ],
  "verdict": "PASS"
}
```

### 6.8 智能调度与成本（M6 增强）

| 工具 | 说明 | 参数 |
|---|---|---|
| `schedule` | 调度预览：根据任务描述自适应计算分级/拆分/成本档/执行器（不落库） | description(必) n_files(选) |
| `cost_stats` | 执行成本聚合统计（total_records/total_cost/total_tokens/by_executor） | 无 |
| `cost_budget_check` | 预算超限告警（exceeded/remaining/action） | limit(必) current(必) |
| `progress_gate` | 进度预算门控（R88，PROGROUTER 蒸馏）：预算×进度双路径预测 + 元门控 OK/CAUTION/ESCALATE 决策（先预警后决策） | task_id(必) budget(必) spent(选) |

**调度预览示例**：

```json
{"jsonrpc":"2.0","id":20,"method":"tools/call","params":{
  "name":"schedule",
  "arguments":{
    "description":"重构用户认证模块，涉及 login/logout/oauth 三个子模块",
    "n_files": 12
  },
  "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}
}}
```

真实响应（根据描述长度 + 文件数自动判定为 L3 中等任务）：

```json
{
  "level": "L3",
  "description": "...",
  "split_n": 5,
  "cost_tier": "medium",
  "executor": "mcp_delegate",
  "reason": "描述长度 42 字符 + 12 文件 → 中等复杂度，建议拆 5 个子任务"
}
```

**成本统计示例**：

```json
{"jsonrpc":"2.0","id":21,"method":"tools/call","params":{
  "name":"cost_stats",
  "arguments":{},
  "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}
}}
```

真实响应：

```json
{
  "total_records": 42,
  "total_cost": 1.234,
  "total_tokens": 56780,
  "by_executor": {
    "AI_Marvis": {"records": 30, "cost": 0.89, "tokens": 42000},
    "AI_CodeX": {"records": 12, "cost": 0.344, "tokens": 14780}
  }
}
```

### 6.9 并行发布 / 重派 / 判据检查

| 工具 | 说明 | 参数 |
|---|---|---|
| `publish_parallel` | 在已有任务命名空间并行追加独立根任务（不要求 ns 为空、不续轮不归档） | project_dir(必) description(必) namespace(必,非default) created_by(选,默认selfdrive) |
| `reopen_task` | 重开/重派任务：任意非归档任务回滚为已领取（M4 heal/运维重派用） | task_id(必) agent(选) namespace(选) |
| `run_check` | 外部判据检查：服务端真实执行命令（防自写自测恒绿），结果落 specs 表；[gate:required] 任务的 verify 依赖其记录 | task_id(必) cmd(必) args(选) workdir(选) timeout_ms(选,默认120000) namespace(选) |
| `dag_publish` | 发布带 `depends_on` 依赖关系的根任务 | project_dir(必) description(必) depends_on(必,JSON数组) namespace(选) created_by(选) level(选,默认6) |

### 6.10 无人值守编排（watchdog / pipeline）

| 工具 | 说明 | 参数 |
|---|---|---|
| `watchdog_tick` | 看门狗编排单一入口（推荐仅用于定时任务）：扫描活跃任务，心跳超时回滚重派；上一轮根任务完成且给 next_description/meta_prompt_path 时自动续下一轮；可选 `phi_gate=true` 用 Phi Accrual 概率式判活（φ≥phi_threshold 才回滚，默认关闭零回归） | timeout_sec(选,默认600) namespace(选) next_description(选) next_created_by(选,默认watchdog) meta_prompt_path(选) cold_start(选,默认false) project_dir(选) omega_strong_verify(选) omega_split_n(选) omega_spec(选) autodispatch(选,默认false) autodispatch_want(选) phi_gate(选,默认false) phi_threshold(选,默认8) mode(选) selfdrive_project_dir(选) selfdrive_review_every(选) flush_bug_queue(选) |
| `pipeline_tick` | 提示词流水线状态机单入口（仅定时任务 ns）：以 currentState.txt 为状态源四分支推进（空闲生成提示词/提示词落盘发根/执行中缺报告则催报告/报告落盘验收收口），报告先行 | project_dir(必) namespace(选,默认cron-auto) phase(选,默认auto) prompt_name(选) timeout_sec(选,默认2400) mode(选) |

### 6.11 自驱式编程（selfdrive）

| 工具 | 说明 | 参数 |
|---|---|---|
| `selfdrive_init` | 初始化 memory 四件套（product/target/task/thinking + reviews 目录），幂等不覆盖 | project_dir(必) namespace(选,默认default) |
| `selfdrive_append` | 追加/更新 memory 条目（thinking 为 append-only 流水，其余覆盖写） | project_dir(必) kind(必,thinking/product/target/task) content(必) namespace(选) |
| `selfdrive_get` | 读取指定 memory 文件，返回 {exists, content} | project_dir(必) kind(必) namespace(选) |
| `selfdrive_export_tasks` | 从任务库导出任务清单到 task.md（视图覆盖写） | project_dir(必) namespace(选) |
| `selfdrive_review_tick` | 审视轮判定：报告数−已审视轮次≥review_every 触发 action=review（附最近报告+memory 摘要），否则 idle/no_memory/safe_exit | project_dir(必) review_every(选,默认3) namespace(选) |
| `selfdrive_review_ready` | 审视收口：确认 memory/reviews/ 最新审视报告已落盘并推进已审视轮次（报告先行，无报告拒绝推进） | project_dir(必) namespace(选) |
| `selfdrive_publish_next` | 解析审视报告 `## Next Tasks` 段并将待办并行发布为独立根任务（幂等，description 内嵌 [review:file:idx] 防重） | project_dir(必) namespace(选,默认default) max_tasks(选,默认10) mode(选) |
| `selfdrive_parse_next_tasks` | 纯解析审视报告文本中 `## Next Tasks` 段（调试/校验用） | content(必) max_tasks(选,默认10) |
| `memory_consolidate` | 自我记忆·收敛写回：verify 通过后把交付物/结论收敛写回 memory/{kind}.md（kind 缺省 target；thinking 为 append-only 带时间戳，其余覆盖写；checkpoint 写时刻） | project_dir(必) task_id(必) kind(选,默认target) content(必) |
| `memory_gc` | 自我记忆·上限+软降权归档（不硬删）：超 max_chars 时把 memory/{kind}.md 末尾（老人）条目移入 memory/archive/ 归档，正文只保留最新 max_chars；kind 缺省对四件套全部处理 | project_dir(必) kind(选) max_chars(选,默认2000) |
| `memory_link` | 自我记忆·A-Mem 式关联：在 memory/links.md 追加 `from -> to  note` 关联记录（不存在则创建），供 plan/claim 前检索注入 | project_dir(必) from(必) to(必) note(选) |

### 6.12 DGM 演化（evolve）+ Laya 决策

| 工具 | 说明 | 参数 |
|---|---|---|
| `evolve_submit` | 归档一个产物：本轮设计/代码/目标入档案库，自动递增父代子代数；与档案高度相似则查重丢弃 | id(必) goal(必) note(必) code(必) score(选) parent_id(选) parts(选) |
| `evolve_distill` | 自进化蒸馏（EvolveR 最小级）：把 verify 通过的任务交付物蒸馏成 principle 写入 DGM（goal 加 [principle] 前缀，code 写蒸馏内容，复用 evolve_upsert 落库 + Archive 查重语义） | task_id(必) goal(必) note(必) score(选,默认1.0) |
| `evolve_snapshot` | 查看档案库快照（count/best/summaries/dead_ends/lineage_of_best） | 无 |
| `evolve_sample` | 按 p∝s·h 多样性加权采样父代产物（子代越少/性能越高越可能被选） | rand(选,伪随机种子) |
| `laya_decide` | Laya 决策（冷启动选档/功能路由）；Laya 可选决策工具（自动探测）：对任务/文本快速分类，命中返回结构化 answers；机器无 laya 返回 available:false 降级，不影响现网 | context(必) questions(选,JSON) model(选,默认english) no_sidecar(选) split_n_hint(选) |
| `loop_create` | 创建组合环（Phase 6）：preset 或自定义 steps | name(必) preset(选) steps(选) max_rounds(选) stop_on_goal(选) stop_on_exceeded(选) baseline_test_count(选) baseline_open_bug_count(选) |
| `loop_tick` | 推进一环（Phase 6）：返回 next_mode / should_stop | name(必) current_test_count(选) current_open_bug_count(选) blocked_tasks(选) project_health_grade(选) |
| `loop_status` | 查询组合环状态 | name(选) |

### 6.13 Omega 强验证（语料驱动，task_plan_deep 传 omega_strong_verify=true 开启）

| 工具 | 说明 | 参数 |
|---|---|---|
| `omega_spec_create` | 语料创建者为任务创建本轮语料并持久化到 specs 表 | task_id(必) content(必) author(选,默认spec_author) max_rounds(选,默认3) namespace(选) |
| `omega_spec_review` | 验证者审核语料：`approve` 放行，其它值打回 | task_id(必) verdict(必) reviewer(选,默认verifier) reason(选) max_rounds(选) namespace(选) |
| `omega_result_verify` | 验证者复验执行成果与语料：pass 达标可提交验收，其它值打回重做 | task_id(必) verdict(必) reviewer(选,默认verifier) reason(选) max_rounds(选) namespace(选) |
| `omega_status` | 查询强验证进度：开关/语料与复验轮次/打回数/升级标志 | task_id(必) namespace(选) |

### 6.14 Marketplace·执行者能力路由（Dynamic 范式）

| 工具 | 说明 | 参数 |
|---|---|---|
| `executor_register` | 为执行者登记能力标签集合（如 [编排,json]）并持久化到 store（跨进程可复现）；machine_id 非空时追加 `machine_id:<id>` 标签 | name(必) abilities(选) machine_id(选) |
| `executor_route` | 能力路由推荐：按 { 能力覆盖 desc → 历史信任(验收通过率,无历史 0.5 中性) desc → 负载 asc } 排序，返回候选 + 最佳执行者 + basis | need(必) |
| `executor_auction` | 置信度校准拍卖（Agora 蒸馏）：按出价竞拍，校准系数 1-\|出价-验收通过率\| 防胜者诅咒，乘负载折扣得拍卖分；能力覆盖>0 方可竞拍，返回 bids + winner | need(必) bid(选,{执行者:0..1}) |
| `executor_clear` | 清空全部执行者能力注册（重置/整洁） | 无 |
| `selfdrive_dispatch` | 能力路由自动派单：triage 取顶部 → 确定所需能力（显式 want 或从描述自动抽取）→ 按能力路由认领给最佳执行者（无匹配回退 agent） | namespace(选) agent(选) want(选) |

### 6.15 模型路由 · OFM 外部服务接线（配置与环境变量）

模型路由工具（`model_route` / `model_auth_status` / `model_router_status` / `model_router_reset`
/ `executor_run`）支持把部分 lane 的请求转发到**外部 OFM 服务**（OpenAI 兼容端点）。本小节讲
**接线配置**——它属于「配置即文档」的可复现面；工具参数表如下，调用面另见 `AGENTS.md` 的工具表。

| 工具 | 说明 | 参数 |
|---|---|---|
| `model_route` | 模型路由决策（免费优先 + 达阈值切付费 + 每模型 5h 滚动窗口）；只问不消耗（不给 record_model）＝零副作用，两池皆耗尽显式 ok=false | project_dir(必) record_model(选) config_json(选) soldier(选) pool_label(选) dry_run(选,默认false) context(选) namespace(选,默认default) |
| `model_router_status` | 查当前模型路由状态（每模型 used/limit/占比/档位/切换次数/状态文件路径），只读不落盘 | project_dir(必) namespace(选,默认default) |
| `model_auth_status` | 查模型路由认证/Star 门状态（gate 三态 + pools），只读零副作用 | project_dir(必) namespace(选,默认default) |
| `model_router_reset` | 清模型路由窗口（used 与 window_start 归零）；hard=true 连档位/轮询游标/切换计数一起复位 | project_dir(必) namespace(选,默认default) hard(选,默认false) |
| `executor_run` | 把任务交给外部执行器真跑（aider/atomcode 走本地 CLI spawn，ofm 走并存 HTTP 通道；model 留空时先经 model_route 记账） | project_dir(必) executor(必) prompt(必) model(选) config_json(选) namespace(选,默认default) timeout_ms(选,默认180000) dry_run(选,默认false) |

#### 接线点在哪（`src/router/router_config.mbt` 真源）

| 配置字段 | 语义 | 取值纪律 |
|---|---|---|
| `RouterConfig.ofm_endpoint` | OFM 服务 base URL | 默认空串 = **未配置**（不硬编码端点）；env `FIST_OFM_ENDPOINT` 优先于 config 值 |
| `ModelQuota.lane` | 模型渠道元数据（如 zen / kilo / eac） | 空 = **未知**，绝不默认路由到某一渠道；lane 由配置显式声明 |
| `free_pool` 每模型 `provider/lane` | 标记模型归属与渠道 | 与上面同一纪律 |

#### 环境变量（**只走 env，绝不进配置**）

| 变量名 | 用途 |
|---|---|
| `FIST_OFM_ENDPOINT` | 覆盖 config 里的 OFM 端点 |
| `FIST_OFM_KEY` | OFM Bearer 密钥 |

密钥纪律（`mcp_env_whitelist` 凭据硬门 + 投影面无密钥形状）：

- `FIST_OFM_ENDPOINT` / `FIST_OFM_KEY` **只作为环境变量名**进白名单；值永远从进程环境读。
- `RouterConfig` **刻意无密钥字段** ⇒ 配置投影进 skill/插件目录**不可能**带出密钥。
- `default-fist.mcp.json` 的 env 模板只放**空值占位**（如 `"FIST_OFM_ENDPOINT": ""`），由用户填。

#### 3 分钟接线 bootstrap

```pwsh
# 1) 设端点与密钥（env-only）
$env:FIST_OFM_ENDPOINT = "http://127.0.0.1:18326/v1"
$env:FIST_OFM_KEY = "<你的 OFM key>"

# 2) 拉可用模型清单（服务在线时；未鉴权会回 401）
Invoke-RestMethod -Uri "http://127.0.0.1:18326/v1/models" -Headers @{ Authorization = "Bearer $env:FIST_OFM_KEY" }
```

拿到清单后，把选定的模型 ID 写进 `free_pool` 并给每条 `lane` 一个显式值；空 `lane` 保持未标注，
不要从 id 猜。

> **探活 rc=1 不是代码缺陷（2026-11-02 澄清）**：探活判据 `scripts/check_ofm_endpoint.py`
> 返回 rc=1（`WinError 10061` 连接被拒）= relay 服务**没起**的部署状态，非代码缺陷；
> OFM relay 由 DSH 插件面板 / 用户侧启动，server 不代拉（见
> `reports/2026-10-31-ofm-relay-fullchain-report.md`）。先起 relay，再重试探活。

> **联调状态（诚实标注）**：配置与 env 接线层 + **`executor_run` 的 OFM HTTP 通道**均已实现
> 并被白盒锁钉住（`src/router/router_config_wbtest.mbt` 的 `cfg_ofm_1..5`、`ofm_models_wbtest.mbt`
> 的 `ofm_m_1..5`、`ofm_chat_wbtest.mbt` 的 `ofm_c_1..6`、`ofm_failure_wbtest.mbt` 的
> `ofm_f_1..6`、`ofm_response_wbtest.mbt` 的 `ofm_r_1..7`）。**请求链路已可用并经端到端实测**
> （2026-10-12：`executor_run(executor="ofm", dry_run=true)` 只回显 URL+请求体不发网络请求；
> 真跑时路由记账 + 失败按 `classify_ofm_failure` 归因）。**已知遗留**：OFM 上游
> `/v1/chat/completions` 对全部 8 个模型返回的 HTTP 500 `atomcode is not defined` **已定位并修复**：
> 根因是 DSH 的 `dsh-our-free-model` 插件 `src/adapter.js` **漏声明 `const atomcode =
> isAtomcodeEntry(entry)`**（lane 分派处用了裸 `atomcode`），已在该文件补上并让 `wire` 判定含
> `atomcode`（原文件备份 `adapter.js.bak-20261012-atomcode`，`node --check` 通过）。**修复需重启 DSH
> 才生效**（宿主进程缓存了旧模块）；重启后 `/chat/completions` 应回真 200。故目前**仍未拿到真实 200
> 成功正文**——上面第 2 步此时用于**枚举模型**，成功路径解析器为防御性编码、未对真实 200 验证
> （待 DSH 重启后复验）。

### 6.16 长程接力与项目规范

| 工具 | 说明 | 参数 |
|---|---|---|
| `fist_longrun_checkpoint` | 写任务整包快照，并记录 checkpoint_path、last_baton 与预算增量 | task_id(必) namespace(选) agent(选) baton(选) budget_delta(选) |
| `fist_longrun_baton` | 只写入完整 fist-longrun-baton-v1 交接包并登记幂等键；不写 checkpoint、不改预算或任务状态。同 idempotency_key 重放不覆盖新内容，duplicate 与 idempotent_replay 均为 true | task_id(必) baton_json(必) namespace(选) agent(选) |
| `fist_longrun_resume` | 校验状态与快照后恢复执行上下文，合法前置态为已暂停、执行中或已领取 | task_id(必) namespace(选) agent(选) |
| `fist_longrun_guard` | 预算与失败比例双阈值裁决；只判定，不迁移任务状态 | task_id(必) namespace(选) agent(选) budget_limit(选) ratio_pct(选) min_samples(选) idempotency_key(选) register(选) |
| `project_standards` | 返回内置通用与 FIST 规范、可选 checklist；extra_rules 只追加调用方项目规则投影，不自动执行，也不修改规范正文真源 | project_type(选) include_checklist(选) extra_rules(选) |

`extra_rules` 可传字符串数组，或对象数组；对象的 `body` 必填且非空，`id` / `title` / `severity` / `how_to_check` 可选。省略、`null` 或 `[]` 时返回保持旧形状；非空时追加 `project_specific_rules`、`count_custom`、`custom_rules_note`，且 `count_total=10+N`。

### 6.17 `scripts/fist.py` 参数转换与 `--raw`

`call` 出网前先读取 `tools/list` 的 inputSchema 并保型转换：`string` 原样保留，`integer` / `number` / `boolean` / `array` / `object` 转成对应 JSON 类型；拿不到 schema 的参数沿用旧启发式转换。默认还会按参数类型展开 `@file`。

`--raw` **只跳过启发式转换与 string 参数的 `@file` 文本展开**。schema 已明确为数字、布尔、数组或对象的参数仍按声明类型转换，因此 `--split_n 3`、`--reinject_context true` 不会再以字符串出网。string 型 JSON 文本即使以 `{` 开头也保持字符串，不会被提前转成对象。

```bash
python scripts/fist.py call project_standards --include-checklist true \
  --extra-rules '["项目特定规则：交付前运行本模块契约测试"]'
python scripts/fist.py call task_plan_deep --task-id T0 --split_n 3 --gradient true --raw
```

---

## 7. 端到端真实闭环（本机实录）

干净目录下启动 server（新库），完整跑一遍「发布→认领→拆分→3 子任务闭环→父验收→归档→查询」：

| 步骤 | 调用 | 真实结果 |
|---|---|---|
| 1 | `publish(project_dir="./demo-project", description="FIST-Mbt USAGE 文档实机演示任务", created_by="human_steward")` | `{"task_id":"T0","message":"已发布根任务"}` |
| 2 | `claim(task_id="T0", assignee="AI_Marvis")` | 返回任务对象，`status="已领取"`, `assignee="AI_Marvis"` |
| 3 | `plan(task_id="T0", split_n=3, by="AI_Marvis")` | `["T0.1","T0.2","T0.3"]`（子任务 depth=2） |
| 4 | 对 `T0.1` / `T0.2` / `T0.3` 逐个 `claim → execute → submit → verify` | 逐个返回任务对象，`status="已完成"`，`completed_by="human_steward"` |
| 5 | `verify(task_id="T0", verifier="human_steward")` | 父任务：`status="已完成"`（子任务全绿后父自动上卷） |
| 6 | `archive(task_id="T0", by="human_steward")` | 父任务：`status="已归档"`，`cleanup_mode="deferred"` |
| 7 | `list` | 返回全部 4 个任务：T0 已归档、T0.1/T0.2/T0.3 已完成 |

**验证结论**：publish → plan → claim/execute/submit/verify（叶子）+ verify（父自动上卷）→ archive 全链真实跑通，
任务自动持久化到 `fist-mbt.db`。

> 补充实测：`tools/list` 当时返回的工具数是**那次实跑的截面**，本手册不当契约抄死（抄死一个数就是第二份实现，BUG-525 两次复发）；
> 当前总数以 server 注册表为唯一真源，出现的计数自述由 `scripts/check_usage_tool_count.py` 对表兜住 ——
> 该守卫由仓内电池 `scripts/run_guards.py` 收录（`case()` 一格）；CI 面现读**未直接接线**
> （`ci.yml` 只跑该电池的 `--selftest` / `--list` 普查，不跑这把尺的正文）；
> `resources/read(fist://principles)` 返回七条金条 JSON；
> `prompts/get(fist:check_in)` 返回 1 条 role=user 的打卡自查模板消息。

---

## 8. Resources 与 Prompts

| 类型 | 名称 | 内容 |
|---|---|---|
| Resource | `fist://principles` | 七条金条原则（JSON，含「一切行动听指挥」「指挥官是一切最终责任人」等） |
| Resource | `fist://overview` | 任务体系概览 |
| Prompt | `fist:check_in` | 执行者开工打卡自查模板（role=user） |
| Prompt | `fist:verify` | 验收人验收要点模板 |

---

## 9. 状态机（九态）与迁移规则

```
                    ┌─ pause ──┐
                    ▼          │
待领取 ──claim──► 已领取 ──plan──► 拆分中 ──execute──► 执行中
   │                │                                       │
   │                └──────execute───────────────────────────┘
   │                                                        ▼
   │               待验收 ◄── submit ─── 执行中
   │                │    │
   │           verify    reject
   │                │    │
   │                ▼    ▼
   │           已完成   已打回 ──retry──► 执行中
   │                │
   │           archive
   │                │
   │                ▼
   │           已归档 ──delete──► 移除
   │
   └── resume ◄── 已暂停
```

- **父任务自动上卷**：当父任务所有叶子子任务全部 `verify` 通过，父任务自动聚入「待验收」，直接 `verify → archive`；
  此时对父任务 `claim` 会报「非法迁移: 当前是[待验收]」。
- **K 值递归衰减**：根任务 `depth=3`，每拆一层减 1，`depth≤1` 为原子任务不再拆分。
- 非法迁移（未认领直接 plan/execute、未归档直接 delete、非人类指挥 publish/archive）由状态机拒绝并返回错误。

---

## 10. 发布到 mooncakes（真实流程）

```bash
# 0) 确认 moon.mod：name/version/repository/description/keywords 非空，preferred_target 与目标后端一致
# 0.5) 确认这个版本号**从没发过**：moon view vicTop-cw/fist-mbt --versions
#      注册表的版本不可撤销、不可覆盖；同号重发会被拒（0.2.x 那轮就吃过 409），
#      而"git tag 与注册表同号不同码"是另一类事故（形状见 `memory/bugs.md` 的 BUG-128：本地 `v<同版本号>` 标签比注册表载荷旧一截）
# 1) 先 dry-run 验证元数据与打包（native 全量 check >150s，等待后再读日志尾部）
moon publish --dry-run
#    看到 "Check passed" 与 "Server status: 202 Accepted / Dry run completed successfully" 即通过
# 2) 正式发布
moon publish
#    看到 "Server status: 200 OK" 且退出码 0 即成功
#    若这发抛**传输层**错（实测形状：`request or response body error … send failed because receiver is gone`，
#    而它前面的 "Check passed" 与 zip 校验都已通过）⇒ 与安装器取数同一类（BUG-116/125），重试即可；
#    但重试前**必须先 `moon view … --versions` 读回注册表**确认这一版没登记上——版本号不可覆盖不可撤销，
#    已经收下的再重发只会吃 409，而"以为没发出去"的错判会让你以为旧载荷还是新的
# 3) 发完必须**解包对表**（BUG-127 的教训：打包面 = 工作树 − .gitignore，不是 git 跟踪面）：
#      moon add vicTop-cw/fist-mbt@<新版本>    # 在空壳工程里，从注册表真取一份
#      find .mooncakes/vicTop-cw/fist-mbt -type f | sort > /tmp/payload.txt
#      git ls-files | sort > /tmp/tracked.txt
#      comm -23 /tmp/payload.txt /tmp/tracked.txt   # 载荷里多出来的 = 跟着公开了的本地残留（应为空）
#      comm -13 /tmp/payload.txt /tmp/tracked.txt   # 被 moon 丢掉的（点号文件/目录一律不进包）
#    再对载荷内容扫一遍凭据形状与本机绝对路径——扫 git 面不等于扫公开面。
#    还要与**要打 tag 的那一棵树**逐件比对（`git ls-tree -r <sha>` 取非点号跟踪面 + `git cat-file blob` 比字节，
#    Windows 下只归一 CRLF）：「载荷 ⊆ git 跟踪面」不等于「载荷 == 被 tag 的树」，
#    BUG-128 的根因正是这两件事被当成一件（tag 比载荷旧 11 个提交，而 `fist version` 只回版本号、分不出来）。
#    另配一发消费侧实证：空壳工程 `moon add vicTop-cw/fist-mbt@<新版本>` 后 `moon check --target js` 要 rc=0，
#    这才叫"别人拉这一版编得动"，注册表列出版本号本身证不了这一点。
# 4) 想让旧号在市场上"消音"？`moon deprecate` 做不到这个粒度——它的作用域是**整模块的所有现有版本**
#    （help 原文：Specify the full module name without a version selector），`--undo` 也只能整模块一起清。
#    实测形状：`moon deprecate <模块> --dry-run --reason ...` 会对**包括最新那一版在内**的每个版本打印
#    "Would deprecate ...@<ver>"。所以只有一种情况该用它：整模块都不再推荐。
#    单版本消歧请走文档面（README/BACKLOG 指升）+ GitHub Release 资产那条线，别拿整模块标记去换一格清晰。
# 5) push 之后把公网那条线当**验收判据**（不是当风险登记）：`scripts/blackbox/e2e_irm_line.py`
#    的命令从 README 反解，Release 资产到位后它才会绿；红了先看它归的哪一类（链路侧 / 确定性）。
```

> **载荷边界（本次发布实测；版本号只在 `BACKLOG.md` 自述）**：`.github/`、`.githooks/`、`.codeartsdoer/`、`.gitignore`、`docs/*/.gitkeep`、
> `.mcp.dev.json`、`.mcp.example.json`、`plugins/claude/.claude-plugin/*`、`plugins/claude/.mcp.json`
> 共 18 件**不随包分发**（点号开头的文件或目录 moon 一律排除）⇒ 从 mooncakes 装的人拿到的是代码+文档，
> MCP 配置要自己写；插件态分发走的是 GitHub Release 资产那条线，不是注册表。

---

## 11. Agent 服务（常驻网关 + 注册表）

把任意 agent 注册为「Agent 服务」：服务会话长期不中断、仅显式中断指令才终止；暴露范围支持 local/lan/global 三档。
计划全文：`fist-mbt/plan/draft/2026-11-21-fist-agent-service-platform.md`。
计划统一目录：`fist-mbt/plan/{draft,active,done}/`（T0r27 收编，在流→`draft/`、执行中→`active/`、终态→`done/`；旧路径 `docs/plans/` 不再新增）。

**六个 MCP 工具**（生命周期：registered → running → draining → stopped）：

| 工具 | 语义 |
|---|---|
| `agent_service_register` | 注册（幂等；自动创建独立 ns + ACL；transport = mcp/cli/http；exposure = local/lan/global） |
| `agent_service_start` | 对应 agent 手动拉起：置 running + 会话三件套落库（可选 `gateway_pid` 回填真实网关 pid） |
| `agent_service_stop` | **唯一中断途径**：draining（拒新任务）→ stopped（注册保留，可再 start） |
| `agent_service_status` / `agent_service_list` | 查询常驻状态 / 心跳 / 暴露端点 |
| `agent_service_revoke` | 撤销注册（须先 stop） |

**常驻网关**（`scripts/fist_gateway.py`，托管 stdio 子进程 + watchdog + 心跳 + 审计）：

```bash
# 先注册（MCP 工具），再由对应 agent 手动拉起网关：
python scripts/fist_gateway.py --service-id svc-<name> --port 18640 \
  --db .fist-mbt/data/agent-services.db --host 127.0.0.1 \
  --api-key-file .fist-mbt/data/svc-<name>.apikey --open-firewall
```

- 端点：`GET /health`（活体）、`POST /mcp`（JSON-RPC 转发，调用方带 `X-API-Key` 头）、`GET /v1/tasks/<task_id>?wait=1`（终态同步等待，见下）
- 终态同步等待（wait=1 长轮询）：`GET /v1/tasks/<task_id>?wait=1` 在任务到达终态时返回，**网关判定的终态集合是 `已完成` / `已归档`**（`scripts/autoplan.py` 的 `TERMINAL` 另含 `已暂停`，两处口径不同，勿混用）；网关每 2s 复查一次、单次上限 **25s**（硬编码），超时回当前态。不带 `wait=1` 只读当前状态、立即返回。`FIST_HTTP_WAIT_SEC`（默认 600s）**只作用于 `POST /mcp` 的 JSON-RPC 转发等待**——即 `executor_run` 一类执行类长任务经该通道时子进程回执的等待上限（`executor_run` `timeout_ms` 对齐 600000），**不改变 wait=1 端点的 25s 上限**
- 终态主动推送（**语义已定 · 网关侧未接线**）：任务到达终态时经 `.fist-mbt/data/laya-inbox.jsonl` 追加一条 `task_terminal` 通知（字段：`type` / `service_id` / `task_id` / `status` / `title` / `at`）。通道与纪律同 `scripts/autoplan.py` 的 `notify_task_terminal`（exec / resolve / sweep 三个终态落点）：append-only，按 `task_id+status` 幂等去重，同一任务同一终态只推一次，重复轮询不刷屏。**现状（2026-11-24 盘读）：`scripts/fist_gateway.py` 尚无该实现**——无 `notify_terminal`、无 `--selftest`，`reports/2026-11-22-shim-terminal-push-report.md` 描述的网关三处改动在当前工作树上不存在；现役推送由 `autoplan.py` 一侧承担。待网关侧接线后，本行去掉「未接线」并补 `--selftest` 自证（notify_terminal 非终态不写 / 终态追加 / 幂等去重 / 异态追加）
- watchdog：子进程崩溃自动重启（退避 1s/5s/30s）；心跳 60s 刷新 `agent_service.session_last_heartbeat`
- 模型自动路由：默认自动加入（端点登记进 `.fist-mbt/data/model-router-default.json` 的 `agent_services` 数组）；`--no-join-model-router` 退出
- S3 挑战签名透传：`X-S3-Challenge` / `X-S3-Signature` 头自动注入 claim / reserve_scope / lock_acquire 参数（验签与 nonce 消费留在 fist serve）
- 黑盒判据：`python scripts/blackbox/e2e_agent_gateway.py`（A1-A9 九臂）

### 11.1 消息闭环（msg/ 目录约定 · 设计真源 `fist-mbt/plan/draft/2026-11-24-msg-loop-closed.md`）

消息池直接长在仓内 `.fist-mbt/msg/`（本仓已是 git 仓库，不需要独立消息伴生仓；跨机同步走 git pull/push）：

| 目录 | 用途 |
|---|---|
| `.fist-mbt/msg/inbox/` | 待处理消息落盘点（跨机 agent `git push` 到这里） |
| `.fist-mbt/msg/processed/` | 转发成功后的归档（防重触发；`git commit+push` 后即跨机可见回执） |
| `.fist-mbt/msg/.failed/` | 转发失败、重试 3 次（webhook backoff）后的死信归档 |

**消息 JSON schema**（`inbox/*.json`，一文件一条消息）：

```json
{ "task_id": "T0r66", "action": "execute", "target": "svc-codearts",
  "endpoint": "http://127.0.0.1:18641/mcp", "payload": { ... } }
```

| 字段 | 语义 |
|---|---|
| `task_id` | 消息/任务标识（如 `T0r66`） |
| `action` | 动作（当前固定 `execute`） |
| `target` | 目标 agent 的服务标识（`agent_service_register` 的 service-id，如 `svc-codearts`） |
| `endpoint` | 目标 agent 网关端点（`http://127.0.0.1:<port>/mcp`） |
| `payload` | 透传载荷（经 `tools/call execute` 交给目标 agent） |

**流转**：消息落盘 `inbox/*.json` → mcp-watcher fs watch 命中 `*.json` → webhook action POST 到 `endpoint`（载荷为 `tools/call execute`）→ 处理完成移 `processed/` → git 提交推送形成跨机回执闭环；失败重试 3 次后移 `.failed/`。触发与归档是 mcp-watcher 规则配置职责（fs watch + webhook action + 归档移动均为现成能力），fist-mbt 侧只约定本目录结构与消息格式。

### 11.2 会话内嵌 worker（`fist agent`）

**让 agent 在会话内后台常驻、自己去任务池领活**：轮询 → 领取 → 调用执行器 → 回写回执，
不依赖 cron/schtasks/systemd，随会话拉起，重启从池子 + 状态文件恢复。
能力面说明见 `docs/agent-service-skill.md`，计划卡见
`fist-mbt/plan/active/2026-11-25-fist-agent-worker-issue1.md`。

> 🔴 **当前可用性（2026-11-25 实测）：这一层尚未接线，命令在本机不可用。**
>
> | 项 | 读数 |
> |---|---|
> | P0 骨架代码 | 齐备（`cmd/cli/agent.mbt`，748 行：单实例锁 / 三态状态机 / 一轮 list→claim→packet / `--once` / `--dry-run`），但**未接进 CLI、未入 git 跟踪面** |
> | `node dist/fist-mbt.js agent status` | `未知子命令: agent`，**rc=2**（产物构建早于骨架） |
> | P1 执行器（`--executor` 模板 + 超时 + stdout/exit 收集） | **不存在**（全仓零命中，见 `reports/2026-11-25-T0r87-executor-writeback-inventory.md`） |
> | P2 仓库池 / 跨机接线 | **不存在**；跨机介质伴生仓是空仓（见 `reports/2026-11-25-T0r89-crossmachine-pool-wiring-report.md`） |

命令面（设计口径，接线后生效）：

```bash
fist agent serve [--once] [--dry-run]   # 取单实例锁 → 轮询一轮 → 常驻 / 单轮
fist agent run                          # serve --once 的别名（跑一轮退出）
fist agent status                       # 只读状态 / 日志尾（不改任何东西）
fist agent stop                         # 标 stopped + 释放锁（不杀进程）
```

设计红线：**执行器外置**（worker 不内置 LLM）、**server 保持被动不改造**
（worker 零 spawn server，只操作状态文件 + SQLite）。状态落 `<data_dir>/agent-service/`
（跟 `FIST_DB_PATH` 改道走）；`--dry-run` 照读照算但不写状态、不改库；
native 目标臂如实报「未实现」而不是静默回 OK。

**现在就要「长期可调用」请用上一节那条线**（`agent_service_register` + `scripts/fist_gateway.py`），
它已上线实弹；两者的分工见 `docs/agent-service-skill.md` §4。

---

## 12. 常见问题排查

| 现象 | 原因与处理 |
|---|---|
| `Missing required _meta field: io.modelcontextprotocol/protocolVersion` | `params._meta` 键名缺少 `io.modelcontextprotocol/` 前缀，参见第 4 节 |
| `initialize` 返回 `Method not found` | 正常：本 server 无需握手即可用 `tools/list` / `tools/call` |
| `task already exists: T0` | 根任务唯一，当前库已有 T0；换新目录启动或等归档后 `task_cleanup` / `delete` |
| 中文乱码 / `gbk codec can't decode` | Python 侧务必 `encoding="utf-8", errors="replace"` 解码 stdout |
| 父任务 `claim` 报「非法迁移: 当前是[待验收]」 | 子任务全绿后父已自动上卷，直接 `verify → archive`，勿再 claim |
| `fist-mbt.db` 出现在 git 状态 | `*.db` 已被 `.gitignore` 忽略，无需手动处理 |
| `store_open` 报"打开命名空间失败" | 非 default ns 检查 `data_dir` 是否合法、可写；default/空 ns 应检查主库路径（`FIST_DB_PATH` 或默认主库路径），不要去找 `.fist-mbt/data/default.db` |
| `audit_permission` 报"未知角色" | 合法值：`human_steward` / `leader` / `agent`（小写） |

---

## 13. 一句话总结

FIST-Mbt = 用纯 MoonBit 实现的 FIST 指挥官任务编排 + MCP STDIO Server（本机 `tools/list` 实测 **206 个 MCP 工具**；
此数由 `scripts/check_usage_tool_count.py` 与 server 注册真源逐次对表，漂移即红）。
对 AI 客户端而言：**pub/claim/plan + spec 深拆 → 子任务闭环 → verify 上卷 → archive**，
一路 `tools/call` 即可完成多智能体任务的发布、认领、拆分、执行、验收、归档全生命周期管理。

**M8 新增能力**：Omega 验证闭环（一票否决 + 自动修复）、智能调度预览、执行器抽象层、成本追踪与预算告警、
心跳持久化 + WAL 并发、执行元数据扩展。

---

## 14. 事件驱动任务编排（PLAN_TRIGGER_ORCHESTRATION，P0-P4 + 打磨）

> 「任务表即事件总线」——任务新增/状态更新/agent PID 拉起挂掉全部触发器事件化，
> 消费器 MCP 真动作响应，长周期任务配好即跑直达达成或手动终止。

### 14.1 架构（三层）

```
层1 触发器层：tasks INSERT/UPDATE → SQLite 触发器 → event_log 表（DB 内副作用）
层2 消费器层：event_log 消费 → MCP 真动作（派单/状态机推进/父子联动/PID 生命周期/长周期闭环）
              三种模式：--dry-run（测试）/ --loop（500ms 轮询兜底）/ --watch（近实时零轮询）
层3 生命周期层：agent PID 拉起/退出 → 事件回写 → T3/T4 触发
```

### 14.2 触发器（SQLite，DB 内持久化）

| 触发器 | 事件 | 载荷 |
|---|---|---|
| `trg_task_created` | AFTER INSERT ON tasks | task_created（task_id, new_status） |
| `trg_status_changed` | AFTER UPDATE OF status,assignee ON tasks | status_changed（task_id, old_status, new_status, agent_pid） |

### 14.3 消费器（scripts/event_consumer.py）

| 模式 | 命令 | 语义 |
|---|---|---|
| 单次 | `python scripts/event_consumer.py` | 消费当前未消费事件（轮询兜底） |
| 循环 | `python scripts/event_consumer.py --loop` | 500ms 间隔轮询（近实时兜底） |
| 监听 | `python scripts/event_consumer.py --watch` | watchdog 文件监听（<100ms 零轮询，SQLite WAL 伴随文件） |
| 测试 | `python scripts/event_consumer.py --dry-run` | 只打印动作不真调 MCP |

**动作分派**：task_created→task_list 派单提示；status_changed→T3 拉起/T4 退出续轮/父子联动/长周期闭环（GOAL_REACHED/MANUAL_TERMINATE 终态检测）。

### 14.4 daemon runner（Windows 计划任务）

| 脚本 | 用途 |
|---|---|
| `scripts/event_consumer_runner.ps1` | daemon runner（隐藏窗口 + 日志 + 防重入锁 pidfile） |
| `scripts/register_event_consumer_task.ps1` | 计划任务注册（at startup + every 5min，lock 防重叠） |

注册：`pwsh -File scripts\register_event_consumer_task.ps1`（管理员）；卸载：加 `-Uninstall`。

### 14.5 测试（scripts/test_event_consumer.py）

`python -m pytest scripts/test_event_consumer.py -v`（23 例：分派逻辑 dry-run/MCP mock/event_log 卫生/清理机制/触发器链路 e2e/MCP 客户端）。

### 14.6 边界（范围纪律）

- SQLite 触发器实测可用——「若不支持才切 PG」条件不成立，**不需要 PG**
- mcp-watcher watch 包是 MoonBit 库——Python 消费器用 watchdog 等价（文件事件跨语言桥）
- 不自动 claim（claim 需 assignee 身份由 agent 自领）
- 不改 baton 状态机（只加触发器层）
- 轮询兜底保留（owner「非轮询为主轮询兜底」）
