///|
/// T0r778 强验证回归锁：issue_scan 的两条降噪排除判定
/// （commit 6e5e0f7a9 / 85eb4b725 落地，此前无专用回归锁）。
///
/// ① secs-overflow：命中行含 `to_int64()` 显式转换 ⇒ 算术在 Int64 域不溢出，抑制；
/// ② index-out-of-bounds / string-index：`_test/_wbtest` 文件里的字面量下标 ⇒ 测试断言
///    里的已知索引访问是噪音，抑制（非字面量下标 `a[i]` 本就不在规则 pattern 里，不受影响）。
///
/// 变异对照：删掉 `scan_match_lines` suppressed 链里对应分支，本文件用例即变红。

///|
/// 取 (rule, file) 对，便于按规则+文件断言。
fn nr_pairs(j : Json) -> Array[(String, String)] {
  let out : Array[(String, String)] = []
  for f in lint_findings(j) {
    let rule = match jget(f, "rule") {
      Some(String(s)) => s
      _ => ""
    }
    let file = match jget(f, "file") {
      Some(String(s)) => s
      _ => ""
    }
    out.push((rule, file))
  }
  out
}

///|
/// findings 中是否存在 rule==rule 且 file 以 suffix 结尾的命中。
fn nr_has(j : Json, rule : String, suffix : String) -> Bool {
  nr_pairs(j).any(fn(p) { p.0 == rule && p.1.has_suffix(suffix) })
}

///|
/// 用例目录准备（独立 temp 子目录，与既有 lint_cN 不冲突）。
fn nr_dir(name : String) -> String {
  @fs.create_dir("temp") catch {
    _ => ()
  }
  let d = "temp/" + name
  @fs.create_dir(d) catch {
    _ => ()
  }
  d
}

///|
test "T0r778 secs-overflow 显式 to_int64() 被抑制" {
  let d = nr_dir("t0r778_toi64")
  // 显式 Int32 入参 + Int64 返回：BUG-152 类型语境会判真阳性保留，
  // 但命中行含 to_int64() ⇒ Int64 域算术，排除判定应抑制。
  let body = "pub fn f(days : Int32) -> Int64 {\n  days.to_int64() * 86400L\n}\n"
  @fs.write_string_to_file(d + "/probe.mbt", body, encoding="utf8") catch {
    _ => ()
  }
  let r = @server.issue_scan(d, "", 100)
  assert_true(r is Ok(_))
  let j = match r {
    Ok(x) => x
    Err(_) => return
  }
  assert_false(nr_has(j, "secs-overflow", "probe.mbt"))
}

///|
test "T0r778 产品文件显式 Int32 的 *86400 仍报警" {
  let d = nr_dir("t0r778_i32")
  let body = "pub fn f(days : Int32) -> Int32 {\n  days * 86400\n}\n"
  @fs.write_string_to_file(d + "/probe.mbt", body, encoding="utf8") catch {
    _ => ()
  }
  let r = @server.issue_scan(d, "", 100)
  assert_true(r is Ok(_))
  let j = match r {
    Ok(x) => x
    Err(_) => return
  }
  assert_true(nr_has(j, "secs-overflow", "probe.mbt"))
}

///|
test "T0r778 测试文件字面量下标被抑制（include_tests=true）" {
  let d = nr_dir("t0r778_testidx")
  let body = "test \"x\" {\n  let logs = [\"a\", \"b\"]\n  assert_eq(logs[0], \"a\")\n}\n"
  @fs.write_string_to_file(d + "/probe_test.mbt", body, encoding="utf8") catch {
    _ => ()
  }
  let r = @server.issue_scan(d, "", 100, include_tests=true)
  assert_true(r is Ok(_))
  let j = match r {
    Ok(x) => x
    Err(_) => return
  }
  // 扫描确实包含了测试文件
  assert_true(mem_int(j, "scanned_files") >= 1)
  assert_false(nr_has(j, "string-index", "probe_test.mbt"))
  assert_false(nr_has(j, "index-out-of-bounds", "probe_test.mbt"))
}

///|
test "T0r778 产品文件字面量下标仍报警" {
  let d = nr_dir("t0r778_prodidx")
  let body = "pub fn g() -> Int {\n  let a : Array[Int] = [1, 2, 3]\n  a[0]\n}\n"
  @fs.write_string_to_file(d + "/probe.mbt", body, encoding="utf8") catch {
    _ => ()
  }
  let r = @server.issue_scan(d, "", 100)
  assert_true(r is Ok(_))
  let j = match r {
    Ok(x) => x
    Err(_) => return
  }
  assert_true(nr_has(j, "string-index", "probe.mbt"))
}
