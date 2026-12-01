# T0r87 · P1「执行器+回写」只读盘点与最小改动面

- 日期：2026-11-25
- 任务：T0r87（ns=`autoplan`）
- 任务源：`fist-mbt/plan/active/2026-11-25-fist-agent-worker-issue1.md:22-24`（P1 条）
- 性质：**只读盘点 / 最小改动方案**；本轮未改任何 MoonBit 源码，未提交、未 push、未 merge
- 工作树：dirty（他方 WIP 在场）⇒ 全程无 git 写操作

---

## 一、结论摘要

| 格 | 结论 | 证据 |
|---|---|---|
| P1 本体 | **不存在**——全仓无 `--executor` 命令模板、无 `{packet}/{project}/{task_id}` 占位替换、无 worker 侧 claim→execute→submit 链 | 全仓检索 `--once`/`agent.lock`/`FIST_AGENT`/`{packet}`/`task_packet` 在 `src/`、`cmd/`、`scripts/`、`services/` 零命中 |
| 前置 P0 | **整体不存在**：`cmd/cli` 无 `agent` 子命令，无单实例文件锁、无 `agent-service/` 状态目录、无 `--once/--dry-run` | `cmd/cli/subcmd.mbt:20-30` 的 `parse_subcmd` 只有 `serve/version/demo/doctor/upgrade/help` |
| 可复用面 | **已存在且够用**：argv 构造、spawn+超时+stdout/exit 收集、失败归因、缺配提示、HTTP 客户端、MCP 协议库、池 yaml 协议 | 见 §三 逐件行号 |
| 最小改动面 | **新增 1 个纯计算函数 + 1 处 cmd/cli 接入点**（P0 骨架必须先落地） | 见 §四 |
| 本轮交付 | 本盘点文档（含路径/行号/验收口径） | — |

> 关键判断：**P1 不能脱离 P0 单独接线**。P1 的所有部件都要挂在 `fist agent serve` 的子命令面、
> `agent.lock` 单实例锁和 `<data_dir>/agent-service/` 状态目录上；这三样现在都没有。
> 因此本轮按约束只做「只读盘点 + 最小改动方案」，不越界补 P0。

---

## 二、现状面：P1 要求的六件事各自落在哪

| P1 要求（计划原文） | 现状 | 落点 / 缺口 |
|---|---|---|
| `--executor` 命令模板（`{packet}`/`{project}`/`{task_id}`） | **无** | 现有 `build_command` 只接受 `prompt~/model~/workdir~`，**没有 packet 路径入参**（`src/executor/cli_argv.mbt:138-169`）。模板替换是新增面 |
| 超时 | **有，语义可直接复用** | `run_check_external(cmd,args,workdir,timeout_ms)`（`src/server/run_check_js.mbt:121`）；看门狗 `setTimeout` 杀进程并回 `timeout after <ms>ms`（`:75-78`）。native 桩明确拒绝（`src/server/run_check_native.mbt:5-16`）⇒ 只有 js 目标可用 |
| stdout/exit 收集 | **有** | spawn 回执 `{ok, code, error, stdout, stderr, stdout_capped, stderr_capped}`（`run_check_js.mbt:69-74`）；`code` 为 `-1` 表示信号终止/崩溃 |
| 未配置 ⇒ claim-only 回执 `executor_missing` | **半有**：提示常已有，**回执字段未接** | `executor_missing_hint(name)`（`cli_argv.mbt:27-32`）文案含「不会静默返回成功」，可原样复用；但 `execute` 工具**没有** `executor_missing` 出参（schema 见 `src/server/server.mbt:3074-3092`），需新增或由 worker 自己写进 `failure_reason` |
| 失败写 `failure_reason` 不假绿 | **字段已在，值未接** | `execute` schema 有 `failure_reason`（`server.mbt:3089`）、实现读取（`:3118`）。worker 侧需把它填成归因档而不是空串 |
| `execute → submit`；`--auto-verify` 才 `verify` | **引擎动作齐、worker 无** | `@engine.FistEngine` 的 `execute/submit/verify` 齐备（`cmd/cli/main.mbt:256-285` 的 demo 就是这条链）；缺的是 worker 调用面 |
| `commissar_send` 回执 | **有** | `commissar_send(project_dir, sig, at_ms)`（`src/ops/ops_commissar.mbt:157`），`CommissarSignal{kind,target,text,ns}`（`:90-105`） |
| HTTP 回写通道 | **有** | `ofm_chat_http(url,body,timeout_ms)`（`src/server/ofm_http_js.mbt:44-56`）证明 js 侧 `fetch` + JSON-RPC POST 可行；协议库 `colmugx/mcp@0.17.4` 已在 `src/server/moon.pkg:17-18` |
| 任务包（packet）落盘 | **无（属 P0）** | 无 task-packet 读写实现；池侧有 yaml 协议可参照：`scripts/run_fist_task_pool.py`（`.git/fist/tasks/{backlog,claimed,done,failed}` + `machines.yaml`） |

---

## 三、可复用件清单（行号取证）

| 件 | 位置 | 复用点 |
|---|---|---|
| 子命令词法 / 退出码 | `cmd/cli/subcmd.mbt:9-40` | `Subcmd` 变体表 + `USAGE_ERROR_EXIT_CODE=2`；P0 加 `Agent` 变体时的接入点 |
| CLI 分发臂 | `cmd/cli/main.mbt:40-59` | `match parse_subcmd(sub)` 唯一分派处；`--executor` 等旗标的解析要挂这里 |
| 用户参数访问（跨 target） | `cmd/cli/main.mbt:89-120` | js/native 偏移不同（js `i+2` / native `i+1`），已有三腿兜底 |
| argv 构造注册表 | `src/executor/cli_argv.mbt:16-18,128-169` | `external_executors()` = aider/atomcode/ofm；`build_command` 是唯一 argv 出口 |
| 失败归因档 | `src/executor/cli_argv.mbt:182-236` | `CliFailure{NotExecutable,Timeout,NonZeroExit,SignalKilled,DispatchFailed,Unknown}` + `label()` + `classify_cli_failure(error)` ——**P1「不假绿」的现成归因面** |
| 处置提示 | `src/executor/cli_argv.mbt:249-309` | `cli_retry_policy(kind)` / `cli_failure_hint(name,kind)`：`NotExecutable` 才配说「不可用」，超时/非零退出各有处方 |
| spawn 原语 | `src/server/run_check_js.mbt:121-191` | 单一收口点，`run_check`/`executor_run`/`ocr_scan`/git 共用（BUG-538 已接线日志） |
| HTTP JSON 客户端 | `src/server/ofm_http_js.mbt:12-56` | fetch + AbortController + `{ok,status,body,error}`；`status=0` 与「拿到响应但非 2xx」刻意区分 |
| 引擎生命周期 | `cmd/cli/main.mbt:256-285` | claim→execute→submit→verify 的真实调用形状（内存 store 版 demo） |
| 池协议（P2 参照） | `scripts/run_fist_task_pool.py:1-60,130-200` | `init/publish/claim/release/archive/fail/list`；`FAULT` 变异注入面（判例-29/30 口径） |
| 跨机桥（P2 参照） | `scripts/git_pool_bridge.py:1-24` | remote-inbox 两种 JSON 形状：`{"action":"submit",...}` 与 `{"id":...,...}` —— **P1 回写体与它同族，应直接对齐** |

---

## 四、最小改动面（方案，未实施）

### 4.1 新增：`--executor` 命令模板展开（纯计算，零 IO）

落点：`src/executor/cli_argv.mbt`（该文件自我定位即「只保留参数怎么拼这一层」，见 `:1-10`）。

```
pub fn expand_executor_template(
  template~ : String,
  packet~ : String,
  project~ : String,
  task_id~ : String,
) -> Result[String, String]
```

- 语义：把 `{packet}` / `{project}` / `{task_id}` 三个占位符替换为实参；**未出现的占位符不报错**，
  出现未知占位符（`{xxx}` 不在三者内）⇒ `Err`（不猜测、不降级，与 `build_command` 未知执行器同口径 `:160-168`）。
- 安全边界：产出仍是 argv 数组交给 `spawn`，**不经 shell**（沿用 `:7-10` 的既有边界说明）；
  替换后仍需过 `prompt_ok` 的 NUL 检查。
- 白盒锁：`src/executor/cli_argv_wbtest.mbt` 增 3 格（正常替换 / 未知占位符必 Err / 缺占位符原样透传）。

### 4.2 新增：worker 一轮的执行+回写（IO，挂在 P0 的 `agent` 子命令下）

落点：`cmd/cli/agent*.mbt`（新文件，属 P0 骨架的一部分，本轮**不建**）。

每轮动作序列与复用件：

| 步 | 动作 | 复用 |
|---|---|---|
| 1 | 单实例锁 `agent.lock` | P0 |
| 2 | 心跳/状态写 `<data_dir>/agent-service/` | P0 |
| 3 | `list` 取待办 → `claim` | MCP 工具（已有）或直连引擎 |
| 4 | 读 task-packet，展开 `--executor` 模板 | §4.1 + `{packet}/{project}/{task_id}` |
| 5 | `run_check_external(bin,args,packet.project,timeout_ms)` | `run_check_js.mbt:121` |
| 6 | `classify_cli_failure(res.error)` → `failure_reason` | `cli_argv.mbt:219` |
| 7 | 未配置执行器 ⇒ 只 claim，`failure_reason = executor_missing_hint(...)` | `cli_argv.mbt:27` |
| 8 | `execute(failure_reason~) → submit` | `server.mbt:3118` 字段已在 |
| 9 | `--auto-verify` 为真才 `verify` | 默认**不** verify（P1 明确） |
| 10 | `commissar_send(...)` | `ops_commissar.mbt:157` |

### 4.3 必须随 P0 一起改的面（本轮不动）

| 面 | 文件 | 说明 |
|---|---|---|
| 子命令 | `cmd/cli/subcmd.mbt` | 加 `Agent`；`USAGE_ERROR_EXIT_CODE=2` 契约不变 |
| 帮助 | `cmd/cli/help_topics.mbt` | P3 才需要 |
| 插件态 | `plugins/**`（生成投影） | 工具数变化才需 `python scripts/gen_plugins.py`；**本轮零工具数变化** |

---

## 五、验收口径（给下一轮 / P0 实施者）

1. `--executor` 未配置时**必须**产出 claim-only 回执，且回执里带 `executor_missing` 语义文本（不得是空 `deliverable` 的成功）。
2. 执行器失败时 `failure_reason` 非空，且取值来自 `CliFailure::label()` 之一（`TIMEOUT`/`NONZERO_EXIT`/`NOT_EXECUTABLE`/`SIGNAL_KILLED`/`DISPATCH_FAILED`/`UNKNOWN`）——**不许把 TIMEOUT 写成 NOT_EXECUTABLE**（这正是 `cli_failure_hint` 立条理由，`:279-310`）。
3. `execute → submit` 必须成对；`--auto-verify` 缺省关。
4. stdout/exit 收集：回执须能看到 `code` 与 stdout 尾部（含 `stdout_capped` 标记）。
5. 幂等：同一 task_id 重放不产生第二条 claim（池协议 `owner_guard` 口径，`run_fist_task_pool.py` 的 M1 变异对照同形）。
6. rc 契约：用法错 = 2（`subcmd.mbt:35`），执行器失败 ≠ 用法错。

---

## 六、缺口与风险

| 项 | 内容 |
|---|---|
| **P0 未做 ⇒ P1 无法端到端验证** | 本轮只能验到「复用件签名可读」这一层；§4.1 的纯函数可在 P0 之前先落地并上白盒锁（它是纯计算，无依赖） |
| **`run_check_external` 仅 js 目标可用** | native 桩直接 `Err`（`run_check_native.mbt:5-16`）⇒ worker 必须以 js 产物运行；与 AGENTS.md「JS 后端是权威稳定门槛」一致 |
| **`executor_missing` 不是既有出参名** | P1 原文用了 `executor_missing` 这个词，但 `execute` schema 无此字段。建议**复用语义而非造新键**：走 `failure_reason`，避免第二套回执字段（判例「同一规则多份实现」） |
| **`{packet}` 的物理形态未定** | P0 说 task-packet，P2 说 yaml backlog；两者需在同一轮定死一个格式，否则 4.1 的 packet 入参会变成猜的 |
| **自报身份边界** | `agent`/`assignee`/`executor` 自报不可验证（AGENTS.md BUG-430/464 S1）——worker 回写**不提高**该面安全性，只是让冒充后果延伸到池子 |
| 并发 | 工作树脏、他方 WIP 在场；本轮未做任何 git 写操作，未碰 `plugins/**` |

---

## 七、来源

- 计划真源：`fist-mbt/plan/active/2026-11-25-fist-agent-worker-issue1.md:19-35`
- 复用面取证：`src/executor/cli_argv.mbt`、`src/server/run_check_js.mbt`、`src/server/run_check_native.mbt`、`src/server/ofm_http_js.mbt`、`src/ops/ops_commissar.mbt`、`cmd/cli/subcmd.mbt`、`cmd/cli/main.mbt`、`src/server/server.mbt`
- 池协议参照：`scripts/run_fist_task_pool.py`、`scripts/git_pool_bridge.py`
- 同族前序：`reports/2026-11-25-T0r84-node-version-gate-report.md`、`reports/2026-11-25-T0r85-http-bridge-dist-report.md`、`reports/2026-11-25-T0r88-msg-pool-atomic-rename-report.md`
