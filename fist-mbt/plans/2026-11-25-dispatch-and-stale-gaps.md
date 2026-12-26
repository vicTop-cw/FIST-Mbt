# 派发链与活体记账缺口收口：空闲服务填满、状态文案对齐、额度空转停摆

## 背景（2026-11-25 派发实测证据）

本轮把 9 条僵尸「已领取」重派后，池面已完成 91/99。派发过程中暴露出四处**实测**缺口，
都不是推断：

1. **exec 台账门禁卡死僵尸任务**（已修）：`scripts/autoplan.py` `cmd_exec` 外层门禁只放行
   `item_status ∈ {空,"",待领取}`，而僵尸台账值是「已领取」⇒ 池内白名单永远轮不到生效，
   任务永久卡死（T0r58/59/68/69/71/72/75/76/77 判例）。已改为以池面为准并复验通过。
2. **ACL 拒即整条放弃**（已修）：轮转池中个别身份无 `autoplan` 写权（默认拒绝写），
   一个身份被拒等于其后全部任务被它挡住（T0r69-77 判例，`xiaoquan`/`ad990db28c3c3f36`
   `can_write=0` 连挡 6 条）。已改为沿轮转池顺延到有写权的身份；**刻意不自动扩权**
   （BUG-436 教训：授权错对象会「已落库但仍拒」，静默失效更难查）。
3. **状态机文案与实现不符**（未修）：`src/core/core_task.mbt:718` 对 `Completed` 的提示写
   「reopen_task（→待领取）」，而 `src/engine/engine.mbt` 的 `reopen_task` 实际落「已领取」。
   调用方照文案预期等到的状态与实际不一致，排障时被误导。
4. **额度耗尽导致执行中空转**（未修）：`T0r53`（fist_longrun_checkpoint/resume）自 11-22 起
   8 次 claimed/reopened 循环，`relay-patrol` 事件记明真因是
   `[error] account balance insufficient` 与 `403 ... provider still blocking all model groups`，
   零产出仍反复被认领，白耗免费额度。

另：守护器 `--status` 把本会话实测 `/health` alive=True 的 `svc-workbuddy`(18646)、
`svc-xiaoquan`(18650) 判为 STALE（其端口不在 `SERVICE_PORTS` 真源内），需裁定口径归属——
归 P13 第 2 项「陈旧端口扫描」，本计划只做交叉引用，不重复实现。

## 设计要点

- **文案以实现为准**：状态提示必须与 `engine.reopen_task` 的实际落态一致，
  并在同一处标注「调用方需自行 execute 才进入执行中」，避免再出现「文案说 A、实际 B」。
- **额度空转要有停摆**：执行会话探测到 402/403 且全 agent 组不可用时，不应继续 reopen/claim；
  落一条明确事件（如 `provider_unavailable`）并暂停认领，恢复后由人工或巡检解除。
- **不重复 P13**：多实例检出、陈旧端口清理、注册表 pid 核对归 P13，本计划只引用。

## 工作项

- [ ] 修 `core_task.mbt:718` 状态文案：把 `Completed` 行的「reopen_task（→待领取）」改为
      与 `engine.reopen_task` 实际落态一致（→已领取），并注明需再 execute 才入执行中；
      同表其余四行逐一对齐 engine 实态，逐条引用 file:line
- [ ] 补文案自证：为五态提示新增断言（或在既有 selftest 中加格），把提示里的目标状态串
      与 `engine.reopen_task`/`retry`/`resume` 的实际落态比对，纳入 `moon test --target js`
- [ ] 额度空转停摆：执行会话首轮 probe 返回 402/403 且全部 agent 组不可用 ⇒ 不 reopen、
      不 claim，写事件（含错误码与时间戳）并将任务标「已暂停」，停摆态可被显式 resume 解除
- [ ] T0r53 处置：按上述停摆口径把它从「执行中」转为「已暂停」，在描述中记明
      「真因为额度耗尽而非任务缺陷」，待额度恢复后再认领，不再无限 reopen 空转
- [ ] 门禁：`moon test --target js` + `python scripts/fist_gate.py`（merge_markers/
      ps_encoding/store_path/whisperer）全绿，文案改动不得触碰工具数口径（`server.mbt`）

## 红线

- 不碰 Marvis 未提交文件面（`engine.mbt` / `store_sqlite.mbt` / `wt_tools.mbt`）——
  工作项 1、2 只改 `src/core/` 与其测试；工作项 3 若需动 engine 须先出最小 diff 待人工确认
- 不自动 `agent_acl_grant` 扩权（延续 P13 红线与 BUG-436 教训）
- 不改 `fist_gateway.py` 心跳 TTL=300s 语义（§3.1）
- 计划 = Markdown 清单，finalize = 拆弹器，publish = 入池闸口；本文件只产 draft，不自动 finalize
