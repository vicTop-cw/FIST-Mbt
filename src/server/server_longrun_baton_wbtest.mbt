/// server_longrun_baton_wbtest.mbt —— T0r4 MCP `fist_longrun_baton` 薄壳锁。
///
/// 不启动真实 MCP 服务：直接测 schema/回执纯函数，并切出本工具的真实注册块，
/// 锁定 engine 调用、ns 路由、ACL、成功审计与 duplicate 不审计的分支。

///|
fn lbt_task() -> @core.Task {
  @core.Task::new(
    id="T-LB-SERVER",
    project_dir="",
    description="server receipt fixture",
    created_at="2026-12-03T00:00:00Z",
    checkpoint_path="/virtual/checkpoint.json",
    last_baton="{\"format\":\"fist-longrun-baton-v1\"}",
    budget_used=9L,
    idempotency_keys=["baton-server-1"],
  )
}

///|
fn lbt_obj(j : Json) -> Map[String, Json] {
  match j {
    Object(m) => m
    _ => abort("期望 JSON object")
  }
}

///|
fn lbt_bool(m : Map[String, Json], key : String) -> Bool {
  match m.get(key) {
    Some(True) => true
    Some(False) => false
    _ => abort("字段不是 boolean：" + key)
  }
}

///|
test "fist_longrun_baton: schema requires task_id and baton_json only" {
  let required = schema_required(longrun_baton_schema())
  assert_eq(required, ["task_id", "baton_json"])
  let props = schema_properties(longrun_baton_schema())
  assert_eq(props.length(), 4)
  for key in ["task_id", "baton_json", "namespace", "agent"] {
    assert_true(props.contains(key))
  }
}

///|
test "fist_longrun_baton: receipt exposes duplicate/idempotent_replay and task" {
  let t = lbt_task()
  for duplicate in [false, true] {
    let m = lbt_obj(longrun_baton_receipt(t, duplicate, "baton-server-1"))
    assert_eq(m.get("task_id"), Some(Json::string("T-LB-SERVER")))
    assert_eq(m.get("idempotency_key"), Some(Json::string("baton-server-1")))
    assert_eq(lbt_bool(m, "duplicate"), duplicate)
    assert_eq(lbt_bool(m, "idempotent_replay"), duplicate)
    let task = lbt_obj(m.get("task").unwrap())
    match task.get("id") {
      Some(String(id)) => assert_eq(id, "T-LB-SERVER")
      _ => abort("回执 task.id 缺失")
    }
    match task.get("checkpoint_path") {
      Some(String(path)) => assert_eq(path, "/virtual/checkpoint.json")
      _ => abort("回执 task.checkpoint_path 缺失")
    }
    match task.get("budget_used") {
      Some(Number(n, ..)) => assert_eq(n.to_int64(), 9L)
      _ => abort("回执 task.budget_used 缺失")
    }
  }
}

///|
test "fist_longrun_baton: registration wires engine, ACL and non-duplicate audit" {
  let src = @fs.read_file_to_string("src/server/server.mbt", encoding="utf8") catch {
    _ => abort("读不到 src/server/server.mbt")
  }
  let mut in_block = false
  let mut code = ""
  for raw_line in src.split("\n") {
    let line = raw_line.trim().to_owned()
    if !in_block {
      if line.contains("\"fist_longrun_baton\",") {
        in_block = true
      }
      continue
    }
    if line.has_prefix("s1 = instrumented_tool(") {
      break
    }
    // 注释里出现同样的调用名不算实现证据。
    if line.has_prefix("///") || line.has_prefix("//") {
      continue
    }
    code = code + line + "\n"
  }
  assert_true(in_block)
  let audit_inside_non_duplicate = "if !duplicate {\n" +
    "task_event_log(t.ns, task_id, \"longrun_batoned\", who.raw, \"\", ts)\n" +
    "}"
  for
    needle in [
      "engine_for_ns(ns)", "let who = acl_claim_identity(agent, agent)", "agent_write_gate(eng, who, ns)",
      "eng.longrun_baton(task_id~, baton_json~, now=ts)", audit_inside_non_duplicate,
      "Err(e) => Err(@mcp_types.ToolError(e))", "longrun_baton_receipt(t, duplicate, key).stringify()",
    ] {
    if !code.contains(needle) {
      abort("fist_longrun_baton 注册块缺少实现路径：" + needle)
    }
  }
}
