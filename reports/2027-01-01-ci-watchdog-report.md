# 2027-01-01 CI 三臂连红收口 + watchdog 巡检工具化报告

> 金条五沉淀（memory/2027-01-01.md 同步）· 指挥官亲做 · owner 10 轮自主决策授权

## 结果摘要

**CI 三臂连红收口**（run 1149 起 15 连红 → 逐层揭盖修复 8 笔提交）：
- js-ubuntu：R119 读数守卫 → Format check → Test (js) 诊断格 → Slave-task-list guard → Badge → Test-count guard，六层 fail-fast 遮挡逐层揭盖。
- js-windows：206 三元组声明失配（README_EN.md:106 199→206、server.mbt:1 200→206）。
- native：rx-mbt 0.5.2 POSIX 桩修复（watch_native_stubs.c 平台守卫），验证面 = FIST-Mbt CI native 臂。

**watchdog 巡检工具化 + 弹窗修复**（#12/#13）：
- 根因：watchdog 巡检连续 497 发逐字复读「池面清洁」，却漏扫 autoplan.db（3 条待验收单无人认领）——prompt 写死已收口编号并让 LLM 手搓读取。
- #12：butler_patrol.py 新增 `--watchdog` 确定性读数面（扫全部池库 + bugs OPEN），AtomCode 调度 prompt 改调本档。
- #13：watchdog OS 任务直接跑控制台程序弹 conhost 黑窗 → 换 `powershell -WindowStyle Hidden` 包装（本仓既有先例）。

## 资源消耗

- CI run 触发 ×8（1151~1158）、日志拉取 ×8、本地判据验证 ×12。
- schedule history/list/edit ×4、OS 任务 Action 核实 ×3。
- 提交 ×8（366dc7ad6 / 1d80539a0 / 7e9a4235b / a474a39a8 / 28dfa5c73 / 7442c873c / d198cb0de / a284322c2 / e7911a50f / d7f41d138）。

## 任务分配记录

- 全程指挥官亲做（CI 红格定位与修复为不可拆分的连续诊断-编辑链，未外派）；无不可逆操作。
- 代提交先例扩用：js-windows fmt/三元组修复均为他人 WIP 与提交树自洽面（与 118df7998 同构），依据监工代提交先例 + owner 10 轮自主决策授权。

## 遗留风险

1. **run 1158 未触发**：a284322c2 推送后 GitHub Actions 队列未排到（最新仍 1157 in_progress）；Test-count guard 完整修复待 CI 复核。
2. **origin 推送 SSH 认证失败**：gitcode 已成功（a284322c2..d7f41d138），origin SSH 端口 22/443/HTTPS 全被重置（网络层）——GitHub 侧推送受阻，CI 由 GitHub 触发需解决连通性。
3. **native 臂桩修复验证面**：rx-mbt 0.5.2 POSIX 桩语法唯一验证面 = FIST-Mbt CI native 臂（本机无 gcc + rx-mbt 无 .github/workflows）；run 1151~1157 native 臂均 in_progress 未终态。
4. **watchdog prompt 工具化未验证 CI 侧**：schedule edit 已落（revision d955357c），但新 prompt 调 `butler_patrol.py --watchdog` 的实际运行效果待下轮巡检触发验证。

## 后续建议

1. 解决 origin 推送连通性（SSH 22/443 被重置 ⇒ 考虑 HTTPS + token 或代理）。
2. run 1158 触发后复核 Test-count guard 是否全绿（a284322c2 完整修复 + e7911a50f selftest 夹具补全）。
3. native 臂桩修复验证：run 1151~1157 native 臂终态后确认 rx-mbt 0.5.2 POSIX 桩语法无误；若红则修 stub 再发 0.5.3 + FIST-Mbt 依赖升 0.5.3。
4. 下轮 watchdog 巡检触发后验证新 prompt 工具化效果（应调 --watchdog 而非手搓读取）。
5. 巡检格局审视：rx-mbt/vsql-mbt 稳定期不巡检（2026-12-29 格局），资源重点转 mcp-watcher/mcpconftest 与参赛项目——watchdog 巡检对象面已工具化，后续可按格局调整频率或对象。

## 超额内容

- Plan-landing 棘轮债面（15>7）：本机判据因工作树 `\\.\nul` 设备文件 os.walk 崩（ValueError mount），archive 树验证也因 git ls-files 空自拒 FATAL（判据自身行为正确）——该债面不作为本轮收口对象，另案处理。

## 来源

- owner 指令：turn 180「全部自主决策，继续推进 10 轮」+ turn 182「巡检任务评估修改 + 不要黑色弹窗」。
- 实证：run 1149~1157 CI 日志、schedule history 991ceaaa、autoplan.db 池面读数、butler_patrol --watchdog 真实读数。
