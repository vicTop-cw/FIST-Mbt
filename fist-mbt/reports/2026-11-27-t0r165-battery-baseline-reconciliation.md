# T0r165 电池基线对账报告（2026-11-27）

> **任务**：T0r161 公网删除 + run_guards 电池摘格后，battery2（186 格 / 39 FAIL）逐 FAIL 归类——
> ①T0r157 基线已有 known-red（记账不动）/ ②T0r161 删除引出的回归（当场修）/ ③其它存量漂移（列清单交 human_steward 定优先级，不修）。
> **执行**：workbuddy 续跑。前会话在收口前被额度窗口截断，②修复已落盘；本会话完成电池复跑（battery3）、逐格对照、三类清单与本报告。
> **验收面**：`.fist-mbt/tmp/guards-battery3.out`（本会话全量复跑）；对照面：`.fist-mbt/tmp_baseline_guards.log`（T0r157 基线，190 格）、`.fist-mbt/tmp/guards-battery2.out`（39 FAIL）。

## 1. 结论

1. **battery3 总读数：186 格 / 37 FAIL / 3 SKIP / 缺执行面 2**（rc=1，与 battery2 一致；battery2 = 186 格 / 39 FAIL）。
2. **② T0r161 删除残指已清零**：11 个被删文件名在 battery3 的 FAIL 行中 0 命中；`check_scripts_index` / `check_doc_dup` 直接跑均不点名任何被删文件；README 登记块 0 删除件条目；CI/根级执行面 0 命中（证据见 §3②）。
3. **②修复对应 0 格红→绿**——残指本身不构成电池格红面（`check_scripts_index` 只判 disk→README，被删文件已不在盘上不被扫；`check_doc_dup` 判重复块/孤行，删除件残项不属其形状）。验收口径转「残指清零」，全部证据见 §3②。
4. **battery3 的 37 FAIL = ①23 格（T0r157 基线 known-red）+ ③14 格（其它存量漂移）**，逐格清单见 §3。
5. battery2→battery3 转绿的 2 格（`check_underscore_ignore.py` ×2）为**环境性**（工作树 `_` 前缀未跟踪件现全部已 ignore 或属有意跟踪），与 ② 无关；基线红→battery2 起转绿的 `check_ps_encoding.py` 同属"红面消解"（可能与 T0r161 删除 `start-svc-webai.ps1` 或他单修复相关），非回归。
6. **③ 漂移有一格加重**：`test_plan_guards --selftest` 15/16→14/16（新增失败已点名，见 §3③）。
7. **P2 安全提示（最高优先级交 human_steward）**：`check_publish_payload` 现红面指向 `fist-mbt/reports/2026-11-26-history-purge-report.md` 内的 GitHub PAT 凭据形状（`ghp_` 前缀族；**本报告按 check_publish_payload 口径不复现值**）⇒ 需人审 + 轮换。

## 2. battery3 总读数与 battery2 diff 说明

| 指标 | 基线（T0r157） | battery2 | battery3 |
|---|---|---|---|
| 格数 | 190 | 186 | 186 |
| FAIL | 日志截断，可见段 25 格红 | 39 | **37** |
| SKIP | — | 3 | 3 |
| 缺执行面 | 2 | 2 | 2 |
| rc | — | 1 | 1 |

- 基线→battery2：T0r161 摘除 4 个 selftest 格（`web_bridge` / `notify_agent_service_up` / `check_net_exit_allowlist` / `check_global_exit_down` 的 `--selftest`），190→186。
- battery2→battery3 变化仅 3 格（其余 36 格红面同构不变）：

| 格 | battery2 | battery3 | 定性 |
|---|---|---|---|
| `check_underscore_ignore.py`（×2 格） | FAIL（共 3 处） | **PASS** | 环境性：工作树无游离 `_` 前缀件（未跟踪面均已 ignore 或属有意跟踪） |
| `test_plan_guards.py --selftest` | FAIL 15/16 | FAIL 14/16 | ③ 加重：新增 `drop-argparse-face-wiring`（autoplan 消息面漂移：期望「没有可执行项」，实测「[autoplan] 无存活服务可打：--service 未指定且候选池全死」）；`finalize-clean-same-level-idempotent` 持续红（同层归位把原文件弄丢，SameFileError 前兆） |
| 其余 36 格 | 红 | 红 | 红面同构，无变化 |

- 本轮无 TIMEOUT 格（单格限时 600s，R98）。前会话曾遇 `check_plugin_sync` 格因本机资源压力挂起 30 分钟（判定环境性）；本会话同格秒级通过——按「不因环境性挂起推翻已有修复」口径，该次挂起不改变任何格子定性。

## 3. 三类清单

### ① T0r157 基线 known-red（23 格 · 记账不动）

判据：基线（T0r157，T0r161 删除前）日志中已红、battery3 仍红。

| # | 格 | 基线红面 | battery3 红面 | 备注 |
|---|---|---|---|---|
| 1 | `check_tool_required_sync.py` | 3 处漂移/白名单过期 | 同 | |
| 2 | `check_doc_surface.py` | J16 分组表漏列 9 个真源工具 | 同 | |
| 3 | `check_doc_surface.py --selftest` | J14 CLI 帮助面自述 188 ≠ 真源 197 | 同 | rc=2 |
| 4 | `check_slave_task_list.py` | D1 文首「失配 0」实算 1 | 同 | |
| 5 | `check_dead_params_py.py` | 死参数 1 条 | 同 | |
| 6 | `check_registration_numbers.py` | 登记漂移（why 行） | 同 | |
| 7 | `check_foreign_ledger_entries.py` | 外来引用未入 WHITELIST | 同 | |
| 8 | `check_warning_ledger.py` | stale 条目 | 同 | |
| 9 | `check_known_red_until.py` | 免检牌无 until | 同 | |
| 10 | `check_known_red_until.py --selftest` | 10/11 | 同 | |
| 11 | `check_warning_ledger_reason.py --selftest` | 16/17 | 同 | |
| 12 | `check_warning_ledger_reason.py` | R5def 位置列飘移（engine.mbt:1228） | 同 | |
| 13 | `check_tool_add_completeness.py` | J16 族「数字对、名字错」 | 同 | |
| 14 | `check_tool_coverage.py` | 7 个工具无测试触碰 | 同 | |
| 15 | `check_entry_paths.py` | 现状面 5 处违例 | 同 | |
| 16 | `check_mcpcf_db_isolation.py` | rc=2 自拒（multi_store.mbt 形状漂移） | 同 | |
| 17 | `check_workflow_step_parity.py` | 步骤覆盖面不一致 1 条 | 同 | |
| 18 | `check_publish_payload.py` | **P1** website/style.css | **P2** 凭据形状 | ⚠ 红面已变：现指向 history-purge 报告内 GitHub PAT 形状（ghp_ 前缀族，值不复现）⇒ P2 事故级，见 ③-15，需人审+轮换 |
| 19 | `blackbox/check_merge_markers.py` | 跟踪面冲突标记 1 处 | 同 | |
| 20 | `check_scripts_index.py` | web_bridge.py 未登记 | pack_exe_to_md.py 未登记 | web_bridge 红面随 T0r161 删除自然消解（该件基线时「在盘未登记」，删除后不再被扫）；剩余红面属 ③-6（与 G1 缺面同源） |
| 21 | `check_doc_dup.py` | 红（重复块） | 红（`check_underscore_ignore.py` 重复登记 558/559 + 断头孤行 833） | 当前红面为 README 合并产物，非被删文件 ⇒ ③-7 |
| 22 | `check_py_stdout_encoding.py --selftest` | M6 无 PASS 行 | 同 | rc=2 |
| 23 | `check_py_stdout_encoding.py --all` | E1 pack_exe_to_md.py 非 ASCII print | 同 | 与 ③-6 同源 |

基线红→现绿（不计入 ①，红面消解、非回归）：`check_underscore_ignore.py` ×2（基线红 3 处 → battery3 绿，环境性）、`check_ps_encoding.py`（基线红 → battery2 起绿，可能关联 T0r161 删除 `start-svc-webai.ps1` 或他单修复）。

> ⚠ **基线日志截断**：`tmp_baseline_guards.log` 仅录得 190 格中的前 136 格（尾部 ~54 格无读数）⇒ 下表 ③ 中「基线不可核」的尾部格无法证实基线态；均按「与被删文件无关 + 任务卡/前会话预判」归 ③，不冒充 ①。

### ② T0r161 删除引出的回归（已修复 · 0 红格）

**定性**：11 个被删文件（`global_tunnel.py` / `check_global_exit_down.py` / `check_net_exit_allowlist.py` / `fist_auto_keys.py` / `fist-auto-candidates.json` / `web_bridge.py` / `run_fist_mbt_web.py` / `start-svc-webai.ps1` / `notify_agent_service_up.py` / `docs/2026-11-25-fist-auto-public-access.md` / `_single_exit_gate.py`）在执行面的**残指**（README 登记面 7 处 + `.py` 注释）。残指不构成任何电池格的红面 ⇒ 不出现在 39 FAIL 中；验收口径转「残指清零」（任务卡三面：工具计数面 / 登记面 / 文档面）。

**修复面**（前会话落盘，本会话复核在位）：

| 面 | 内容 |
|---|---|
| `scripts/README.md` 六处 | 删除件登记块摘除（`run_fist_mbt_web.py` / `notify_agent_service_up.py` 条目块）；`moon_env_probe` 常驻计数 8→7（第 8 件注「已随 T0r161 删除」）；新增「2026-11-26 摘除（T0r161）」说明段（记 `fist_auto_keys.py` / `fist-auto-candidates.json` 删除与 fist_gateway facade 归宿） |
| `scripts/gateway_guardian.py` | `check_net_exit_allowlist.py` 注释引用改历史注记形（「历史消费者…已随 T0r161 删除；本常量在本文件内仍作 FALLBACK 真源」） |
| `scripts/run_fist_mbt_http.py` | `run_fist_mbt_web.py` 注释引用同改历史注记形 |

**有意保留（非残指，不动）**：`fist_gateway.py` facade key 函数（`load_facade_key_module` / `load_facade_keys`，功能引用 `fist_auto_keys.py` 路径，模块缺失即 fail-closed 回 None）——T0r161 裁决保留、彻底摘除属 D 组独立小单；`check_plan_landing.py` L9、`autoplan.py` L121 历史/纪律性引用；`run_guards.py` L177/L810-813 电池格摘除记录注释（无害死代码）。

**验收证据（残指清零，本会话实测）**：

| 证据 | 读数 |
|---|---|
| battery3 FAIL 行 grep 11 被删名 | **0 命中** ⇒ 无格因 ② 残指而红 |
| `check_scripts_index.py` 直接跑 | 只点名 `pack_exe_to_md.py`（非被删件） |
| `check_doc_dup.py` 直接跑 | 只点名 `check_underscore_ignore.py` 重复块（558/559）+ 断头孤行 833（非被删件） |
| `scripts/README.md` 登记块 | 0 删除件条目（仅 L138 / L848 两处有意说明段） |
| `.github/workflows` / `.mcp*.json` / `moon.mod` / AGENTS 清单 / USAGE | 0 命中 |
| 工具计数面（`check_tools_sync` / `check_usage_tool_count`） | 绿（197 工具对表一致） |

**为何没有「修前红→修后绿的格名对照」**：② 残指（README 登记残项 / `.py` 注释）在任何电池格的红面里都没有对应条目——`check_scripts_index` 只判 disk→README（被删件已不在盘上、不被扫；其基线红是 web_bridge「在盘未登记」，随文件删除自然消解，属红面消解而非回归修复）；`check_doc_dup` 判重复块/孤行（删除件残项不属其形状）。⇒ ② 是执行面卫生修复，验收证据即上表「三面清零」；39 FAIL 中无一格是 ② 红面，battery3 亦无一格因 ② 转绿，两说自洽。

### ③ 其它存量漂移（14 格 + 4 项相关面 · 不修，交 human_steward 定优先级）

| # | 格 / 面 | battery3 红面（实测） | 定性 / 预判依据 | 优先级建议 |
|---|---|---|---|---|
| 1 | `test_plan_guards.py --selftest` | 14/16：`drop-argparse-face-wiring` + `finalize-clean-same-level-idempotent`（两失败名已点名） | 基线 16/16 绿，基线后转红（battery2 已 15/16），battery3 加重；与被删文件无关（前者 autoplan 消息面漂移、后者 finalize 同层归位文件丢失 bug） | **高**（门禁格 + 加重趋势） |
| 2 | `check_fix_acceptance_gate.py` | [T0r123] 格③ BUG-652 无点名小记 | 基线 PASS_EMPTY 绿，基线后转红；与被删文件无关 | **高**（修复闭环门禁） |
| 3 | `check_publish_payload.py`（P2 面） | history-purge 报告含 GitHub PAT 形状（ghp_ 前缀族，值不复现） | 基线红面是 P1（style.css），P2 为基线后新增红面；**P2=事故级：先发出去的版本撤不回** | **最高（安全：人审+轮换）** |
| 4 | `moon_env_probe.py` | `fist_msgpool_seekmoon.py:532` spawn moon 未接 `moon_env()` | 任务卡/前会话预判 ③（seekmoon 未进跟踪面） | 中 |
| 5 | `moon_env_probe.py --selftest` | L1：scanned=14（≥8 阈值未被 T0r161 拖穿），失败纯因 decide=1（seekmoon 未接线） | 任务卡/前会话预判 ③，本会话实测确认 | 中 |
| 6 | `check_scripts_index.py`（剩余红面） | `pack_exe_to_md.py` 未登记 | 与 G1 缺面同源，基线即在（基线红面当时是 web_bridge） | 中（补登记一处即消 3 格，见 #8） |
| 7 | `check_doc_dup.py`（剩余红面） | `check_underscore_ignore.py` 重复登记 558/559 + 断头孤行 833 | README 合并产物（重复块为工作树新增，非被删文件） | 低（`--fix` 机械去重 + 孤行人工并入） |
| 8 | G1 缺执行面（面，非格） | `pack_exe_to_md.py` + `blackbox/e2e_web_agent_p1.py`（CI/电池/登记三面皆无） | 基线即在；#6/#9/#23 同源根 | 中 |
| 9 | `check_battery_count_doc.py` | FATAL：`run_guards --list` rc=1（缺面清单=8 之两件） | 任务卡/前会话预判 ③（X4 族） | 中（与 #8 同源） |
| 10 | `check_selftest_inventory_doc.py` | X4 自述失联 3 处：`check_battery_count_doc` / `moon_env_probe` / `check_unit_number_unique`（均族计数自述与 `--selftest` 红互锁） | 任务卡/前会话预判 ③ | 中（与 #9/#5/#11 同源） |
| 11 | `check_unit_number_unique.py`（+`--selftest` 11 格） | 报告单元撞号 | 任务卡/前会话预判 ③ | 低 |
| 12 | `check_selftest_hermetic.py` | selftest 不 hermetic（真仓读写未移 temp） | 尾部格，基线不可核（日志截断） | 低 |
| 13 | `check_dist_snapshot.py` | moonc 世代 bundle 108k 行 vs 快照 83k 行 | 尾部格，基线不可核；发布流程刷新快照即消 | 低 |
| 14 | `fist_gate.py` | BUG-388 本机 `moon fmt --check` 不可测 ⇒ DEGRADED 诊断口径 | 工具链缺陷，非本仓代码 | 低（待上游） |
| 15 | `check_bug_ledger_scope.py` | 644 条目 / 未覆盖 26 | 尾部格，基线不可核 | 低 |
| 16 | `check_script_single_copy.py` | 1 份文件多副本（212 份 .py 中） | 尾部格，基线不可核 | 低 |
| 17 | `check_selftest_call_face.py` | CALLFACE=red（调用面未接自检） | 尾部格，基线不可核 | 低 |

> 计数核对：①23 格 + ③14 格（#1-2、#4-7、#9-17 中属电池格者）= 37 = battery3 FAIL 总数；#3（P2 面）与 ①-18 同格、#6/#7 与 ①-20/①-21 同格，③ 表按「格/面」双粒度列出不重复计数。

## 4. 缺口与风险

1. **基线日志截断**（§3① 尾注）：T0r157 基线读数尾部 ~54 格缺失，相关格基线态不可核，已按 ③ 归并不冒充 ①。若需精确对账，建议 human_steward 侧补一份完整基线日志。
2. **本报告自身的载荷面效应**：`fist-mbt/reports/` 未被 `.gitignore` 覆盖（现状整体未跟踪）⇒ 本报告文件本身会进 `check_publish_payload` 的 P1 未跟踪件清单（与 docs/、fist-mbt/plans/ 的存量海量 P1 同族，**不改变该格红态**）。正文已按凭据形状正则自检（`ghp_`+16 位 / `github_pat_` / `sk-`+16 位 / Bearer 等），0 命中，不触发 P2。
3. **submit 的 deliverable 可能被静默丢弃**：T0r160 曾实证某池 server 的 submit 工具面只收 task_id/namespace/agent，deliverable 静默丢弃。本次按任务卡片段原样提交（含 deliverable）；若回执证实被丢弃，交付摘要以本报告路径为唯一收口，需 human_steward 侧知悉。
4. **环境性读数**：battery3 期间本机负载中等（node 12 / python 2 / CPU ~51%），无 TIMEOUT、无 rc=4 尺子坏档；`fist_gate` 的 DEGRADED 为 BUG-388 工具链口径（正确读数，非本轮异常）。
5. **红线自检**：本会话未做任何 git 提交；未放宽任何上限常量（未触碰 `CONTRACT_GAP_CEILING` 类常量与 run_guards 期望值）；本地运行态（db/缓存/日志/apikey）未写入本报告或任何跟踪面文件；③ 类仅列清单未修。

## 5. 来源（证据文件）

| 证据 | 路径 | 用途 |
|---|---|---|
| battery3 读数（本会话全量复跑） | `.fist-mbt/tmp/guards-battery3.out` | 验收面：37 FAIL 逐格定性、被删名 0 命中 |
| battery2 读数（前会话） | `.fist-mbt/tmp/guards-battery2.out` | diff 对照面：39 FAIL |
| T0r157 基线读数（截断，前 136/190 格） | `.fist-mbt/tmp_baseline_guards.log` | ① 判据面：基线红面 |
| T0r161 交付报告（删除清单 10 文件+1 闸+1 进程） | `fist-mbt/reports/2026-11-26-t0r161-public-exposure-removal-report.md` | ② 删除面真源 |
| 前会话全程日志（② 修复过程与预判） | `.fist-mbt/tmp/worker-logs/T0r165.log` | ② 修复面前半段证据 |
| 原始任务卡 | `.fist-mbt/tmp/worker-prompts/T0r165.md` | 任务定义与 submit 片段 |

**结论（供验收）**：② 类回归（T0r161 删除残指）已全部修复并实测清零（§3② 证据表，battery3 FAIL 行 11 被删名 0 命中、INDEX/DOCUP 两格直接跑不点名任何被删文件、三面清零）；37 FAIL 逐格归类为 ①23 + ③14（§3 表）；③ 清单交 human_steward 定优先级，其中最高优先为 P2 凭据形状（③-3）与 test_plan_guards 加重（③-1）。
