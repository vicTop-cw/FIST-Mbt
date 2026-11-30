/// store_bug656_clear_wbtest.mbt —— BUG-656 的白盒锁。
///
/// 病灶：`MemoryStore::clear()` 漏清 `circuit_breakers`/`saga_log`/`saga_next_id`，
/// 与 `SqliteStore::clear()`（DELETE FROM saga_log/circuit_breakers）语义分裂。
/// 真源：src/store/store.mbt 的 `impl Store for MemoryStore with fn clear`。

///|
test "BUG-656：memory 后端 clear() 后断路器与 saga 日志必须为空" {
  let b = StoreBackend::memory()
  // seed 一条断路器
  match
    b.cb_save(
      "ns-bug656", "circ-a", "open", 3, 60, 3, 30, 0, 1700000000, "2026-11-30T00:00:00Z",
    ) {
    Err(e) => abort("cb_save 应成功：" + e)
    Ok(_) => ()
  }
  assert_true(b.cb_get("ns-bug656", "circ-a") is Some(_))
  // seed 一条 saga 补偿步骤
  match
    b.write_saga_action(
      root_task_id="T-BUG656",
      step="1",
      compensation="undo",
      created_at="2026-11-30T00:00:00Z",
    ) {
    Err(e) => abort("write_saga_action 应成功：" + e)
    Ok(_) => ()
  }
  assert_true(b.list_saga_actions("default", "T-BUG656").length() > 0)
  // clear 后两端必须同空（与 SqliteStore::clear 对齐）
  b.clear()
  assert_true(b.cb_get("ns-bug656", "circ-a") is None)
  assert_eq(b.list_saga_actions("default", "T-BUG656").length(), 0)
}
