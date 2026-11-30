/// evolve_lesson_wbtest.mbt —— BUG-654 / BUG-655 的白盒锁。
///
/// 病灶（654）：handler 解析了 score 却不转发 ⇒ 落档分恒 0.5。
/// 病灶（655）：dup_key 混入 reason，is_duplicate 只比 goal ⇒ 判重恒 false。
/// 真源：src/server/evolve_lesson.mbt 的 do_evolve_lesson。

///|
test "BUG-654：score 转发生效（传入 0.9 落档 0.9，不再恒 0.5）" {
  let arc = @evolve.Archive::new("mem")
  let j = do_evolve_lesson(
    arc,
    None,
    "测试类目",
    "原因甲",
    "",
    "2026-11-30T00:00:00Z",
    score=0.9,
  )
  let id = match j {
    Object(m) =>
      match m.get("artifact_id") {
        Some(String(s)) => s
        _ => abort("回执缺 artifact_id")
      }
    _ => abort("回执非对象")
  }
  let art = match @evolve.Archive::get(arc, id) {
    Some(a) => a
    None => abort("artifact 未入档")
  }
  assert_eq(art.score, 0.9)
}

///|
test "BUG-655：同 cat 重复回流必须判重（reason 非空不再导致恒 false）" {
  let arc = @evolve.Archive::new("mem")
  let first = do_evolve_lesson(
    arc,
    None,
    "类目x",
    "原因 xyz 独有内容",
    "",
    "2026-11-30T00:00:01Z",
  )
  // 首次不判重
  match first {
    Object(m) =>
      match m.get("duplicate") {
        Some(False) => ()
        Some(True) => abort("首次回流不应判重")
        _ => abort("回执缺 duplicate")
      }
    _ => abort("回执非对象")
  }
  // 第二次同 cat（reason 不同文）必须命中判重：dup_key 与 a.goal 同源
  let second = do_evolve_lesson(
    arc,
    None,
    "类目x",
    "另一段完全不同的措辞",
    "",
    "2026-11-30T00:00:02Z",
  )
  match second {
    Object(m) =>
      match m.get("duplicate") {
        Some(True) => ()
        Some(False) => abort("BUG-655 复发：同 cat 判重恒 false")
        _ => abort("回执缺 duplicate")
      }
    _ => abort("回执非对象")
  }
}
