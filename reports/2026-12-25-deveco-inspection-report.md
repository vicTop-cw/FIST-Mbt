# 2026-12-25 · DevEco 巡检报告（推进打磨优化完善）

任务：namespace `moon-acceptance` / `T0`《DevEco 巡检：推进打磨优化完善》
执行者：deveco-code ｜ 日期：2026-12-25 ｜ 权威稳定门槛：JS 后端（Node v25.2.1）

## 一、结果摘要

| 项 | 状态 |
|---|---|
| 全量测试 | **2203/2203 passed, failed 0**（`python scripts/moon_test_env.py --target js`，日志 `temp/pt27.log`）|
| 格式门 | **PASS**（`python scripts/check_fmt_gate.py` → `moon fmt --check rc=0`）|
| 测试总数单一真源 | **PASS**（`check_test_sync --total 2203`：157 份文档 / 17 条声明全等 / 豁免 27 条有效）|
| 文档面 J1–J19 | **PASS**（`check_doc_surface.py`）|
| 徽章 ↔ 快照 | **PASS**（`check_badge.py temp/pt27.log README.md --fresh`；README_EN 同源同值）|
| 插件态 cl7 | **PASS**（`check_plugin_sync.py`：4 宿主 / 64 文件 / 200 工具 / v0.3.17）|
| 工具覆盖 | **PASS** 181/181（100%）|
| 宿主可装性 | **PASS**（`check_host_installable.py [--selftest]`）|

开工时全仓读数与文档**并不同源**：实测 2203，而 9 份现状面文档仍停在 2195；README_EN 的 quickstart 回显行停在 2067。本轮把三者收口到同一真源。

## 二、改了什么（逐条可复核）

### A. 现状面文档 ↔ 实测读数

`2195 → 2203`（测量日期戳同步 `2026-12-19 → 2026-12-25`）：README.md、README_EN.md、README.mbt.md、AGENTS.md、ARCHITECTURE.md、docs/SOP.md、docs/agent-map.md、docs/deliverable.md、scripts/scoring_rubric.md。
**另修** README_EN.md:26 的 `# → Total tests: 2067, passed: 2067` → 2203。

### B. 判据补面 B1：R6 quickstart 回显面（`scripts/check_test_sync.py`）

**失效形状（本轮实测）**：`collect_claims()` 为放过 `docs/probe-authoring.md` 里**故意造出来的**教学假读数而跳过 ```` ``` ```` 围栏块；但 README / README_EN 的 quickstart 回显行正住在围栏里 ⇒ R1 看不见；`check_badge` 只盯 README.md ⇒ README_EN 彻底没人管。结果：README_EN 落后实测 **136 项**，而全仓守卫全绿。

**修法**：单立 R6，只收 `README.md` / `README_EN.md` 的 `Total tests: N, passed: M` 形状（不把教学示例的地盘收进来），**含围栏照判**；两份都缺回显行 ⇒ **rc=2 自拒**（`r6_fatal()` 纯函数把「判据没读到被检面」与「文档写错了数」分开，run() 据此不冒用违例档）。

**对照（`--selftest`，变体数由 `run_case` 实测累加 = 40）**：

- 变异对照 `R6 quickstart-echo-stale-in-fence`：把 README_EN 围栏回显改回旧数 ⇒ **必须红**（实红）。
- 反向对照 `R6 teaching-echo-not-quickstart`：围栏里的教学示例不在 quickstart 面 ⇒ **不许红**（实测不红）。
- 自拒对照 `R6 quickstart-echo-missing-selfrefuse`：两份都不带回显行 ⇒ 出「R6 自拒」条目（实测出）。
- **实现路径格**（判例-29）：`r6_fatal()` 挑得出自拒条目、**不把普通违例当自拒**（两条断言各自成立）。

### C. 判据收口 B2：`serve` 只对本仓条目要求（`scripts/check_host_installable.py`）

**失效形状**：D2 宽松档原写「每个 server 的 `args` 若存在必须含 `serve`」——那是 `.mcp.dev.json` 只有 fist-mbt 时的口径。现在同一文件里还有外部 server `actus`（`python -m vools.actus.cli mcp`），它**本来就没有** `serve` 子命令 ⇒ 判据恒红，且「红的是另一套 CLI 的合法配置」，不是本仓缺陷。

**修法**：`serve` 只对 server 名含 `fist` 的条目要求；名字不含 `fist` 却带 `*.js` argv 的条目只打 **info WARN**（「改名逃逸」从静默盲区变成可见提示）。判据自述（docstring D2 ④）与实现同批改，符合 J10「范围自述==实现」。

**对照**：T4g（外部 CLI 无 serve 不误红）、**T4g2 变异对照**（同一外部条目改名成 `fist-xxx` 却不带 serve ⇒ 必红，证明放行是「按名字豁免外部 CLI」而不是「serve 判定被摘掉」）、T4g3/T4g3-2（`*.js` 但名字不含 fist ⇒ 不判红 + 必出 WARN）。

### D. 版本/计数面收口

- `.dsh/fist-mbt-plugin/package.json` 0.3.15 → **0.3.17**（== `moon.mod`，D1 manifest 对表）。
- J4（注册表发布版本只许一处权威自述）：PLAN_DEP_REUSE_20261223.md 4 处 vsql-mbt 版本字面量改为指向 `BACKLOG.md`；同文件「server 655/655 全绿」改为包级读数措辞（非全量总数声明）。PLAN_TRIGGER_ORCHESTRATION_20261224.md 的跨仓「vsql 83/83」同法改口径。
- J15（归档文档文件名日期前缀）：两份 ofm 文档 `git mv` 为 `YYYY-MM-DD-` 前缀，文首自述同步。
- 插件态重投影：`python scripts/gen_plugins.py`（真源含在途 AGENTS.md 改动 + 本轮计数面）⇒ cl7 PASS。

## 三、资源消耗

- 全量 JS 测试跑 **3 次**（基线 / 收口复核 / check_badge --fresh 真跑），单次约 2~3 分钟；`run_guards` 全电池 1 次（190 格，含 240s/格限时）。
- 临时产物全部落**仓内**：`temp/pt27.log`（测试日志）、`temp/_sync_counts.py`（一次性批量替换，跑完即删）。**未读写仓外任何路径**（宿主本地副本 `~/.atomcode`、`~/.codeartsdoer` 明确未动）。

## 四、任务分配记录

单一执行者（deveco-code）自驱完成；未派子代理、未开新窗口。分流判定为「中任务（多文件 + 需验证循环）」，按 FIST 纪律自做 + 自审（判据自检 + 变异对照）。

## 五、遗留风险（**均不在本轮授权面内**）

`run_guards` 全电池 190 格 / 失败 32（开工时同量级）。逐类性质：

1. **他人在途脚本缺执行面**：`devco_patrol_cron.py` / `dispatch_task.py` / `event_consumer.py` 未登记进电池 ⇒ `check_battery_count_doc` FATAL、`check_selftest_inventory_doc` 连带红。修法属「谁加脚本谁给执行面」，本轮不代登记（登记=对别人未收口的脚本下结论）。
2. **工作树删了 27 份计划面文档**（`docs/plans/*`、`fist-mbt/plan/*`）⇒ `check_merge_markers` 报「输入面不完整」、`check_scripts_index` 点名 8 个未登记脚本。这些是**别人的删除动作**，恢复或提交都不该由本轮决定。
3. **宿主本地技能副本滞后**（`check_host_skill_parity`：atomcode / codearts）——副本在 `~/.atomcode` / `~/.codeartsdoer`，**仓外**；本轮硬约束禁止读写仓外路径 ⇒ 未同步（预期红）。
4. `check_publish_payload` P1：`website/style.css` 未跟踪又未被 ignore（`website/` 整目录在途，`index.html`/svg 同）——按判据口径「P1 第一反应是 `git add`，不是 ignore」，属在途交付物，未抢。
5. native 轨未复跑（平台限制，`-lsqlite3` 链接问题见 BUG-527）；JS 为权威稳定门槛。
6. `check_badge` / `check_test_sync` 的 fresh 档需要 `temp/pt27.log`；CI 上由各自步骤自行产日志，不受影响。

## 六、后续建议

1. **R6 同族扩面**：`docs/SOP.md` 等「教人跑命令」的手册也有围栏回显行；若要扩，先按 R6 的形状（只认 `Total tests: N, passed: M`、只认指定文件清单）逐份加，别把教学示例面收进来。
2. **`check_host_skill_parity` 的仓外副本**：建议把它降为 **WARN 档或 CI 跳过**——仓内无法自证仓外副本，且本轮硬约束已证明「一次巡检不可能同时满足 parity 与不许读仓外」。
3. **在途三脚本**：收口时按 AGENTS「往 scripts/ 加 .py 必须同批给执行面」补 case / diag / `EXEMPT_RULES`，再重跑 `check_battery_count_doc`。
4. 本轮未 `git commit`（用户未要求，且工作树有大量他人改动，按 `-- <明确路径>` 纪律需逐笔分账）。

## 七、超额内容

- 顺手把 `scripts/README.md` 的两条脚本说明与实现同步（R6、D2 serve 收口），避免 J10 型「自述滞后」。
- 发现并记录了一个**判据真空**（围栏代码块让 README 的复制基线逃出 R1），并把它做成了回归锁而不是只在报告里说一句。
