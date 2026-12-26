# BugHunter 覆盖台账（fist 寻虫自治环 · 三件套二）

- **任务**：T0r116（ns=`autoplan`，P19 `2026-11-25-bughunter-builtin-autonomy-loop`）
- **产出时间**：2026-11-25
- **产出人**：xiaoquan（只读盘点，未改任何产品代码）
- **上游真源**：[`reports/2026-11-24-bughunter-selfhunt-findings-report.md`](2026-11-24-bughunter-selfhunt-findings-report.md)
  （7 条通过 7-Q 门的发现 + 5 条已丢弃假阳性 + 7 处覆盖缺口）
- **方法提示词**：[`_fist_meta_prompts/bug_hunt_prompt.md`](../_fist_meta_prompts/bug_hunt_prompt.md)（T0r115 产物，本台账的派发口径来源）
- **用途**：下一轮「寻虫轮」按本台账取一个**未审切片**派发到空闲身份；产物走标准报告 +
  7-Q 门自检格式，结果回写本台账。

---

## 0. 阅读约定

- **状态**：`已审` = 本轮狩猎实际读过并有结论；`部分` = 只读了表层/抽样；`未审` = 从未进过狩猎面。
- **owner**：该切片的**建议派发对象**（不是既成事实），空闲身份可认领。
- **轮次标记**：`R-2026-11-24` = 首次自驱狩猎轮；`R-N+1` = 下一次待派轮次。
- **读数一律实测**：本台账所有数字来自本轮实跑（命令与读数见 §4 证据节），不抄旧文档自述。
- **本文件不含计数断言**：条目数会增删，**刻意不写死总数**（本仓判例：写死一个数就是下一颗漂移雷）。

---

## 1. 上一轮（R-2026-11-24）实际覆盖面

三路并行子代理，每路加载 bb-methodology / triage-validation / redteam-mindset / evidence-hygiene。

| 路径 | 覆盖状态 | 结论落点 |
|---|---|---|
| `src/store/store_sqlite.mbt`（抽样） | 部分 | BUG-652（HIGH）、BUG-657 |
| `src/engine/`（execute/verify + longrun 新增） | 部分 | BUG-656（MemoryStore::clear） |
| `src/server/server.mbt` | 部分 | BUG-653 / 654 / 655 |
| `src/server/evolve_lesson.mbt`、`src/evolve/evolve.mbt` | 部分 | BUG-655 |
| `src/router/`（`pool_pick` / `quota_admitted`） | 表层 | 无发现（仅登记为缺口） |
| rx-mbt `rhop/cipher_gcm.mbt` | 部分 | BUG-5（native-only） |

**本轮已覆盖切片清单**：`store_sqlite` 事务路径、engine execute/verify 路径、server evolve handler 族、
router 配额入口、rx-mbt gcm 原语。**其余 src 目录/文件从未进过狩猎面**（见 §3 缺口 G1~G7）。

---

## 2. 分母（src 体量 · 实测）

盘点命令：`for d in src/*/; do ls "$d"*.mbt | wc -l; cat "$d"*.mbt | wc -l; done` +
按 `_test.mbt` 拆产品/测试两面的精确统计脚本（本轮实跑）。

| 包 | 产品文件 | 产品行 | 测试文件 | 测试行 |
|---|---:|---:|---:|---:|
| `src/server/` | 108 | 42881 | 22 | 7120 |
| `src/engine/` | 69 | 18915 | 29 | 6905 |
| `src/store/` | 29 | 11543 | 10 | 2349 |
| `src/router/` | 34 | 9447 | 4 | 631 |
| `src/ops/` | 26 | 8287 | 6 | 2771 |
| `src/omega/` | 6 | 1746 | 5 | 915 |
| `src/claimguard/` | 2 | 2385 | 0 | 0 |
| `src/hat/` | 8 | 1755 | 0 | 0 |
| `src/longrun/` | 6 | 1465 | 0 | 0 |
| `src/filebind/` | 2 | 1227 | 0 | 0 |
| `src/executor/` | 6 | 1212 | 4 | 434 |
| `src/core/` | 13 | 2806 | 0 | 0 |
| `src/symbolic/` | 3 | 724 | 0 | 0 |
| `src/evolve/` | 13 | 2516 | 4 | 361 |
| `src/display/` | 3 | 371 | 3 | 320 |
| `src/ltl/` | 3 | 666 | 0 | 0 |
| `src/constraint/` | 2 | 516 | 0 | 0 |
| `src/index/` | 3 | 205 | 1 | 40 |
| `src/evidence/` | 3 | 441 | 2 | 205 |
| `src/diff/` | 2 | 277 | 1 | 206 |
| `src/decompose/` | 5 | 539 | 1 | 93 |
| `src/consistency/` | 0 | 0 | 1 | 124 |
| **合计** | **346** | **109924** | **93** | **22474** |

> 读数口径：`src/**/*.mbt` 共 **132398 行**；其中产品 **109924** / 测试 **22474**。
> 另有 `cmd/**` 15 个 `.mbt`（3200 行）、`tests/**` 2 个（241 行）、`atgc/**` 5 个（524 行）、
> `scripts/blackbox/` 28 个判据（8597 行）、`scripts/*.py` 183 个（其中 `check_*.py` 102 个）。

### 2.1 「零测试提及」切片（实测，非推断）

判据：以**全仓测试面 + 黑盒脚本面**语料（`src/**/*_test.mbt`、`tests/**`、`scripts/**`、`cmd/**`）
为底，统计每个产品文件的文件名 stem 出现次数，命中 0 次即「从未被任何测试或黑盒脚本点名」。
实测 **63 / 346 个产品文件零提及**，按行数降序前 25：

| 文件 | 行数 | 所属包 | 状态 | owner | 轮次 |
|---|---:|---|---|---|---|
| `src/ops/ops_pipeline.mbt` | 981 | ops | 未审 | 空闲身份 | R-N+1 |
| `src/server/github_sync.mbt` | 752 | server | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_supervisor.mbt` | 733 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/ops/ops_loop.mbt` | 603 | ops | 未审 | 空闲身份 | R-N+1 |
| `src/omega/omega_tool.mbt` | 600 | omega | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_dag_mc.mbt` | 445 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_triage.mbt` | 365 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/executor/cli_argv.mbt` | 310 | executor | 未审 | 空闲身份 | R-N+1 |
| `src/router/model_router_caf.mbt` | 307 | router | 未审 | 空闲身份 | R-N+1 |
| `src/evolve/github_client.mbt` | 306 | evolve | 未审 | 空闲身份 | R-N+1 |
| `src/hat/hat_defs.mbt` | 298 | hat | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_circuit.mbt` | 284 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_saga.mbt` | 270 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/hat/hat_config.mbt` | 266 | hat | 未审 | 空闲身份 | R-N+1 |
| `src/ops/ops_hats.mbt` | 264 | ops | 未审 | 空闲身份 | R-N+1 |
| `src/server/stdio_js.mbt` | 263 | server | 未审 | 空闲身份 | R-N+1 |
| `src/ops/ops_heal.mbt` | 261 | ops | 未审 | 空闲身份 | R-N+1 |
| `src/store/store_specs.mbt` | 257 | store | 未审 | 空闲身份 | R-N+1 |
| `src/decompose/milestone.mbt` | 246 | decompose | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_challenge.mbt` | 221 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/store/store_challenge.mbt` | 221 | store | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_contract.mbt` | 215 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/store/store_sqlite_challenge.mbt` | 194 | store | 未审 | 空闲身份 | R-N+1 |
| `src/engine/engine_phi.mbt` | 193 | engine | 未审 | 空闲身份 | R-N+1 |
| `src/engine/omega_gate.mbt` | 187 | engine | 未审 | 空闲身份 | R-N+1 |

> **口径边界（必须读）**：这张表是「**没有测试点名过它**」，不等于「代码是坏的」，
> 也不等于「实现层未被调用」——`ops_pipeline` / `engine_supervisor` 很可能由 `server.mbt` 注册并间接执行。
> 它的正确用途是**派发排序依据**：零点名 = 既无外壳锁也无实现锁 = 坏了没人知道，优先审。

---

## 3. 覆盖缺口登记（G1~G7 · 来自 R-2026-11-24 报告 §覆盖缺口，逐条实测复核）

| # | 缺口 | 范围 / 证据 | 状态 | owner | 轮次 |
|---|---|---|---|---|---|
| **G1** | `engine_rsv.mbt` 后段 | 文件实测 **1194 行**；缺口段 **L321-1194**。已逐行审过的仅前段 `judged_role*` / `verify_challenge_sig` / `s3_issue_challenge`；未审函数实测包括：`s3_consume_nonce`(L446)、`challenge_cleanup`(L476)、`rsv_set`(L671)、`rsv_try_set`(L795)、`locks_try_acquire`(L957)、`key_rotate_verdict`(L1147)、`key_revoke_verdict`(L1182)<br>- R-N+1：**已审（全文覆盖）**，两条新发现——**F1** `agent_register_key` 轮换路径「先消费 nonce 后验签」（`server.mbt` L9150 消费先于 L9153 验签 ⇒ 旧钥签名失败也烧票）；**F2** 首登第二步验签通过后**不消费** nonce（L9291-9335 窗口零消费点 ⇒ 一次性不变量在首登面失真）。二者均**不在** BUG-477 / BUG-466 已修面内。另：`rsv_set` 无裁决覆盖案经调用面实证**弃报**（生产工具面零调用）、清理激进档 vs 保守档为有意的策略分层（非缺陷）。证据 `reports/2026-11-25-bughunt-G1.md`；基线读数 `moon_test_env.py --target js src/engine` = **407/407/0** | 已审 | 空闲身份 | R-N+1 |
| **G2** | `engine.mbt` 全量状态机转移 | 实测 **2386 行**；上轮仅抽样 execute/verify + longrun 新增。非法转移 / ACL 缺口未穷举 | 部分 | 空闲身份 | R-N+1 |
| **G3** | 两后端方法级等价性 | 上轮只比过 `clear()` / `update_task_if_status`；其余方法对（`store.mbt` 1335 行 vs `store_sqlite.mbt` 4459 行）未穷举 | 部分 | 空闲身份 | R-N+1 |
| **G4** | store 并发 race（≥10x） | 上轮受预算限制未做并发竞态复测；实测 `src/**` 测试面仅 `boundary_probe_wbtest` / `ltl_monitor_invariant_wbtest` 提及 race 字样 | 未审 | 空闲身份 | R-N+1 |
| **G5** | router `pick_inner` 选择逻辑 | 定义在 `src/router/model_router.mbt:1033`；调用点 `:947`。上轮仅表层读 `pool_pick` / `quota_admitted`。旁证：`model_router_caf.mbt` 注释明写「不改 pick_inner：多分支返回，插排序会牵动配额游标更新」⇒ 该函数**重构敏感度高** | 表层 | 空闲身份 | R-N+1 |
| **G6** | native 目标（两仓） | Windows native 已知坏（账本 BUG-527），全部验证仅在 `--target js` 完成；rx-mbt BUG-5 恰是 native-only，只在沙箱原生复现过一次 | 未审 | 需 CI/Linux | R-N+1 |
| **G7** | 其它 moonbit 项目扩面 | 本机实测存在：`sigma-lang` 46 个 `.mbt`、`mcp-watcher` 74、`mcpconftest` 210、`QRFlux` 115（合计 445 个源文件，均已排除 `.mooncakes`/`_build`） | 未审 | 空闲身份 | R-N+1 |

### 3.1 新发现缺口（本轮盘点新增，上游报告未列）

| # | 缺口 | 证据 | 状态 | owner | 轮次 |
|---|---|---|---|---|---|
| **G8** | 工具「外壳零覆盖」7 个 | 实跑 `python scripts/check_tool_coverage.py`：扫描 179 个工具，**A 外壳面 172/179，零覆盖 7 个**：`agent_service_register` / `agent_service_revoke` / `agent_service_start` / `agent_service_status` / `agent_service_stop` / `fist_longrun_checkpoint` / `fist_longrun_guard`（7 个均 `impl=unmapped`）。判据 rc=1<br>**- R-N+1：已审**（T0r150，2026-11-25）——出账 **BUG-658（high：同名 re-register 静默拆会话）** + **BUG-659（medium：guard 双阈值负值语义反转）**；丢弃假阳性 B/C/D/E。证据 [`reports/2026-11-25-bughunt-G8.md`](2026-11-25-bughunt-G8.md) | 已审 | 空闲身份 | R-N+1 |
| **G9** | ocr 候选池已登记、待过滤 | `Tnr-FIST-Mbt-Cypy代码审查报告.md`（实测 14992 字节）：FIST-Mbt **471 条发现（critical 13）**、已审 86 文件。**候选池已入台账（§5.5，含 severity/category 实测读数）**；**7-Q 门过滤未执行** ⇒ 仍是待派工作，不是已完成项 | 部分 | 空闲身份（T0r122 登记 / 下轮执行） | R-N+1 |
| **G10** | 零测试提及切片 63 个 | 见 §2.1；最大 `ops_pipeline.mbt` 981 行从未被测试/黑盒点名 | 未审 | 空闲身份 | R-N+1 |

> G8 的 7 个工具与 §2.1 的 63 个文件是**两个不同口径**：G8 是 MCP 工具接线面（有无测试碰它），
> §2.1 是文件点名面。二者交集与并集都是下一轮派发的输入。

---

## 4. 既有覆盖机制（复用面 · 三件套三的落点参考）

狩猎轮不新建调度器，登记进下面这些既有常驻动作即可。

| 机制 | 路径 | 口径 |
|---|---|---|
| explore 看门狗（30 分钟兜底） | `scripts/explore_watchdog_prompt.md` + `explore_watchdog_wrapper.ps1` + `explore_watchdog_hidden.vbs` | Windows 计划任务 `FIST-Mbt-ExploreWatchdog` 每 30 分钟无窗唤醒；红线「只读盘点，复位/派发归管家会话」 |
| 巡检三拍工具 | `scripts/butler_patrol.py` | 四服务健康 + laya-inbox 尾部 + 任务池状态分布 + 复位候选；rc=1 = 有不活体 |
| 触发哨兵 | `scripts/fist_gateway.py` 在 submit/verify 成功点写 `patrol_trigger.json` | 无窗、幂等、去抖 60s |
| watcher 规则面 | `.mcp-watch.json` + mcp-watcher | 已有规则文件 → webhook / `tools/call` 派发通道（⚠️ 事件投递链实测静默，见账本，接线前须先复通） |
| 自驱闭环 | MCP `selfdrive_init` / `selfdrive_append` / `selfdrive_publish_next` | 无需自建调度，每轮把「取一个未审切片 → 派发」写成 append |
| 工具覆盖判据 | `scripts/check_tool_coverage.py` | 外壳面/实现面双查，rc=0 全绿 / 1 有零覆盖 / 2 判据无法自证；**当前 rc=1（7 个零覆盖）** |

> **三件套三接线顺序建议**：`butler_patrol.py`（已在跑，只读）→ 每轮追加一段「按本台账 §2.1/§3 取最优先未审切片」的判定 →
> 写 `temp/` 狩猎简报 + `patrol_trigger.json` 哨兵 → 由既有 watchdog 唤起空闲身份执行。**不改 `.git`、不动他人 WIP**。

---

## 5. 下一轮派发清单（按优先级）

| 顺位 | 切片 | 理由 | 交付格式 |
|---|---|---|---|
| ~~1~~ | ~~G1 `engine_rsv.mbt` L321-1194~~ **已完成（R-N+1）** | 鉴权 nonce 消费 + 密钥轮换 verdict，安全面最敏感；函数名已定位（§3 G1） | 报告 + 7-Q 门逐条 → 见 `reports/2026-11-25-bughunt-G1.md` |
| 2 | G8 七个零覆盖工具 | 判据实跑 rc=1，**已有尺会红**；补外壳锁成本最低、收益直接 | 白盒锁 + `check_tool_coverage.py` 转 rc=0 |
| 3 | G2 `engine.mbt` 状态机非法转移 | 2386 行，转移矩阵可穷举（合法/非法 × 角色 × ACL） | 转移矩阵表 + 反例探针 |
| 4 | G3 两后端方法级等价性 | `store.mbt` vs `store_sqlite.mbt`，BUG-656 同族可能还有分裂 | 等价性矩阵 + 差异逐条 |
| 5 | G10 零测试提及 Top 切片 | 63 个文件中行数最大的 6 个（`ops_pipeline` 981 / `github_sync` 752 / `engine_supervisor` 733 / `ops_loop` 603 / `omega_tool` 600 / `engine_dag_mc` 445） | 每个一条契约表 + 最小探针 |
| 6 | G5 router `pick_inner` | 单函数、重构敏感（`model_router_caf.mbt` 注释为证），但行为分支多 | 分支真值表 + 配额游标回归锁 |
| 7 | G7 扩面项目 | 445 个源文件分四仓，先做 mcp-watcher（与 EP-03 修复轮同源，收益叠加） | 分仓报告 |
| 8 | G4 store 并发 race | 需要 ≥10x 并发复测预算，成本最高 | 并发探针 + 竞态矩阵 |
| 9 | G9 ocr 候选池过滤 | 471 条中 **102 条 critical+high** → 逐条 7-Q 门，产出入账清单而非新狩猎（候选池已于 T0r122 登记，见 §5.5） | 过滤清单 + 丢弃原因 |
| 10 | G6 native | 本机不可验（BUG-527），交 CI/Linux 臂 | — |

---

## 5.5 ocr 候选池（扫描面 · T0r122 登记）

**来源**：`E:\IDEProjects\AI\DownLoads\open-code-review\Tnr-FIST-Mbt-Cypy代码审查报告.md`（2026-09-24，
三项目 1220 条去重发现；其中 **FIST-Mbt 471 条 / critical 13 / high 89 / 已审 86 文件**）。
**结构化真源**：同仓 `ocr-reports/merged-FIST-Mbt.json`（**实测 471 条 `comments`**，逐条含 path/content/severity/category）。

**实测 severity 分布**（`python -c` 直读 JSON 的 `Counter`）：

| severity | 条数 |
|---|---:|
| critical | 13 |
| high | 89 |
| medium | 218 |
| low | 148 |
| medium-high（非枚举） | 1 |
| info（非枚举） | 1 |
| 缺失 | 1 |

**实测 category 分布**：bug 238 / test 88 / maintainability 84 / security 24 / performance 21 / other 8 / documentation 8。

> ⚠️ **102 条（critical+high）是入闸面**，按 `_fist_meta_prompts/bug_hunt_prompt.md` §5.5.1 必须逐条过 7-Q 门
> 才入账；medium/low/非枚举值一律先留候选池观察。
> ⚠️ **`medium-high` / `info` / 缺失不属于 ocr 技能声明的四档枚举** ⇒ 归入时映射 `medium-high→high`、
> `info→low`、缺失→`medium`，并在过滤台账注明原值（不得静默改数）。

### 5.5.1 ocr 过滤台账（入账闸门执行记录）

| # | ocr 条目（path:start_line） | 原 severity | 7-Q 结果 | 处置 | 入账编号 / 丢弃原因 |
|---|---|---|---|---|---|
| — | **尚未执行**（本轮只做登记，未做过滤） | — | — | — | 待派：下轮按 §5 顺位 9 执行 |

**这一格刻意留空**：本轮验收范围 = 「纳入覆盖台账并按本闸门重新过滤」的**入账口径与登记**，
**不含 102 条的逐条 7-Q 判定**（那是下一轮狩猎任务，需实跑复现，不得凭报告自述代判）。

---

## 6. 回写约定（下一轮产物如何更新本台账）

1. 新发现入账：`memory/bugs.md` 追加条目（精确锚点，不重写全文）。
2. 覆盖状态推进：把对应切片在 §1 / §2.1 / §3 的状态从 `未审`/`部分` 改为 `已审`，
   并在条目后加一行 `- R-N+1：<结论一句话> / 证据 <路径或读数>`。
3. 缺口消灭：G 条目移入「已闭合」小节，保留原文（本仓纪律：墓碑删掉等于历史消失）。
4. 计数面：若改动触及 `memory/bugs.md`，同批必须跑 `python scripts/gen_plugins.py`
   （AGENTS.md 提交门禁）。

---

## 7. 证据（本轮实测命令与读数）

| 项 | 命令 / 路径 | 读数 |
|---|---|---|
| src 体量 | `for d in src/*/; do ls "$d"*.mbt \| wc -l; cat "$d"*.mbt \| wc -l; done` | 产品 346 文件 109924 行；测试 93 文件 22474 行；`src/**/*.mbt` 合计 132398 行 |
| 其它代码面 | `ls cmd/**.mbt` / `tests/**.mbt` / `atgc/**.mbt` / `scripts/blackbox/*.py` | 15(3200) / 2(241) / 5(524) / 28(8597) |
| 脚本面 | `ls scripts/*.py` | 183 个，其中 `check_*.py` 102 个 |
| 工具覆盖 | `python scripts/check_tool_coverage.py` | 扫描 179 工具；外壳 172/179；零覆盖 7（名单见 §3 G8）；rc=1 |
| 格式门基线 | `python scripts/check_fmt_gate.py` | rc=0 |
| HEAD | `git log -1 --format=%h` | `892f46450` |
| 关键切片行数 | `wc -l` | `engine_rsv.mbt` 1194、`engine.mbt` 2386、`router/model_router.mbt` 1388、`store_sqlite.mbt` 4459、`server.mbt` 12860 |
| `pick_inner` 定位 | grep | 定义 `src/router/model_router.mbt:1033`，调用 `:947` |
| 扩面项目 | `find <repo> -name '*.mbt' -not -path '*/.mooncakes/*' -not -path '*/_build/*'` | sigma-lang 46 / mcp-watcher 74 / mcpconftest 210 / QRFlux 115 |
| ocr 候选池（报告） | `ls -la <ocr>/Tnr-FIST-Mbt-Cypy代码审查报告.md` | 14992 字节（FIST-Mbt 471 条，critical 13） |
| ocr 候选池（结构化） | `python -c` 直读 `<ocr>/ocr-reports/merged-FIST-Mbt.json` 的 `comments` + `Counter(severity/category)` | **471 条**；critical 13 / high 89 / medium 218 / low 148 / medium-high 1 / info 1 / 缺失 1；category bug 238 / test 88 / maintainability 84 / security 24 / performance 21 / other 8 / documentation 8 |
| ocr CLI 可用性 | `command -v ocr`（2026-11-25） | **不在 PATH**；源仓内有 `ocr.exe` / `ocr2.exe`（各约 81MB）。两个技能 SKILL.md 仅在 `<ocr>/skills/`，未进 `~/.atomcode/skills/` ⇒ 本次走代理原生逐文件审读口径（prompt §5.5.2 退路） |
| **G8 覆盖判据复跑**（T0r150，2026-11-25） | `python scripts/check_tool_coverage.py` | `[扫描] 工具 179 个 · 测试文本 1794823 字符`；`[A 外壳面] 有覆盖 172 / 179`；零覆盖 7（名单见 §3 G8）；`[结论] 外壳零覆盖 7 / 179（3.9%）；覆盖率 96.1%`；**rc=1** |
| **G8 切片基线** | `python scripts/moon_test_env.py --target js src/longrun` | Total tests: **20, passed: 20, failed: 0**（全绿 ⇒ 两处新缺陷均绕过现有实现层锁） |
| **G8 探针面** | `temp/g8_probe.py` ~ `temp/g8_probe11.py`（临时，FIST_DB_PATH 改道 `temp/*.db`） | F1 主发现 3 链（`g8_probe3`/`g8_probe4`/`g8_probe11`）；F2 两组对照（`g8_probe7`/`g8_probe10`）；KILL 格（`g8_probe11` 未注册 id ×4、`g8_probe2` 并行 id 内部生成） |
| 三件套一产物 | `_fist_meta_prompts/bug_hunt_prompt.md` | T0r115 为 10681 字节；**T0r122 新增 §5.5**（双方法论对照表 + 统一入账闸门 + Delegation 调用口径） |

---

## 来源

- 上游报告：[`reports/2026-11-24-bughunter-selfhunt-findings-report.md`](2026-11-24-bughunter-selfhunt-findings-report.md)
- 计划：[`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`](../fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md)（P19）
- 方法提示词：[`_fist_meta_prompts/bug_hunt_prompt.md`](../_fist_meta_prompts/bug_hunt_prompt.md)（T0r115 建立；**T0r122 补 §5.5 扫描面×狩猎面**）
- 方法学技能：Claude-BugHunter 84 技能（`bb-methodology` / `triage-validation` / `redteam-mindset` / `evidence-hygiene`，本机 `~/.atomcode/skills/` 已装）
- 扫描面真源：`<ocr>/Tnr-FIST-Mbt-Cypy代码审查报告.md` + `<ocr>/ocr-reports/merged-FIST-Mbt.json`（外部只读仓）
- 扫描面技能：`open-code-review` / `open-code-review-delegate`（`<ocr>/skills/<name>/SKILL.md`，**待分发**）
- 本台账产出：T0r116（ns `autoplan`，执行身份 xiaoquan，2026-11-25）
- ocr 候选池登记：T0r122（ns `autoplan`，执行身份 workbuddy，2026-11-25）



