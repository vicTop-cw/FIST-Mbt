/// get_double_i64_wbtest.mbt —— BUG-653 的白盒锁。
///
/// 病灶：`get_double`/`get_i64` 只认 `Number` 形态，`String` 一律落默认；
/// 同族 `get_int`/`get_bool` 在 BUG-590 时已加字符串分支——本锁钉住补齐后的语义。
/// 真源：src/server/server.mbt 的 get_double / get_i64 / parse_double_literal。

///|
fn gdi_str(v : String) -> Json {
  Json::object({ "k": Json::string(v) })
}

///|
test "BUG-653：get_i64 接受字符串形态数字（越界回落默认）" {
  // 字符串形态命中
  assert_eq(get_i64(gdi_str("1234567890123"), "k", default=0L), 1234567890123L)
  // trim 与 ±号与 parse_int_literal 同口径
  assert_eq(get_i64(gdi_str(" -7 "), "k", default=0L), -7L)
  // 越 2^53 域回落默认（与 Number 形态同规）
  assert_eq(get_i64(gdi_str("9223372036854775807"), "k", default=0L), 0L)
  // 无法解析的字符串回落默认（不猜）
  assert_eq(get_i64(gdi_str("abc"), "k", default=5L), 5L)
}

///|
test "BUG-653：get_double 接受字符串形态数字（含小数/负数/非法）" {
  // 最小复现（账本条目）：字符串 "0.9" 不得再落默认 0.5
  assert_eq(get_double(gdi_str("0.9"), "k", default=0.5), 0.9)
  // 负小数与纯整数字符串
  assert_eq(get_double(gdi_str("-1.25"), "k", default=0.0), -1.25)
  assert_eq(get_double(gdi_str("42"), "k", default=0.0), 42.0)
  // 非法形态回落默认：非数字 / 空串 / 只有点 / 科学计数法（不支持，不猜）
  assert_eq(get_double(gdi_str("abc"), "k", default=0.5), 0.5)
  assert_eq(get_double(gdi_str(""), "k", default=0.5), 0.5)
  assert_eq(get_double(gdi_str("1."), "k", default=0.5), 0.5)
  assert_eq(get_double(gdi_str("1e3"), "k", default=0.5), 0.5)
}

///|
test "BUG-653：Number 形态对照不回归" {
  let num = Json::object({ "k": Json::number(0.75) })
  assert_eq(get_double(num, "k", default=0.5), 0.75)
  let num_i64 = Json::object({ "k": Json::number(123.0) })
  assert_eq(get_i64(num_i64, "k", default=0L), 123L)
}

///|
test "BUG-653：budget_limit 大预算域（>2e9 不再静默归零，fist_longrun_guard 取参口径）" {
  // 旧形 get_int(...).to_int64() 对 >2e9 的预算回落默认 0 ⇒ 预算阈值整体关闭；
  // 改 get_i64 直用后（域 2^53），token 级预算照常读取
  assert_eq(
    get_i64(
      Json::object({ "k": Json::number(3_000_000_000.0) }),
      "k",
      default=0L,
    ),
    3_000_000_000L,
  )
  // 字符串形态同样命中（客户端整体字符串化参数时不再静默取默认）
  assert_eq(get_i64(gdi_str("3000000000"), "k", default=0L), 3_000_000_000L)
}
