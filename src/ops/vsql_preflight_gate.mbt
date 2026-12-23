// SPDX-License-Identifier: Apache-2.0
// vsql_preflight_gate.mbt —— D3（PLAN_DEP_REUSE_20261223 第 1 批）：spike/vsql_preflight 转正。
//
// spike 是 W3 验收探针（「fist-mbt 能拦住一个非法注解任务」），验收过后本模块把
// preflight_gate 提升为正式包供 engine.publish 挂门调用。spike 的 5 测试保留为
// 回归锁（spike/vsql_preflight/vsql_preflight_test.mbt 不删）。
//
// 守「不重造」纪律（AGENTS.md rx-mbt 节同律）：复用 vsql-mbt 的 analyze.preflight，
// 本模块只做「任务 payload → GateResult」的薄封装，不自写第二份 preflight。
//
// vsql 的 analyze 包别名 @vsqlanalyze（moon.pkg 已配）；core 包不在本模块用
// （publish 门只需 analyze.preflight 的 findings 裁决，不需 core.scan 的裸扫描）。

///|
/// 一份 SQL 任务 payload 的 preflight 裁决（结构化）。
pub struct VsqlGateResult {
  /// 是否放行（ok()：无 scan_error 且无 error 级 finding）。
  ok : Bool
  /// 人读裁决文本（render_preflight_text；放行时可为空或 advisory 警告）。
  text : String
  /// error 级 finding 数（>0 即拒发的量化依据）。
  errors : Int32
  /// warning 级 finding 数（advisory，不拒发）。
  warnings : Int32
}

///|
pub fn VsqlGateResult::VsqlGateResult(
  ok : Bool,
  text : String,
  errors : Int32,
  warnings : Int32,
) -> VsqlGateResult {
  { ok, text, errors, warnings, }
}

///|
/// 判定一份任务 description 是否携带 annotated-SQL payload（需过 preflight 门）。
///
/// 口径：description 含 vsql 注解标记（`--@` 前缀，vsql-mbt 的注解家族入口）
/// ⇒ 视为 SQL 任务，发布前须过 preflight 门；否则非 SQL 任务直通（门只拦
/// annotated-SQL payload，不误伤普通任务描述）。
///
/// 与 spike 的 scan_task 口径差异：spike 用 core.scan 裸扫描（验收探针证明
/// vsql core 可消费）；本模块用 analyze.preflight（findings 裁决，含注解合法性/
/// 循环上限/变量绑定的语义级检查）——转正升级，不降级回裸扫描。
pub fn is_annotated_sql(description : String) -> Bool {
  description.contains("--@")
}

///|
/// 对一份 annotated-SQL 任务 payload 跑 vsql preflight 门。
///
/// 返回 VsqlGateResult：`ok=false` 当 payload 有 scan_error 或任何 error 级
/// finding（非法注解 / 未闭合循环 / 未定义变量）；warning 级是 advisory 不拒发
/// （与 vsql lint CLI 同口径）。
///
/// **调用契约**：调用方应先 `is_annotated_sql(description)` 判是否需要过门——
/// 非 SQL 任务不要调本函数（空 payload 过 preflight 虽不报错但无意义）。
pub fn vsql_preflight_gate(payload : String) -> VsqlGateResult {
  let report = @vsqlanalyze.preflight(payload)
  VsqlGateResult::{
    ok: report.ok(),
    text: @vsqlanalyze.render_preflight_text(report),
    errors: report.errors,
    warnings: report.warnings,
  }
}

///|
/// publish 门的裁决入口：description 是 annotated-SQL 则过 preflight，
/// 否则直通（非 SQL 任务不受门影响）。
///
/// 返回 `None` 表示「非 SQL 任务，直通」；`Some(result)` 表示「SQL 任务，
/// 已裁决」——调用方（engine.publish）据 `result.ok` 决定放行或拒发。
///
/// 这是 engine.publish 挂门的唯一接入点（单点口径，5 个 publish 入口共用）。
pub fn publish_gate_check(description : String) -> VsqlGateResult? {
  if is_annotated_sql(description) {
    Some(vsql_preflight_gate(description))
  } else {
    None
  }
}
