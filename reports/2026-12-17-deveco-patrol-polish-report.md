# DevEco 巡检 · 推进打磨优化完善（2026-12-17）

## 结果摘要
- **验收面**：`moon test --target js` = **2183/2183 passed, failed 0**；`scripts/check_fmt_gate.py` = **PASS（moon fmt --check rc=0）**。
- **代码/判据**：
  - `scripts/check_tool_required_sync.py`：修 `_schema_block` 的假红（单行 props 形 required 解析丢失），3 处误报清零；`--selftest` 14→17 格，补「单行形必解析 / 单行形不误红 / 多行形回归」三格。
  - `src/server/tool_cov_agent_service_test.mbt`（新增）：agent_service 六工具 3 格覆盖（注册面 / 生命周期 / BUG-658 会话守卫），工具覆盖缺口 6→1。
  - `scripts/blackbox/e2e_issue_scan_index_parity.py`：spawn `serve` 补 `FIST_DB_PATH` 改道（BUG-122 面）。
  - `src/server/issue_scan.mbt`：去掉注释里的本机身份路径。
  - `cmd/cli/help_topics.mbt`：`FIST_VERSION` 0.3.16 → 0.3.17（R11 硬门）。
- **文档对齐现状**：9 份现状面文档测试数 2180→2183；README 离线/内网线资产名 `fist-mbt-js-v0.3.16.zip`→`v0.3.17.zip`；`scripts/README.md` 补登记 3 支脚本 + 去重 + 断头孤行并回（`check_doc_dup` / `check_scripts_index` 归零）；`run_guards.py` 命名判定面登记读数 1→2。
- **判据读数（本轮转绿）**：`check_tool_required_sync` / `check_demo_isolation` / `check_scripts_index` / `check_doc_dup` / `check_registration_numbers` / `check_release_asset_names` / `check_tool_coverage`(剩 1 为他单 WIP)。

## 资源消耗
- 单会话完成；全量 JS 测试跑 2 轮（改动前 2180、改动后 2183），`moon fmt` 仅对 `src/server` 包执行（备份 141 份源文件前后哈希比对，**只有新文件被动**）。
- 守卫电池全量跑 2 轮（189 格）。

## 任务分配记录
- 本单由用户（human_steward 语境）派发；执行身份 `deveco-code`；未再拆子任务（单会话可闭环，按金条「轻/中任务直接子代理」原则自办）。
- 账本说明：`namespace=sigma-lang` 在库内无既有任务（`store_open` 后 `tasks=0`，全工作区 db 检索无该 ns 记录）。为让台账与实际交付一致，按指挥官原话在该 ns 补发布同名根任务后 claim/execute/submit（created_by=human_steward，逐字复用派单描述与验收口径）。

## 遗留风险
1. `check_plugin_sync` / `gen_plugins --check` 仍红：`memory/bugs.md` 在他单未提交 WIP 中，此刻重投影会把他单改动烘进四宿主生成物 ⇒ 应由 bug 账本持有方与其改动同批重投影（AGENTS 同批纪律）。
2. `check_merge_markers` 报的「1 处」是 **27 个已跟踪但被删文件**（docs/plans → docs/proposals 迁移在飞）导致输入面不完整，**不是冲突标记**；迁移收口后自愈。
3. `check_test_sync` 真判据需 `temp/pt27.log` 前置，battery 记 SKIP；本报告以「全量实跑 2183」与「9 份声明已同批改为 2183」双证据对齐。
4. `fist_longrun_checkpoint` 仍无测试（`src/longrun` 为他单未提交 WIP，未碰）。

## 后续建议
- bug 账本持有方提交 `memory/bugs.md` 时同批 `python scripts/gen_plugins.py`，随后复跑 `check_plugin_sync` / `check_host_skill_parity` / `check_host_installable`（三者同源，一次收口）。
- longrun WIP 落盘后补 `fist_longrun_checkpoint` 的 A 面测试，工具覆盖即可归零。
- `check_publish_payload` 的 `website/style.css`：由 website 归属方决定「入库」还是「进 .gitignore」，本单不代裁。

## 超额内容
- 顺手修掉 `check_doc_dup` / `check_registration_numbers` / `check_release_asset_names` 三类存量漂移；`issue_scan.mbt` 本机路径泄漏。
- `check_tool_required_sync` 的修复采用「字符串字面量感知」解析，避免描述文本里的 `a: b` 反向误命中（并在注释里写清失效形态）。

## 来源
- 派单原文（用户消息）：《DevEco 巡检：推进打磨优化完善》，验收「全量测试绿 + fmt 门绿」。
- 证据命令与读数见 `memory/2026-12-17.md`。
