// tool_cov_longrun_checkpoint_test.mbt —— `fist_longrun_checkpoint` 外壳面覆盖。
//
// 背景：`scripts/check_tool_coverage.py` 报该工具 A 壳面零覆盖（工具名从未出现在
// 测试文本里），坏了没人知道。本文件补两层：
//   ① 注册面：工具名真的注册在 `src/server/server.mbt` 的 `instrumented_tool(` 里；
//   ② 行为面：handler 体只做 ACL + 参数面 + 回执，真逻辑在
//      `FistEngine::longrun_checkpoint` —— 直接锁它的落盘/预算增量/回执字段。
// 变异对照：删注册、或把 budget_delta 当成覆盖写而不是增量，本文件必红。

///|
/// 内存引擎 + 临时项目目录的任务 fixture（不碰共享库，快照落 temp/ 内）。
fn lc_fixture(tag : String) -> (@engine.FistEngine, @core.Task, String) {
  let e = @engine.FistEngine::new(store=@store.StoreBackend::memory())
  let dir = "temp/longrun_cov_" + tag
  let t = @core.Task::new(
    id="T-lc-" + tag,
    project_dir=dir,
    description="longrun checkpoint coverage fixture",
    created_at="2026-12-19T00:00:00Z",
    ns="longrun-cov",
    checkpoint_path="",
    budget_used=7L,
  )
  match e.store.create_task(t) {
    Ok(_) => ()
    Err(err) => abort("LC fixture create_task failed: \{err}")
  }
  (e, t, dir)
}

///|
/// ① 注册面：工具名在册，且 schema 里 baton/budget_delta 两个可选参数没被删。
test "fist_longrun_checkpoint 工具面：注册在册 + 可选参数齐全" {
  let src = @fs.read_file_to_string("src/server/server.mbt", encoding="utf8") catch {
    _ => abort("读 src/server/server.mbt 失败：注册面没跑到被测面")
  }
  if !src.contains("\"fist_longrun_checkpoint\",") {
    fail(
      "工具未注册（instrumented_tool 的 name 行缺失）：fist_longrun_checkpoint",
    )
  }
  assert_true(src.contains("\"baton\": string_prop("))
  assert_true(src.contains("\"budget_delta\": number_prop("))
}

///|
/// ② 行为面：快照真落盘、路径写回任务行、budget_delta 是增量而非覆盖。
test "fist_longrun_checkpoint 行为面：落盘 + 路径回写 + 预算增量" {
  let (e, t, dir) = lc_fixture("basic")
  let done = match
    e.longrun_checkpoint(
      task_id=t.id,
      baton="{\"next\":\"继续\"}",
      budget_delta=5L,
      now="2026-12-19T01:00:00Z",
    ) {
    Ok(v) => v
    Err(err) => abort("checkpoint failed: \{err}")
  }
  // 路径带项目前缀，且快照文件真实可读
  assert_true(done.get_checkpoint_path().contains("/.fist-mbt/longrun/"))
  let body = @fs.read_file_to_string(
    done.get_checkpoint_path(),
    encoding="utf8",
  ) catch {
    _ =>
      abort(
        "快照文件读不到（落盘没发生）：" +
        done.get_checkpoint_path(),
      )
  }
  assert_true(body.contains(t.id))
  // 预算增量：7 + 5 = 12（覆盖写会得到 5，本断言即变异锁）
  assert_eq(done.get_budget_used(), 12L)
  assert_eq(done.get_last_baton(), "{\"next\":\"继续\"}")
  // 第二次 checkpoint 继续累加
  let again = match
    e.longrun_checkpoint(
      task_id=t.id,
      baton="",
      budget_delta=3L,
      now="2026-12-19T01:05:00Z",
    ) {
    Ok(v) => v
    Err(err) => abort("second checkpoint failed: \{err}")
  }
  assert_eq(again.get_budget_used(), 15L)
  // 清理：快照目录落在 temp/，跑完即删
  @fs.remove_dir(dir + "/.fist-mbt/longrun") catch {
    _ => ()
  }
  @fs.remove_dir(dir + "/.fist-mbt") catch {
    _ => ()
  }
  @fs.remove_dir(dir) catch {
    _ => ()
  }
}

///|
/// ③ 拒绝面：未知任务不写盘、不产生路径。
test "fist_longrun_checkpoint 未知任务：Err 且无副作用" {
  let (e, _, _) = lc_fixture("missing")
  match
    e.longrun_checkpoint(
      task_id="T-not-exist",
      baton="x",
      budget_delta=1L,
      now="2026-12-19T01:00:00Z",
    ) {
    Ok(_) => fail("未知任务居然 checkpoint 成功")
    Err(msg) => assert_true(msg.contains("task not found"))
  }
}
