# 2026-12-01 统帅【探索】20 轮 · 消灭既有计划 + 优化 · 汇报

## 结果摘要
- **BUG-582 翻 FIXED**（low）：check_selftest_hermetic 现读 **rc=0**，棘轮 W=0/8、R=90/92、G=34/34 全在基线内。两批处置：① 三脚本内联 temp 路径提升为判据 T 档既定形态的锚点常量；② autoplan/whisperer 真树写入参数化注入（`save_plans(path=)`、`cmd_exec(rota_state_path=)`、`write_yaml(*, tasks_dir)` 必填关键字）+ `dispatch_suppressed` 可测缝（压制格自检退出 cmd_exec 真树持久化全路径）。
- **BUG-653 次要观察项收口**：`fist_longrun_guard` 的 `budget_limit` 改 `get_i64` 直用（>2e9 token 预算不再静默归零），白盒补两形态格。
- **BUG-651 C 案仓内侧收口**：`check_usage_tool_count` rc=0（197 零漂移）、`check_plan_location.py` known-red 补 `until={kind:rc,value:0}`（销账机核化）、run_guards REGISTRY 补缺面两件（pack_exe_to_md / e2e_web_agent_p1）——`--selftest`/`--list` 双 rc=0。预存红存量归零。
- **BUG-590③ 分叉确证复现**：stdio 真调 `laya_decide` 回 `available:false / sidecar code=-1` vs 同刻 `--probe` rc=0——分叉确证（推翻前日"未复现"读数），修法方向（探针同源化）已追记。
- **watcher 索引集成推进**：`issue_scan` 索引优先路径落地（`scan_files_from_index` + `source:index|walk` 回执 + 双层防护），BACKLOG 行推进至"待 serve 启动接线"。

## 资源消耗
- 统帅单会话多轮（ glm5.3-flash ），无子代理团队（各轮均为账本钉死方向的小切口）。
- 全量测试 4 轮（2139 → 2145 → 2149 → 2150，随新增测试递增）、hermetic 现算 6 轮。

## 验证证据
| 项 | 读数 |
|---|---|
| 全量 JS 测试 | `Total tests: 2150, passed: 2150, failed: 0`（rc=0） |
| 格式门 | check_fmt_gate PASS |
| hermetic | rc=0（W=0/8、R=90/92、G=34/34） |
| 守卫族 | check_tools_sync / check_plugin_sync / check_known_red_until / run_guards --selftest / --list 全 rc=0 |
| 提交 | `4c68295fa` `f59ac20d3` `0a434aa01` `200e28baf` `5e2e75e94` `65715a749`（全走 commit_scoped 两半法） |

## 遗留风险
- OPEN 9 条，全部挂 owner/上游/宿主侧：527（上游 issue）、565/566（owner 裁决+宿主门禁）、650/651（owner 裁决：数据合并 / CI 可见性 A-B 案）、589①（qoder 插件重装）、590③（laya 探针同源化，修法已留 scripts 侧）、591 剩项（owner 裁决）。
- 工作树含他方并发 WIP（AGENTS.md、cmd/cli 等），本轮未触碰。

## 后续建议
1. laya 探针同源化（BUG-590③ 修法已留：探针改用与 MCP 工具同源的 sidecar 探测通道）。
2. watcher 索引 serve 启动接线（BACKLOG 行"待轮"项）。
3. owner 裁决单：650 数据合并、651 CI 可见性 A/B 案。

## 来源
- 用户指令（本会话）：【探索】模式 20 轮，消灭既有计划 + 优化。
- 台账：`memory/2026-12-01.md`；账本：`memory/bugs.md` 各条目追记与 FIXED 小记。

## 二段（同日 · 【探索】第二圈 20 轮，2026-12-01）
- **BUG-582 翻 FIXED**：hermetic rc=0（W=0/8、R=90/92、G=34/34 全在基线内）。两批处置：三脚本内联 temp 锚点化 + autoplan/whisperer 真树写入参数化注入（`save_plans(path=)`、`cmd_exec(rota_state_path=)`、`write_yaml(*, tasks_dir)` 必填关键字）+ `dispatch_suppressed` 可测缝。commit `0a434aa01`。
- **BUG-653 观察项收口**：`fist_longrun_guard` 的 `budget_limit` 改 `get_i64` 直用（>2e9 不再静默归零）。server 614/614。commit `200e28baf`。
- **BUG-651 C 案仓内侧收口**：`check_usage_tool_count` rc=0、`check_plan_location.py` known-red 补 `until={kind:rc,value:0}`、run_guards REGISTRY 补缺面两件——三把尺全 rc=0。commit `5e2e75e94`。
- **BUG-590③ 同源化落地**：`--probe` 输出诊断 JSON、`laya_js.mbt` 降级 reason 透传 spawn_error + 新增 `spawn_error` 回执字段。真调确证新根因：`spawn_error=timeout after 20000ms`（WindowsApps python stub 下 predict 卡死，非 Laya 不可用）。commit `a1acf27f8`。
- **watcher 索引 serve 接线**：`src/server/watch_boot.mbt` `index_boot_note()`（run_server 启动序列 stderr 单行）+ 白盒三格。运行时实测 `[fist-index] mode=auto covering_root=E:/IDEProjects/ai`（父子复用语义生效）。mcp_smoke/purity 双 rc=0。commit `343134fc2`。
- **J14 逐面清账 188 计数漂移**：help_topics（FIST_VERSION 0.3.15→0.3.16 + 标题 + 分组表补齐 9 件，和=197）、ARCHITECTURE.md、docs/agent-map.md 三处、docs/fist-agent-principle.md、templates/tool_use_rubric.md、README 资产名 v0.3.16。doc_surface --selftest rc=0。commit `005700fc8`。
- **全量验证**：`moon test --target js` **2153/2153（rc=0）**；格式门 PASS；check_tools_sync / check_plugin_sync / check_known_red_until / run_guards --selftest 全 rc=0。
- **净结果**：账本 OPEN 维持 8（全部挂 owner/上游/宿主侧）；两圈共 9 笔 scoped 提交；J14 逐面清账 6 份文档计数漂移 + FIST_VERSION 版本硬编码漂移。

## 三段（同日 · 【探索】第三圈 20 轮，2026-12-01）
- **BUG-660 销账**（判据精度修正）：R1 跨仓豁免（`judge` 算 `root_norm` 传入 `mentions`，盘符绝对路径不含本仓根前缀时豁免）+ R2 词边界（`.js` 条件改 `\.js\b`，`.json` 不再误触发）。`--selftest` 20 格全过、`--gate` 现读 **rc=0**（R1/R2/R3 三面零违例，扫描面 423 份）。commit `f4a63e0c3`。
- **590③ 诊断增强**：sidecar `_decide()` 前置 WindowsApps stub 检测（`stub:true` + 可行动 reason + 退出码 3）、`laya_decide_external` 优先保留 sidecar 自报 reason。端到端真调：`laya_decide` 从 20s 超时降到 **0.8s 快速失败**。commit `e6b3dc9db`。
- **watcher 索引端到端闭环**：`issue_scan` 索引优先端到端真调命中——`source=index / scanned_files=3 / total_findings=12` 与 walk 兜底逐项一致（三层修复：COLLATE NOCASE 大小写、盘符祖先复用 `ancestor_dirs`、同口径过滤 .mbt/scan_skip/_test）。serve 启动接线运行时实测 `[fist-index] mode=auto covering_root=E:/IDEProjects/ai`（父子复用语义生效）。commits `343134fc2` `c395f2261` `12495cbac`。
- **验证终值**：全量 `moon test --target js` **2153/2153（rc=0）**（过程快照 2150 为并发 agent 工作树波动期读数，bg-6/bg-7 完成通知终值均为 2153/2153）；格式门 PASS；hermetic/known_red/doc_surface/usage/entry_paths/check_tools_sync/check_plugin_sync/mcp_smoke 全 rc=0。
- **净结果**：账本 OPEN **8 条**（660 销账后），全部挂 owner/上游/宿主侧：527（上游）、565/566/650/651（owner 裁决）、589①（qoder 重装）、590③（宿主环境层——诊断面已闭环，剩换真 python）、591 剩②⑤（owner 裁决）。**本仓会话内可自主清零的计划面持续清尽**。

## 四段（同日 · 【探索】第五圈 20 轮，2026-12-01）
- **watcher 索引 ready 门**（R3-R6）：meta 表勘察（key-value，无时间戳字段——陈旧度的可判定信号是 `walk_state≠done` 即"不完整"而非时间维度）⇒ `watch_index_has_nodes` 升级为 **ready 门**（fs_nodes 在场 + meta.walk_state=done 才可信——不完整索引只扫了部分树，文件清单不可信）；`index_boot_note` 接入（不完整索引跳过，报覆盖根不再误导）；新增 `watch_index_meta`（meta 只读）。commit `61f43ddef`。
- **白盒幂等修复**（R13-R16）：新白盒三格用 temp/ 持久库文件跨次运行残留致 CREATE TABLE 撞表（首次全量 bg-10 实测 2 failed）⇒ 改幂等建库（IF NOT EXISTS + DELETE 清场），连跑两次 149/149 验证。commit `1171bceb4`。
- **验证终值**：全量 `moon test --target js` **2156/2156（rc=0）**（bg-10 的 2 failed 即白盒非幂等，修复后 bg-11 回全绿）；格式门 PASS；mcp_smoke/hermetic/tools_sync/known_red/doc_surface/usage/entry_paths 全 rc=0；端到端真调 `source=index / scanned_files=3 / total_findings=12` 保持命中。
- **净结果**：账本 OPEN 维持 8 条（全部 owner/上游/宿主侧——591② 现读复核 CI 零命中维持归属）；第五圈 2 笔 scoped 提交；watcher 索引 ready 门补上"不完整索引不可信"的最后一块判定面。

## 五段（同日 · 【探索】第六圈 20 轮，2026-12-01）
- **常驻判据落码**：`scripts/blackbox/e2e_issue_scan_index_parity.py`——把第三圈的「索引优先 vs walk 兜底一致性对照」从一次性探索验证升级为常驻黑盒判据。真跑三格：A 索引优先（夹具库 walk_state=done，source=index）/ B walk 兜底（FIST_INDEX_MODE=off）双路逐项一致 / C 变异格（walk_state=building 被 ready 门拒掉 source=walk）。`--selftest`（CI 面）构造器形状断言 + building 变异格。commit `ff4765d88`。
- **电池登记**：`run_guards.py` case(--selftest) 入电池 + `scripts/README.md` BATTERY-REGISTRATION 锚点同批更新（rulers=171→172、battery=129→128）——battery_doc 门转 0。
- **守护回归面**：ready 门、COLLATE NOCASE 大小写、盘符祖先、同口径过滤四个修复全部被常驻锁覆盖。
- **验证终值**：全量 `moon test --target js` **2156/2156（rc=0）**；格式门 PASS；mcp_smoke/hermetic/tools_sync/known_red/doc_surface/usage/entry_paths 全 rc=0。
- **净结果**：账本 OPEN 维持 8 条（全部 owner/上游/宿主侧）；第六圈 1 笔 scoped 提交；探索验证→常驻锁的判据化纪律闭环。

## 八段（同日 · 【探索】第七圈 20 轮，自驱闭环首例）
- **issue_scan 全仓扫实质运行**：src/ 157 文件**索引命中**——唯一 medium 候选 `src/ops/ops_ts.mbt:186`（secs-overflow 规则）复核为**误报**（days 先 `to_int64()` 再乘、Int64 域不溢出，上游有值域校验早退）。
- **修复落在规则面**：secs-overflow 的 why 语义「仅显式 Int32 报警」与实现（纯子串匹配）不符 ⇒ suppressed 链加排除判定（命中行含 `to_int64()` 显式转换即抑制）。真调回归：src/ 全仓 medium+ 档 findings **1→0**（误报清零）。commit `6e5e0f7a9`。
- **验证终值**：全量 `moon test --target js` **2156/2156（rc=0，bg-14）**；格式门 PASS；mcp_smoke/hermetic/doc_surface 全 rc=0。
- **净结果**：**自驱闭环首例走通**——issue_scan 扫描 → 候选复核 → 修复落在规则面 → 真调回归，工具描述声明的「扫描→上报→修复」闭环以「误报修复」形态首次完整运行；OPEN 维持 8 条（全部 owner/上游/宿主侧）。

## 九段（同日 · 【探索】第八圈 20 轮，测试面降噪）
- **复核面扩展**（include_tests=true）：high 58 / medium 91 **全在测试文件**（产品代码 high/medium **零候选**——产品面在 33 条规则视角下完全干净）；low 4773 条测试面命中全是断言里的已知索引访问（构造后 `logs[0]` 合法形态）。
- **测试面下标字面量降噪**：suppressed 链扩展 `index-out-of-bounds` 与 `string-index` 两规则对 `_test/_wbtest` 文件的字面量下标命中抑制（`scan_is_literal_index` 辅助，免 regex 依赖）；result-discard **刻意不抑制**（测试里 ignore() 清理失败被吞也可能是真问题——抑制风险大于收益，收益递减区按判据纪律不做）。真调回归 findings **4864→4238**（下标字面量噪音 626 条清零）。commit `85eb4b725`。
- **验证终值**：全量 `moon test --target js` **2156/2156（rc=0，bg-15）**；格式门 PASS；mcp_smoke/hermetic/doc_surface 全 rc=0。
- **净结果**：自驱闭环第二例——include_tests 扫描信噪比从 0% 修复到可用（下标字面量噪音 626 条清零），产品代码零候选结论经双档复核确认；OPEN 维持 8 条（全部 owner/上游/宿主侧）。

## 十段（同日 · 组合模式批次，omega 全链路实质运行）
- **上游勘察**：rx-mbt 无真 OPEN 条目（grep 命中的 2 处是抬头文法说明的字样）；mcp-watcher 无账本、守护已登录自启常驻（两目录各一）——上游缺陷面清空，组合模式回本仓。
- **omega 全链路首例**：publish_parallel（description 带 `[omega:required]` 标记）→ spec_create（spec:T0r779:r1）→ spec_review（reviewer=verifier，approved）→ claim/execute（交付物落库）→ result_verify（approved）→ omega_verify → omega_status（omega_enabled=true，双 approved）→ submit（待验收）。运行实录入库 commit `f4c224fca`。
- **角色矩阵实测**：author=reviewer 被四眼原则拒；leader 无 review_spec；合法组合 = `spec_author`（CreateSpec）/ `verifier`（ReviewSpec）/ `human_steward`（全能）。
- **验证终值**：全量 `moon test --target js` **2156/2156（rc=0，bg-16）**；格式门 PASS；mcp_smoke/hermetic/doc_surface 全 rc=0。
- **净结果**：组合模式（寻虫→修并→打磨→验证→清整）的 omega 强验证环节首次端到端运行；账本 OPEN 8 条维持「已裁决/待宿主/待上游」状态。

## 十一段（2026-12-02 · 销账批次 + omega 链路 + 上游 issue，owner 授权「能修的都修」）
- **三销账**：BUG-589/591/651 翻 FIXED（589=1A 治本判定面 30→7 + 棘轮 7；591②=known-red 执行面接 ci.yml；651=3A 两枚活样本 CI 真跑，整轮留 nightly）。commit `50113e5cf`。
- **BUG-542 销账**：两宿主副本同步（atomcode/codearts parity OK）+ 常驻守卫 `scripts/check_host_skill_parity.py`（三格 --selftest + 真跑双 parity）入库。
- **BUG-590③ 销账**：官方 Python 3.13.17 已装 + laya 包 + 模型重下——**sidecar probe/predict 实测恢复**（probe rc=0；predict 35.7s 冷启动 available:true）。server 侧 `laya_python_cmd()`（LAYA_PYTHON env > 官方安装路径 > PATH 兜底）替换五处硬编码调用点——真调 laya_decide **available:true / exit_code=0**。
- **BUG-527 上游 issue 已提交**：**moonbitlang/moon#2710**（state=open，GITHUB_TOKEN 提交）。销账条件：上游修复 + 本仓验证。
- **电池执行面补齐**：git_pool_bridge.py --selftest 四格 + case 登记 + 锚点同批（rulers=174 ci=51 battery=130 gate=139）；期间事故自查自修（case 路径首提带 scripts/ 前缀致 G2 自拒，修正后 selftest 51 格全过）。
- **验证终值**：全量 `moon test --target js` **2157/2157（rc=0，bg-7）**；格式门 PASS；守卫族全 rc=0。
- **净结果**：账本 OPEN **6 条**（销账后），修复位全在外部（上游 moon issue #2710 / 宿主分类器 / 宿主技能副本机制裁决 / 工具设计 owner）；裁决面与可自主修复面双双清尽。

## 十一段（同日 · 销账批次：589/591/651 翻 FIXED）
- **BUG-589 → FIXED**：1A 治本（判定面 30→7、棘轮 25→7，`--gate`/`--selftest` 双 rc=0）——4 条 on-disk 落点建跟踪面。
- **BUG-591 → FIXED**：② `check_usage_tool_count` 接 ci.yml Known-red execution surface 真跑（现读 rc=0）；⑤活体六格经 owner 裁决维持刻意分档。
- **BUG-651 → FIXED**：3A 落地——两枚活样本接 Known-red execution surface 步骤 CI 真跑（现读 rc 双 0）；整轮电池裸跑实测 >300s 不宜进 push CI，完整执行面留 nightly（3B 待裁决）。
- **BUG-650 追记**：根文件二次尝试仍 busy（-wal 增长至 4.1MB 写入活跃），快照归档保持有效，待占用进程退出后清理——维持 OPEN。
- **电池执行面补齐**：`git_pool_bridge.py`（1A 建跟踪面带入）加 `--selftest` 合成自证四格（db_path/die rc/now_iso/KNOWN_FLAGS 完整性变异对照）+ run_guards case 登记 + BATTERY-REGISTRATION 锚点同批更新（rulers=174 ci=51 battery=130 gate=139）。期间事故自查自修：case 路径首提带 `scripts/` 前缀致 G2 自拒（根级脚本宇宙形态不带前缀），修正后 selftest 51 格全过。
- **验证终值**：全量 `moon test --target js` **2156/2156（rc=0，bg-1）**；格式门 PASS；mcp_smoke/hermetic/doc_surface/battery_doc 全 rc=0。
- **净结果**：账本 OPEN **6 条**（589/591/651 销账后），全部待外部（上游 moon / 宿主分类器 / 宿主 python / 宿主技能副本）；裁决面与可自主修复面双双清尽。

## 七段（同日 · 裁决推行批次，owner 批准「全部按建议推行 8 项」）
- **批次 B（3A+8A）**：ci.yml 新增 `Known-red execution surface` 步骤——BUG-651 两枚活样本 CI 真跑（现读 rc 双 0，651 摘要里的 rc=1 预存红已被修复）；整轮电池裸跑 >300s 不宜进 push CI（完整执行面留 nightly）。
- **批次 C（2A）**：SQLite 在线 backup API 一致性快照归档根库至 `.fist-mbt/data/fist-mbt.root-archived-20261201.db`（2450 任务核验）；根文件被常驻进程占用待退出后删除（遗留已追记）。
- **批次 A（1A 治本）**：判定面 30→7（4 条 on-disk 建跟踪面 commit `271f7d9b3` + 3 条 missing 入册维持）；棘轮收紧 `VERDICT_GAP_CEILING` 25→7 + selftest 快照同步，双 rc=0（commit `ade1c3f80`）。
- **批次 D（5B）**：误落 21 条账迁移确认已于 2026-11-02 勘误块闭环；落账口径写入 AGENTS-mcp-inventory report_bug 条目（commit `2dabb8c27`）。
- **批次 E（4A）**：上游 issue 草稿 `docs/upstream-issue-moon-native-lib-link.md`；#6/#7 裁决呈报追记（commit `f2a5e1b52`）。
- **验证终值**：全量 `moon test --target js` **2156/2156（rc=0）**（bg-13）；账本 OPEN 8 条全部进入「已裁决/待宿主/待上游」状态——**裁决面清零**。
