/// engine_longrun_baton_wbtest.mbt —— T0r4：`FistEngine::longrun_baton` 接线锁。
///
/// 每个用例使用独立内存 store 与独立 ns，不碰共享库；校验「拒绝无副作用」、
/// 「一次 update 同时写 baton + 幂等键」、「同键重放不 update」以及
/// checkpoint → baton → resume 后快照路径仍保留。

///|
type LBResult = Result[(@core.Task, Bool, String), String]

///|
fn lb_fixture(
  id : String,
  ns : String,
  project_dir~ : String = "",
) -> (FistEngine, @core.Task) {
  let e = FistEngine::new(store=@store.StoreBackend::memory())
  let t = @core.Task::new(
    id~,
    project_dir~,
    description="longrun baton engine fixture",
    created_at="2026-12-03T00:00:00Z",
    ns~,
    checkpoint_path="/virtual/longrun/checkpoint.json",
    budget_used=17L,
  )
  match e.store.create_task(t) {
    Ok(_) => ()
    Err(err) => abort("LB fixture create_task failed: \{err}")
  }
  (e, t)
}

///|
fn lb_body(
  t : @core.Task,
  packet_task_id : String,
  key : String,
  summary : String,
) -> Json {
  match
    @longrun.baton_body(
      packet_task_id, t, "2026-12-03T01:00:00Z", "lb-test-agent", "执行下一步",
      "先读取 last_baton", "定向测试全绿", key,
    ) {
    Ok(j) =>
      match j {
        Object(m) => {
          match m.get("context") {
            Some(Object(ctx)) => ctx.set("summary", Json::string(summary))
            _ => abort("LB fixture context 不是对象")
          }
          Json::object(m)
        }
        _ => abort("LB fixture 顶层不是对象")
      }
    Err(err) => abort("LB fixture baton_body rejected: \{err}")
  }
}

///|
fn lb_packet(
  t : @core.Task,
  packet_task_id : String,
  key : String,
  summary : String,
) -> String {
  lb_body(t, packet_task_id, key, summary).stringify()
}

///|
fn lb_without_idempotency_key(t : @core.Task, id : String) -> String {
  match lb_body(t, id, "unused-key", "缺幂等键") {
    Object(m) => {
      ignore(m.remove("idempotency_key"))
      Json::object(m).stringify()
    }
    _ => abort("LB fixture 顶层不是对象")
  }
}

///|
fn lb_expect_err(r : LBResult, needle : String) -> Unit {
  match r {
    Ok(_) => abort("期望拒绝，实际 Ok")
    Err(err) =>
      if !err.contains(needle) {
        abort("拒绝文案未点名 [" + needle + "]：" + err)
      }
  }
}

///|
fn lb_expect_ok(r : LBResult) -> (@core.Task, Bool, String) {
  match r {
    Ok(v) => v
    Err(err) => abort("期望成功，实际拒绝：" + err)
  }
}

///|
test "longrun_baton: malformed/foreign/missing-key rejected without any write" {
  let id = "T-LB-REJECT"
  let (e, original) = lb_fixture(id, "lb-reject")
  let foreign = lb_packet(
    original, "T-LB-OTHER", "baton-foreign", "别人的棒",
  )
  let missing_key = lb_without_idempotency_key(original, id)
  lb_expect_err(
    e.longrun_baton(
      task_id=id,
      baton_json="{not-json",
      now="2026-12-03T01:01:00Z",
    ),
    "合法 JSON",
  )
  lb_expect_err(
    e.longrun_baton(task_id=id, baton_json=foreign, now="2026-12-03T01:02:00Z"),
    "不匹配",
  )
  lb_expect_err(
    e.longrun_baton(
      task_id=id,
      baton_json=missing_key,
      now="2026-12-03T01:03:00Z",
    ),
    "idempotency_key",
  )
  let stored = match e.store.get_task(id) {
    Some(t) => t
    None => abort("拒绝路径把任务弄丢了")
  }
  assert_eq(stored.get_last_baton(), "")
  assert_eq(stored.get_idempotency_keys().length(), 0)
  assert_eq(stored.get_checkpoint_path(), original.get_checkpoint_path())
  assert_eq(stored.get_budget_used(), 17L)
  assert_eq(stored.updated_at, original.updated_at)
}

///|
test "longrun_baton: unknown task rejected before parsing/writing" {
  let (e, t) = lb_fixture("T-LB-BASE", "lb-missing")
  let ghost = "T-LB-GHOST"
  let packet = lb_packet(t, ghost, "baton-ghost", "幽灵任务")
  lb_expect_err(
    e.longrun_baton(
      task_id=ghost,
      baton_json=packet,
      now="2026-12-03T01:04:00Z",
    ),
    "task not found: " + ghost,
  )
  assert_eq(e.store.get_task(ghost), None)
}

///|
test "longrun_baton: valid packet persists once and same-key replay does not update" {
  let id = "T-LB-IDEM"
  let key = "baton-T-LB-IDEM-1"
  let (e, original) = lb_fixture(id, "lb-idem")
  let first_text = lb_packet(original, id, key, "第一次交接")
  let (first, duplicate, got_key) = lb_expect_ok(
    e.longrun_baton(
      task_id=id,
      baton_json=first_text,
      now="2026-12-03T01:05:00Z",
    ),
  )
  assert_false(duplicate)
  assert_eq(got_key, key)
  assert_eq(first.get_last_baton(), first_text)
  assert_eq(first.get_idempotency_keys(), [key])
  assert_eq(first.get_budget_used(), 17L)
  assert_eq(first.get_checkpoint_path(), "/virtual/longrun/checkpoint.json")
  assert_eq(first.updated_at, "2026-12-03T01:05:00Z")
  match @longrun.parse_baton(first.get_last_baton(), id) {
    Ok(_) => ()
    Err(err) =>
      abort("写入后的 baton 无法再次通过 parse_baton：" + err)
  }

  // 同键但内容不同的第二包也必须按重放处理：返回首次任务，不覆盖 last_baton。
  let second_text = lb_packet(original, id, key, "同键的第二个包")
  let (replayed, replay_duplicate, replay_key) = lb_expect_ok(
    e.longrun_baton(
      task_id=id,
      baton_json=second_text,
      now="2026-12-03T01:06:00Z",
    ),
  )
  assert_true(replay_duplicate)
  assert_eq(replay_key, key)
  assert_eq(replayed, first)
  let stored = e.store.get_task(id).unwrap()
  assert_eq(stored, first)
  assert_eq(stored.get_last_baton(), first_text)
  assert_eq(stored.get_idempotency_keys().length(), 1)
  assert_eq(stored.updated_at, "2026-12-03T01:05:00Z")
  assert_eq(stored.get_budget_used(), 17L)
  assert_eq(stored.get_checkpoint_path(), "/virtual/longrun/checkpoint.json")
}

///|
test "longrun_baton: checkpoint to baton to resume keeps path and budget" {
  let id = "T-LB-CHAIN"
  let project_dir = ".tmp-engine-lb-chain-20261203"
  let (e, _) = lb_fixture(id, "lb-chain", project_dir~)
  match e.pause_task(task_id=id, now="2026-12-03T01:07:00Z") {
    Ok(_) => ()
    Err(err) => abort("chain pause failed: \{err}")
  }
  let checkpointed = match
    e.longrun_checkpoint(
      task_id=id,
      budget_delta=5L,
      now="2026-12-03T01:08:00Z",
    ) {
    Ok(t) => t
    Err(err) => abort("chain checkpoint failed: \{err}")
  }
  let path = checkpointed.get_checkpoint_path()
  assert_true(path.contains(project_dir))
  assert_eq(checkpointed.get_budget_used(), 22L)
  let packet = lb_packet(
    checkpointed, id, "baton-chain-1", "checkpoint 后交接",
  )
  let (batoned, duplicate, _) = lb_expect_ok(
    e.longrun_baton(task_id=id, baton_json=packet, now="2026-12-03T01:09:00Z"),
  )
  assert_false(duplicate)
  assert_eq(batoned.get_checkpoint_path(), path)
  assert_eq(batoned.get_budget_used(), 22L)
  assert_eq(batoned.get_last_baton(), packet)
  let resumed = match e.longrun_resume(task_id=id, now="2026-12-03T01:10:00Z") {
    Ok(t) => t
    Err(err) => abort("chain resume failed: \{err}")
  }
  assert_eq(resumed.get_status().to_string(), "已领取")
  assert_eq(resumed.get_checkpoint_path(), path)
  assert_eq(resumed.get_budget_used(), 22L)
  assert_eq(resumed.get_last_baton(), packet)

  // 只清理本用例自己的临时快照树；删除失败不影响行为断言。
  @fs.remove_file(path) catch {
    _ => ()
  }
  @fs.remove_dir(project_dir + "/.fist-mbt/longrun") catch {
    _ => ()
  }
  @fs.remove_dir(project_dir + "/.fist-mbt") catch {
    _ => ()
  }
  @fs.remove_dir(project_dir) catch {
    _ => ()
  }
}
