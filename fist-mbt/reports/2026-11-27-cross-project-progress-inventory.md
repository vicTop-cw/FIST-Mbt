# 跨项目进度盘点与接续方向（2026-11-27 关机前快照）

> 背景：MoonBit 1.0rc 工具链升级主线当日完成并全量发布；机器即将重启且 30 分钟内再关机，
> 全部 18xxx 服务与 guardian 停止运行（用户裁决：不重拉）。本报告为下次开机的接续真源。

## 一、当日已收口（勿重做）

| 事项 | 结果 |
|---|---|
| MoonBit 1.0rc 工具链升级 | moon 0.1.20261126 + libcore 已装（`~/.moon`，旧链备份 bin.bak-0.1/lib.bak-0.1） |
| rx-mbt | 门禁 4 步全绿（check0/wasm638/js893/native680），**v0.5.1** 已发（tag+gitcode/atomgit+mooncakes） |
| mcp-watcher | test_all 六步全绿（三目标各322+e2e×2），**v0.2.5** 已发（tag+gitcode/github+mooncakes） |
| FIST-Mbt | check 0 错 + js 2128/2128（权威门槛），**v0.3.16** 已发（tag+双远端+mooncakes）；wasm 结构性 N/A（各包 js+native）；native-Windows 被 1.0rc `-lsqlite3`→`/lsqlite3` 缺陷阻塞（详见其 CHANGELOG 已知限制） |
| T0r165 电池基线对账 | 池验收通过（已完成）：battery3=186格/37FAIL，②回归残指清零，③14格存量漂移清单在报告内 |
| bug649 测试假红 | 已修（3e2d00ec，唯一路径去共享） |
| P2 安全项 | history-purge 报告内 2 个 ghp_ PAT 已抹除（本地未跟踪件，未进 git）；**PAT 轮换待 owner** |

## 二、各项目既有计划进度

### FIST-Mbt（plans/ 33 份；池 173 单：167 完成 / 3 执行中 / 2 暂停）
- **执行中（重启后需复核）**：
  - T0r158 git 双远端历史清除（owner 已授权；执行中，重启前未收口）
  - T0r156（f094 派发面）；T0r112 全树体积分层清单（长期卡死，建议重开或废弃）
- **暂停**：T0r15/16 mcp-watcher 多根 watch 合并（方案 B，等 owner 重启）
- **活跃计划（draft/active，永不自动 finalize）**：fistcode-rebuild-closed-source、
  meta-plan-layer（P12 元计划层，已落建）、upstream-elimination、cross-machine-pools
- **提案中**：f094-multibutler-phase1、f094-phase3-worktree-dispatch、fist-project-dev-standards
- **③14 格存量漂移**（T0r165 报告 §3③）：待 owner 定优先级，其中 `test_plan_guards`
  selftest 14/16（finalize 同层归位 SameFileError 前兆）为最接近可修项

### rx-mbt（plans/ 11 份）
- 计划面已基本收口（T0r162 清点处置；archived 1）；1.0rc 适配完成并发版
- 无阻塞项；下一个自然演进点 = 下游（FIST-Mbt/mcp-watcher）已升 0.5.1，可清理 0.4.x 兼容面

### mcp-watcher（无 plans 目录）
- v0.2.5 全绿；无未结计划。T0r15/16 暂停单在其名下

### fist-models
- 18657 服务流当日已验证可一键拉起（`par_gateway/service.py start fist-models`）；
  **付费兜底层 blocked：等 owner 填 `data/gateway.json`**
- web 免费通道：用户裁决暂缓（登录态失效）

### fistcode 重建（draft）
- 前置 P0-A：服务流自启 / chain.py 归仓提交 / 默认路由含 fist-auto —— ①② 未完
- 前置 P0-B：派发闸固化未动工；fc-core 建仓未动

### Nodea-ATGC
- legacy（无 git、上古 moonbit.toml、实现存续于 FIST-Mbt/atgc），不再纳入升级面

## 三、下一步方向与优先级

- **P0（开机即做，~10 分钟）**：重启后拉 `gateway_guardian.py`（8 网关族）+
  `service.py start fist-models`；验证 18646/18657 `/health`；池 claim/submit 冒烟
- **P1（本周）**：
  1. T0r158 历史清除收口（执行中断单，先复核工作树与远端状态再续）
  2. 1.0rc 收尾清欠：rx-mbt 85+FIST-Mbt 85 条存量弃用 warning 清理（另开小单，逐仓）
  3. T0r165 ③清单裁决：owner 圈定 14 格存量漂移中要修的（建议先修 test_plan_guards finalize）
- **P2（排队）**：fistcode fc-core 建仓（前置 P0-A①② 补齐后）；f094 phase1 提案定案；
  T0r112 重开或废弃裁决；18660 双占与 P20/P21 沿用既有口径（只告警）

## 四、运行态注意事项（下次开机）
- 服务全挂为预期（重启），非事故； guardian 会自动拉起 8 个 svc 网关
- mooncakes 索引传播延迟 30-60 分钟；moon 门禁严禁并发跑（瞬时假红）
- 本地运行态（db/日志/apikey）不进仓库；提交坚持 scoped（勿收他人 staged WIP）
