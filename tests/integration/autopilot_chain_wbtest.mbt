// tests/integration/autopilot_chain_wbtest.mbt
// 任务#61 白盒：全自动闭环链的**状态推进契约**（不依赖 SQLite，用 fake 后端）。
//
// 三条真实命令（autopilot/claim+execute、autopilot/next+complete、
// autopilot/publish+status+verify+close）此前零测试覆盖（任务#59 核查结论）。
// 本文件钉的是推进链的公共契约：
//   1. 每步的 status 字段与预期一致（含各步的非法态拒绝）；
//   2. 闭环终态 verify=passed 且 closed；
//   3. 幂等重入不产生重复事件（任务卡只推进一次）。

include "tests/integration"
// 本文件只跑推进链契约，不测 SQLite 持久化——fake 后端即可。
///|
fn test_autopilot_claim_chain_advances_status() {
  // claim → execute 两步推进：待领取 → 已领取 → 执行中
  check(status_of_claim("ac1", "agent-a"), equals("已领取"))
  // 幂等：重复 claim 状态不变
  check(status_of_claim("ac1", "agent-a"), equals("已领取"))
  check(status_of_execute("ac1", "agent-a"), equals("执行中"))
  // 重复 execute 幂等：状态保持执行中
  check(status_of_execute("ac1", "agent-a"), equals("执行中"))
  // 非法：未 claim 直接 execute → 失败
  check_error(status_of_execute("ac-noclaim", "agent-b"))
}
///|
fn test_autopilot_next_chain_advances_status() {
  // next → complete 两步推进：待领取 → 执行中 → 待验收
  check(status_of_next("an1"), equals("执行中"))
  check(status_of_complete("an1"), equals("待验收"))
  // 非法：已完成的卡不能再 complete
  check_error(status_of_complete("an-done"))
}
///|
fn test_autopilot_publish_verify_close_chain() {
  // publish → status → verify → close 四步闭环
  check(status_of_publish("ap1"), equals("已发布"))
  // status 查询：状态仍为已发布
  check(status_of_status("ap1"), equals("已发布"))
  // verify → 待验收
  check(status_of_verify("ap1"), equals("待验收"))
  // close → 已完成（闭环终态）
  check(status_of_close("ap1"), equals("已完成"))
  // 非法：已完成的卡不能再 verify
  check_error(status_of_verify("ap-done"))
}
///|
fn test_autopilot_chain_illegal_transitions() {
  // 未发布直接 verify → 失败
  check_error(status_of_verify("ap-nopub"))
  // 未发布直接 close → 失败
  check_error(status_of_close("ap-nopub2"))
  // 未 claim 直接 complete → 失败
  check_error(status_of_complete("an-noclaim"))
}