# P10 巡检三件套：管家专属工具 + 触发式巡检 + 轮询兜底

## 背景与动机（2026-11-25 用户指令）

巡检逻辑目前写在定时任务 prompt 里，每轮唤醒重复消耗长上下文（烧额度主因）；
10 分钟轮询改 30 分钟后仍有大量空转。用户裁定：巡检落成管家专属工具 +
触发式感知（任务完成/agent 挂死即唤醒重拉）+ 30 分钟轮询兜底。

## 设计要点

- **工具化**：`scripts/butler_patrol.py`（三拍：巡检/分发/验收收编为代码）；
  定时任务与触发唤醒都只调它——口径固化、token 降量、行为确定。
- **触发源（白名单，防自激）**：
  1. 网关 submit/verify 成功 → 写哨兵文件 `temp/patrol_trigger.json`（事件+去抖时间戳）
  2. gateway_guardian 检测到服务异常/重启 → 同上
  3. mcp-watcher 规则 watch 哨兵文件 → 命中即无窗拉起 patrol 工具（复用 P8 三棒产物）
- **去抖**：60s 合并窗口（N 个事件合并为一次巡检）；跨实现（Python/Go）去抖键=事件指纹。
- **并发安全**：patrol 工具内文件锁（复用 gateway_guardian.acquire_lock 口径），
  触发式与兜底轮询并发唤醒时只跑一份。
- **兜底**：30 分钟轮询保留（已改），触发链断链时最终自愈——与四池「在线优先/离线回退」同构。

## 工作项

- [ ] butler_patrol.py：三拍收编成工具（巡检池面+服务健康 / 分发待领取 / 验收已完成），
      含文件锁 + 复位口径修正（12h 无更新且无存活会话才复位）；--selftest 判据自证
- [ ] 触发哨兵：fist_gateway.py 在 submit/verify 成功点写 patrol_trigger.json（无窗、幂等、去抖 60s）
- [ ] guardian 触发：gateway_guardian.py 异常重启/挂死检出时写同一哨兵
- [ ] watcher 规则：watch temp/patrol_trigger.json → 无窗拉起 butler_patrol.py
      （对齐既有 vbs/ps1 无窗口径）
- [ ] 定时任务收编：主轮询 prompt 缩为「调 butler_patrol.py + 写简报」，保持 30 分钟兜底
- [ ] 门禁：selftest 全绿 + 黑盒（人工落 3 个事件 → 60s 内合并为 1 次巡检）+ 全链无窗复核

## 红线

- 已实现的不砍：直连臂与池臂并存，触发式只是新增第三条唤醒路径
- Marvis 未提交文件面不动（engine.mbt / store_sqlite.mbt / wt_tools.mbt 等）
- 全程无窗（DETACHED_PROCESS|CREATE_NO_WINDOW）
- 管家只调度验收；实现派发任务池执行
