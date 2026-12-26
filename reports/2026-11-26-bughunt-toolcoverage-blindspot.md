# BugHunter 报告 · 工具覆盖判据分母漏扫 3/4 注册面（BUG-660）

| 项 | 值 |
|---|---|
| 日期 | 2026-11-26 |
| 狩猎方身份 | 超级管家巡检兜底轮（ExploreWatchdog）· 只读探虫 |
| 切片范围 | `scripts/check_tool_coverage.py` × 注册真源 `scripts/_tool_registry.py` × `src/server/*.mbt` |
| 终审方式 | 实测读数 + 变异对照（扩面前后逐名核对） |
| 证据读数 | `_tool_registry.tool_count()` = **197**；判据 `extract_tools()` = **179**；扩面后零覆盖 **14**（判据现报 7） |
| 建议入档 | `memory/bugs.md` 追加 BUG-660 + `reports/bughunter-coverage.md` 相关切片状态回写 |

---

## 1. 结论

`scripts/check_tool_coverage.py`（BUG-455 立的「外壳 + 实现两层」覆盖判据）**只从
`src/server/server.mbt` 一个文件抽工具名**，而本仓的工具注册早已拆到 4 个文件、
两种形态。后果是判据的**分母残缺 18 个**：它报「外壳零覆盖 7 / 179」，
真实面是 **14 / 197** —— 有 **7 个工具从未被任何测试碰过，而判据完全看不见它们**。

这与该判据的存在理由正相反：BUG-455 的立据原文写着
「实现层 208 格全绿、工具照样是坏的」「零覆盖的危害不是实现没测，而是外壳与实现之间那根线没测」。
现在这根线本身**有一半是瞎的**。

---

## 2. 证据（全部实测）

### 2.1 判据现状读数

```
$ python scripts/check_tool_coverage.py
[扫描] 工具 179 个 · 测试文本 1794823 字符
[A 外壳面] 有覆盖 172 / 179
  外壳零覆盖 7 个：agent_service_register / agent_service_revoke / agent_service_start /
                   agent_service_status / agent_service_stop / fist_longrun_checkpoint / fist_longrun_guard
[结论] 外壳零覆盖 7 / 179（3.9%）；覆盖率 96.1%
```

### 2.2 真源口径（同一时刻，仓库未变）

```
$ python scripts/_tool_registry.py
工具真源：197 个（扫描 26 份 src/server/*.mbt）
```

`_tool_registry.py` 是本仓**工具注册读取的单一真源**（2026-10-14 收口，注释明写
「所有消费者 import 本模块」），其口径为 `src/server/*.mbt`（排除测试）里
`instrumented_tool(<var>, "name", …)` 与链式 `<var>.tool("name", …)` 的**并集**。

### 2.3 差额归因（逐文件点名）

用同一时刻的静态读取逐组统计（非推断）：

| 注册文件 | 形态 | 抽出 | 外壳零命中 |
|---|---|---|---|
| `src/server/server.mbt` | `instrumented_tool(s1, …)` | **179** | 7 |
| `src/server/hat_hexa_tools.mbt` | `s1 = instrumented_tool(…)` | 3 | 0 |
| `src/server/supervisor_tools.mbt` | `let s1 = instrumented_tool(…)` | 8 | **3** |
| `src/server/mcpcf_embed.mbt` | `s1 = s.tool(…)` 链式 | 7 | **4** |
| **合计** | | **197** | **14** |

`check_tool_coverage.TOOL_RX = r'(?:instrumented_tool|tool)\(\s*(?:s\d*\s*,\s*)?"([a-z][a-z0-9_]*)"'`
—— 三重失配：① 只读 `server.mbt`；② 变量名不认 `let s1 = …` 之外的形状尚可，
但**完全不认链式 `.tool(...)`**；③ `[a-z][a-z0-9_]*` **不接受名字里的点号**，
所以 `mcpcf.*` 这一族即使扫到文件也会被正则排除。

### 2.4 判据看不见的 7 个工具（逐名在测试文本中出现次数 = 0）

```
agent_service_register       0      supervisor_prompt_inject    0
agent_service_revoke         0      supervisor_prompt_list      0
agent_service_start          0      mcpcf.report                0
agent_service_status         0      mcpcf.review                0
agent_service_stop           0      mcpcf.run_batch             0
fist_longrun_checkpoint      0      mcpcf.verify                0
fist_longrun_guard           0
```

测试文本取自与判据同口径的 282 份 `*_test.mbt` / `*_wbtest.mbt`（1,794,823 字符）。
其中 `agent_service_*` 与 `fist_longrun_*` 共 7 个**恰好就是判据点名的那 7 个**
—— 判据不是"漏了别的"，而是把同一批缺陷重复点名了一部分、又对另一批完全沉默。

### 2.5 变异对照（扩面即必红）

把扫描面从「仅 `server.mbt`」换成 `_tool_registry.server_files()` 的同口径
（`src/server/*.mbt`，排除 `_test`/`_wbtest`，并集两种形态），其余不动：

```
[A] 判据现口径: server.mbt 抽出 179 个, shell_missing=7
[B] 扩面口径: src/server 全非测试 .mbt 抽出 197 个, shell_missing=14
    新增点名: agent_service_register / agent_service_revoke / agent_service_start /
              agent_service_status / agent_service_stop / fist_longrun_checkpoint /
              fist_longrun_guard / mcpcf.report / mcpcf.review / mcpcf.run_batch /
              mcpcf.verify / supervisor_prompt_consume / supervisor_prompt_inject /
              supervisor_prompt_list
```

⇒ 锁**能红**，且红得精确（逐名）。反向对照：扩面后 197 == AGENTS 自述 197、
== `check_tools_sync.real_tools()` 的 197，三面自洽 ⇒ 扩面方向正确、不产生幻影工具。

---

## 3. 分析（根因 + 影响）

**根因**：`check_tool_coverage.py` 是 BUG-455（2026-10-27）立的，那时工具注册尚未拆分。
2026-10-14 收口 `_tool_registry.py` 时，**五个消费者被逐一接线**，
而 `check_tool_coverage.py` 不在 `consumers()` 名单里 ⇒ 它既没接真源，
也没人发现它悄悄成了第 6 个「本地实现」。

这正撞上 `_tool_registry.py` 注释里预言过的失效模式：

> 后果实测过两次：① 拆分发生时，5 处里只有 3 处跟上 ⇒ `check_doc_surface` 拿 148 口径**假绿**；
> ② 补完 3 处后，剩 2 处与新口径**互掐**。

这次是第 3 次同族，只是发生在**新成员**身上 —— 而 `consumers()` 名单（5 个）
把 `check_tool_coverage.py` 排除在外，所以那两格「口径收口」自检**结构上抓不到它**。

**影响面**：
- `ci.yml` 的覆盖门（`check_tool_coverage`）长期以 179 为分母报 96.1% 覆盖率，
  真实零覆盖是 **14 个 / 197**（92.9%）⇒ **CI 读数系统性偏乐观**；
- `supervisor_prompt_inject/list/consume` 与 `mcpcf.report/review/run_batch/verify`
  这 7 个工具**坏了没有任何门会红**（BUG-440/453/436/439 那一族的重复风险）；
- `reports/bughunter-coverage.md` §3 G8 的「7 个零覆盖工具」清单**不完整**
  （真值 14 个，且 G8 的 R-N+1 已审结论只覆盖了 server.mbt 那一族）。

**为什么不是「文档措辞」**：这是判据的**分子分母都错**，
且错误方向是**放松**（少报 7 个零覆盖），属 Q2 要求的「验证门被污染」形状。

---

## 4. 7-Q 自查表

| # | 问题 | 判定 | 依据 |
|---|---|---|---|
| Q1 | 可复现？ | **YES** | 最小复现即本报告 §2.1 vs §2.2 两条命令的真实读数；无需任何特权或凭据 |
| Q2 | 真实影响？ | **YES** | CI 覆盖率分母错 18（179 vs 197）、零覆盖少报 7 ⇒ 验证门偏乐观；受影响的是所有依赖该判据的 CI 轨与 G8 覆盖台账 |
| Q3 | 根因在范围内？ | **YES** | `scripts/check_tool_coverage.py`（仓库跟踪面内） |
| Q4 | 需特权？ | **NO** | 纯静态读取 + 既有判据命令 |
| Q5 | 未入档？ | **YES** | `grep -n "tool_coverage" memory/bugs.md` 只有 BUG-457（假绿报告）与一处「只看已注册工具」的方法论旁述，**无本条**；无同条目 |
| Q6 | 已实证？ | **YES** | §2.5 变异对照：扩面必红且逐名；§2.2 真源 197 三面自洽 |
| Q7 | 非已知无效类？ | **YES** | 不是措辞、不是两后端等价、不是测试残留态；是判据分母的**结构性漏扫** |

**Pre-Severity Gate**：未标 HIGH/CRITICAL。链条不需要攻击者，无数据损失；
定级 **medium**（CI 门读数偏乐观 + 7 个工具无门保护）。
端到端已复现 ≥2 次（§2.1 判据、§2.2 真源、§2.5 扩面对照三次独立执行）。

---

## 5. 已丢弃的假阳性 / KILL 记录

| 候选 | 丢弃原因 |
|---|---|
| **`pick_inner` P4 agent 分支窗口写回不落真池**（G5） | **Q6 NO（实测否证）**。原假设：`ModelQuota` 若为值语义，L1060 `quota_window_open(agent_pool[idx], now)` 只写副本。白盒探针（`src/router/_probe_agent_window_wbtest.mbt`，跑完已删）实测：`real_free[1].window_start = '2026-11-26T00:00:00Z'`，**写回了真池**；同包 239/239 全绿（含探针）。⇒ 值语义在本路径上仍落盘，假设不成立 |
| **`pool_label_tier_hint` 的 `contains("paid")` 误命中非兵种标签** | **Q1 NO**。无法构造出可粘贴的最小复现：调用方只有 `soldier_route_wbtest.mbt`，标签语义由调用方契约约束，且注释明文声明两形态都认 ⇒ 属「规范面已接受」（Q5 亦 NO） |
| **`force_switch` L1280 恒 `pool_pick(pool, 0, …)` 不推进游标** | **Q5 NO**。注释声明为「强制切换」的有意设计（不消费游标），且无实测证据表明它导致容量算错 |

---

## 6. 修复方向（只给方案，本轮不实施）

`check_tool_coverage.py` 的工具抽取应**委托 `_tool_registry.real_tools()`**，
而不是自己写正则读单文件 —— 这也顺带把它补进 `consumers()` 名单，
让 `_tool_registry.selftest()` 的两格「口径收口」从此能抓到它（结构上防第 4 次同族）。

需同批处理的下游读数（修后必变，须同步翻账，否则互掐）：
- `ci.yml` 覆盖门的期望输出（179→197）；
- `reports/bughunter-coverage.md` §3 G8「7 个零覆盖」→ 14 个，及 §5 顺位表；
- 任何引用「外壳 172/179」「覆盖率 96.1%」的报告正文。

**红线**：判据修改属 `scripts/` 跟踪面改动，按 AGENTS 提交门禁须 `moon fmt` 无关、
但**不得在本轮顺手改**（狩猎轮只读；修复单独走任务派发）。

---

## 7. 缺口与风险

- 本轮只读，未改 `scripts/`、未改 `src/`、未碰 `.git`、未动他人 WIP hunk。
- 临时探针 `src/router/_probe_agent_window_wbtest.mbt` 已删除，`src/router` 恢复 239 格基线（`Total tests: 239, passed: 239, failed: 0`）。
- `mcpcf.*` 是否全部真上协议：`embed_mcpcf_tools` 在 `stdio_js.mbt:229` /
  `stdio_native.mbt:8` 被调用，返回的 server 即 serve 实例 ⇒ 真上协议（已核）。
- 未审面：`src/` 之外的测试文件（`tests/` / `cmd/`）是否也覆盖这些工具 —— 本轮静态核对的 282 份测试全在 `src/**`，与判据口径一致；若 `tests/` 另有覆盖，结论需修正（下一轮复核）。

---

## 8. 来源

- 命令：`python scripts/check_tool_coverage.py` / `python scripts/_tool_registry.py`
- 源码：`scripts/check_tool_coverage.py:101-123`（`TOOL_RX` / `extract_tools`）、
  `scripts/_tool_registry.py:53-79`（两种形态并集）、`scripts/check_tools_sync.py:262-271`（委托真源）
- 注册面：`src/server/server.mbt` / `hat_hexa_tools.mbt` / `supervisor_tools.mbt` / `mcpcf_embed.mbt`
- 台账：`reports/bughunter-coverage.md` §3 G8、§5
