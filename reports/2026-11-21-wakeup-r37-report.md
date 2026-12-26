# 2026-11-21 唤醒巡检 R37 报告 — 纯同形轻轮零改码（quotepath 取证补直证 + 接线半十轮复核 + T0r12 闭环）

- 轮次：R37（Windows 计划任务 FIST-Mbt-ExploreWatchdog 唤醒，findings-only 非阻塞巡检）
- 前序：[R36 报告](2026-11-21-wakeup-r36-report.md)（纯同形轻轮零改码 + 计数口径订正 + T0r11 闭环）
- 模式：fist-commander；本轮**未改任何跟踪面代码**（零改码轻轮，原因见 §四）
- 本轮特点：连续第二轮纯同形且无他方新 HEAD ⇒ 三尺跳过；同形判定补齐 R36 转引两格的 mtime 直证（`core.quotepath=false` 直读），接线半第十轮复核

## 一、结果摘要

| # | 事项 | 结论 |
|---|---|---|
| 1 | 并发 WIP | 与 R36 快照**同形、零新落盘**：M 39 文件清单逐项一致；未跟踪 7 项集合未变且逐项 stat 与 R36 读数一致（tnr-ascend round3 报告 08:26:23 / round2 报告 11-20 22:42:08 / .trae-html-share-packages 11-20 17:02:23 / `_moonbit_兼容性反馈.txt` 11-19 08:15:44 / website 11-20 16:59:48 / tool_cov 两测试 02:40:03·22:59:10）——树面自 R35 收链 08:34:06 后零新写入，全程避让零接触 |
| 2 | HEAD | `d74c1b8a1` 未动（R36 报告提交本体）——**无他方新提交** ⇒ 三尺按 R30 口径跳过（R36 起连续第二轮） |
| 3 | BUG-636 接线半 | **仍未认领**（`grep _tool_registry scripts/check_tool_coverage.py` 计数 0，extract_tools 仍直读 server.mbt）——跨 R28→R37 **十轮**未动 |
| 4 | 新鲜度探针 | 第七轮复用成立：`_build/js/debug/build/cmd/cli/cli.js` 03:33:54 > 最新源 02:40:03 ⇒ **产物新鲜，零 autobuild**（T0r12 链 12 秒旁证） |
| 5 | 取证口径补直证 | R36 对 `_moonbit_兼容性反馈.txt` 与 round2 报告两格沿用 R35 转引；本轮以 `git -c core.quotepath=false status` 直读补齐两格 mtime 直证（执行坑见 §3.1） |
| 6 | watchdog 日志面 | 30 分钟节奏正常（当日 12 份，03:30→10:04，09:19/10:04 两发轻微抖动无碍）；R34 记过的显示层伪影仍在，维持待修复轮不动 |
| 7 | **并发 git 操作窗口** | `.git/index.lock` 10:21:52 起被持 + **5 个 git.exe 进程活跃** ⇒ 本轮 scoped 提交首跑两次超时（120s/300s），改后台有界等待-重试（§3.4）——**树面零新写入 ≠ 无并发操作**：同形判定（写面）与活跃度（git 面）是两个正交面 |
| 8 | FIST 闭环 | **T0r12 六步首发即全绿**（链脚本复用 r36 模板，12 秒，§五） |

## 二、并发 WIP 与提交面

- HEAD 自 R36 报告提交 `d74c1b8a1` 后**零推进**——本轮巡检窗口内无任何新提交（f094/EP-03 线与 tnr-ascend 线均无新跟踪面动作）。
- M 面 39 文件与 R36 完全一致；定点 mtime 复核（run_guards.py 11-20 21:44:55 / wt_tools.mbt 11-20 20:36:06 / server.mbt 11-20 20:36:06 / tool_cov_query_tools_test.mbt 11-21 02:40:03 / tool_cov_wt_async_test.mbt 11-20 22:59:10 / cli.js 11-21 03:33:54）——**跟踪面自 02:40 后无新写入**，同形判定成立（R31 §3.3 口径 + R36 §3.1 扩展口径：git status 快照比对 + 未跟踪面逐项 stat）。
- 本轮落盘面仅三处：本报告（唯一提交物）+ `memory/2026-11-21.md` 追加 R37 段（本地留置不入库）+ `temp/fist_r37_chain.sh` / `temp/fist_r37_chain.log`（temp 面不提交）。

## 三、本轮查明细

### 3.1 quotepath 取证坑：非 ASCII 未跟踪面直读的执行细节（R36 §3.1 口径补充）

- R36 §3.1 立「未跟踪面逐项 stat、不手工点数」口径，但其两格（`_moonbit_兼容性反馈.txt` / round2 报告）仍沿用 R35 转引读数。本轮实跑逐项 stat 循环时暴露一个**静默漏项坑**：git 默认对非 ASCII 路径输出**八进制转义 + 引号包裹**（`"_moonbit_\345\205\274…"`），循环里 `tr -d '"'` 只剥引号、octal 序列仍在 ⇒ `stat` 对失配路径报错且被 `2>/dev/null` 吞掉 ⇒ 该项**无声缺席**，7 项看起来只有 6 项。
- 修法（本轮已按此执行）：未跟踪面清单改用 `git -c core.quotepath=false status --short` 直读 UTF-8 名，再逐项 stat——两格直证补齐：`_moonbit_兼容性反馈.txt` 11-19 08:15:44 / round2 报告 11-20 22:42:08，均与 R35/R36 转引读数一致，集合与 mtime 结论不受影响。
- 教训同族（BUG-514「自述滞后于现状」+ 判据「静默吞错」族）：转义层在证据链中间时，`2>/dev/null` 会把「证据缺失」伪装成「证据成立」。下轮起未跟踪面统一走 quotepath=false 直读（已写进当日日志与 §七建议）。

### 3.2 BUG-636 接线半复核（十轮零进展）

- `scripts/check_tool_coverage.py` 全文 `grep _tool_registry` **计数 0**，extract_tools 仍直读 server.mbt——接线半（extract_tools 委托 `_tool_registry` 真源 + `consumers()` 收口）维持无人认领，与 R28~R36 九轮结论一致。
- 处置维持 R29~R36 口径：**WIP 收口后按 r315 规格委派中任务**（接线落地须同批处理 7 盲区工具 known-red，BUG-455 先例；账面按 170 口径重算并修正「165 口径」引用面；落账 ≥649 新号）；规格锚点（run_guards.py / server.mbt 等）全在他方 WIP 修改面，本轮不认领。

### 3.4 并发 git 操作窗口（本轮新观察，同族判例-11）

- 本轮收尾阶段（10:12 起）连续出现三类超时：纯读命令 60s 超时一次（读链日志，非 git 面，疑重 I/O 抖动）、`commit_scoped.sh` 120s 超时、`git log` 只读 30s 超时——逐层隔离定位：shell 本身活着（`echo alive` 即回），`glob .git/index.lock` 命中 ⇒ **git 全家卡死源于 `.git/index.lock` 被持**。
- 取证：锁 mtime **10:21:52** + `tasklist` **5 个 git.exe 进程活跃** ⇒ 是他方（f094/收口方）**进行中的大批量 git 操作**（很可能是 39 M 文件 WIP 的收口提交），不是僵锁 ⇒ **不删锁**（删他方在飞操作的锁=亲手制造并发索引事故，同族判例-11）。
- 处置：后台有界等待-重试（每 15 秒探锁、上限 20 分钟，锁释放即自动跑 `commit_scoped.sh` 单文件提交）；不改其他任何面。
- **对巡检口径的修正**：R31 §3.3 起「同形判定」只看写面（git status 快照 + mtime），本轮证明**写面安静 ≠ 无并发操作**——git 活跃面（锁 + 进程）是第三条正交证据线。下轮起若遇 git 只读命令超时，先 `glob .git/index.lock` 定性，再决定等待还是绕行（走文件工具取证，不盲删不盲重试）。

### 3.5 跳过项与归属（沿用前轮口径，零动作）

| 事项 | 处置 | 依据 |
|---|---|---|
| 三尺复跑 | **跳过** | R30 口径：纯同形且无新 HEAD 可跳过；R34 §八.4 触发条件（见他方新 HEAD）本轮不成立（R36 起连续第二轮） |
| 清 `.git/index.lock` | **不做** | 锁活跃（mtime 10:21:52 + 5 git.exe）＝他方在飞操作，删除=并发索引事故（§3.4）；等待-重试由后台任务承担 |
| EP-03b 运行面验证 | 不验 | r27 L1 死链未修，验证需拉起 watcher 进程（巡检轮不起常驻进程）；归 EP-03 收口方（台账取证法不变） |
| watchdog 日志面显示伪影 | 不修 | R34 §3.3 口径：巡检基础设施，归修复轮/上游 |
| `website/` / `.trae-html-share-packages/` / `_moonbit_兼容性反馈.txt` / tnr-ascend 两报告 | 零接触 | 非本轮建立、归属不明（R34/R35/R36 同款），巡检轮只记录不处置 |
| f094 WIP 全部文件 | 零接触 | 他方活跃 WIP（活跃 ≠ 收口，收口以提交为准） |

## 四、本轮不改码边界（任务分配记录）

| 事项 | 处置 | 不动手原因 |
|---|---|---|
| BUG-636 接线半 | 留 WIP 收口轮按 r315 规格委派中任务 | 规格锚点全在他方 WIP 修改面；接线落地须同批 7 盲区工具 known-red（BUG-455 先例）——R29~R36 八轮同款回避，本轮续 |
| BUG-636 落账（≥649 新号） | 不落，findings 固化本报告 | 账本/计数面改动须同批 gen_plugins.py 重投影，plugins/** 在他方 WIP 内（R26~R36 连续十一轮回避口径） |
| Round C 队列 | 不执行 | r385 已逐项实证全消（BUG-527 治本被 11-02 追记3 A/B 裁决否决、BUG-530 已 FIXED、check_usage_tool_count 已注册），勿重核勿重跑 |
| f094 WIP / 未跟踪面 / watchdog 伪影 | 零接触/不修 | 见 §3.3 归属表 |

## 五、FIST 闭环记账（T0r12，首发即全绿）

- ns=`wakeup-patrol`，agent=`commander-atomcode`；task_id=**T0r12**。
- 六步 rc：publish=0 / acl=0 / claim=0 / execute=0 / submit=0 / verify=0——**首发即绿，零补跑**；12 秒跑完（10:11:12→10:11:24，较 R36 的 18 秒快 6 秒，远低于 autobuild 阈，新鲜度探针不受影响）。
- 任务终态「已完成」（verify 步回执实测，completed_by=commander-atomcode）；链日志 `temp/fist_r37_chain.log`（含完整回执）。
- 工程面复用成立第九次：链脚本 `temp/fist_r37_chain.sh` 直接复用 r36 模板，TID 提取继续复用 `temp/fist_r28_tid.py`（r318 稳健口径、argv 参数化、notice 行免疫）。

## 六、遗留风险

1. **BUG-636 接线半无人认领**（中危，CI 门禁盲区，跨 R28→R37 十轮未动）：处置与 R36 §六.1 相同，不重复展开。
2. **f094 WIP 未收口**（39 M + 7 未跟踪，R35 记录的 08:19 恢复活跃后连续两轮窗口零新提交）：本轮报告单文件 scoped 提交避让；当日日志按惯例留本地不提交。
3. **EP-03b 配置已落但运行面未证**（低危待证，R35 §六.3 延续）：interval 触发依赖 watcher 进程真启动（r27 L1 死链未修），收口方需按台账取证法验证；不证则「实弹接线」停在配置层。

## 七、后续建议

1. **WIP 收口轮次序**维持 R36 §七.1（上溯 R29 §八.1）：三红同批（EP-03 域）→ gen_plugins.py 重投影 → 委派 BUG-636 接线中任务（子代理执行 + 指挥官终审：`--selftest` + 本体 170 口径新期望 + `_tool_registry --selftest` 收口格 + `check_battery_count_doc` + 全量 `moon test --target js`）；落账 ≥649 新号并修正「165 口径」引用面。
2. 唤醒轮维持：publish 成功绝不重发、链模板直接复用（含 r28_tid.py）、新鲜度探针参照 = `_build/js/debug/build/cmd/cli/cli.js`、同形判定 = git status 快照比对 + 未跟踪面逐项 stat——**本轮起未跟踪面统一 `git -c core.quotepath=false` 直读**（§3.1 坑位修法）。
3. **三尺复跑条件不变**：见他方新 HEAD ⇒ 恢复复跑（R34 §八.4 口径）；纯同形且无新 HEAD ⇒ 跳过（R30 口径，本轮执行）。EP-03b 收口后再补「间隔触发台账取证」一格。
4. 树面收口后（WIP 提交为准）：恢复三尺 + R29 §八.2 候选判据换面轮巡（check_ci_step_position 解禁）。
