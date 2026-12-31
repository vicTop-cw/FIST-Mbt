// SPDX-License-Identifier: Apache-2.0
// vsql-w3-spike: blackbox test — the preflight gate rejects an illegal
// annotation task and accepts a clean one. This is the W3 acceptance
// criterion ("fist-mbt 能拦住一个非法注解任务") exercised through the
// vsql-mbt dependency as consumed from FIST-Mbt.

///|
test "spike: illegal annotation task is rejected by the preflight gate" {
  let r = @vsql_preflight.preflight_gate(
    "--@var dt\nSELECT id FROM ods.orders WHERE dt = '${dt}';\n",
  )
  assert_false(r.ok)
  assert_true(r.text.has_prefix("E:1 E_VAR_MISSING"))
}

///|
test "spike: unclosed loop task is rejected by the preflight gate" {
  let r = @vsql_preflight.preflight_gate(
    "--@var {\n  dt <- '2026-11-28';\n--}\n--@loop i in 1..3\nSELECT id FROM ods.orders WHERE dt = '${dt}';\n",
  )
  assert_false(r.ok)
  assert_true(r.text.has_prefix("E:4 E_LOOP_UNCLOSED"))
}

///|
test "spike: clean task passes the preflight gate" {
  // W_UNCOVERED_DEP 要求读表被 --@after 链覆盖——用合法段名引用（跨文件
  // `file#seg`）；裸 `#1` 是 E_AFTER_SYNTAX。fist-mbt 场景输出带 sink 尾行
  // （`ok\nsink: ...`），断言 startswith("ok") 而非全等。
  let r = @vsql_preflight.preflight_gate(
    "--@var {\n  dt <- '2026-11-28';\n--}\n--@after 02_var_basic#1\nSELECT id FROM ods.orders WHERE dt = '${dt}';\n",
  )
  assert_true(r.ok)
  assert_true(r.text.has_prefix("ok"))
}

///|
test "spike: core scan_task accepts a well-formed payload" {
  match
    @vsql_preflight.scan_task(
      "--@var {\n  dt <- '2026-11-28';\n--}\nSELECT 1;\n",
    ) {
    Ok(_) => ()
    Err(e) => abort("unexpected scan error: " + e)
  }
}

///|
test "spike: core scan_task rejects a malformed annotation" {
  match @vsql_preflight.scan_task("--@var dt\nSELECT 1;\n") {
    Ok(_) => abort("expected a scan error")
    Err(e) => assert_true(e.has_prefix("[E_VAR_MISSING]"))
  }
}
