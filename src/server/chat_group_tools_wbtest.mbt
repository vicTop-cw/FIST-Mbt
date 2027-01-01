/// chat_group_tools_wbtest.mbt —— 聊天群四工具薄壳锁（2026-12-31 定案 M1）。
///
/// 不启动真实 MCP 服务：直接测 schema/回执纯函数，并切出 server.mbt 的真实
/// 注册块（判例-29 实现路径格：直接断言注册体里机制还在——schema 函数被引用、
/// @ 裁决真接在 send 落库路径上、翻页真接 store）。
/// 变异对照纪律（判例-30）：块扫描跳过注释行，needle 只算真实注册体证据；
/// 注册块被删 ⇒ in_block 断言当场 abort。

///|
fn chat_scan_tool_block(src : String, tool_line : String) -> String {
  let mut in_block = false
  let mut code = ""
  for raw_line in src.split("\n") {
    let line = raw_line.trim().to_owned()
    if !in_block {
      if line == tool_line {
        in_block = true
      }
      continue
    }
    if line.has_prefix("s1 = instrumented_tool(") {
      break
    }
    // 注释里出现同样的调用名不算实现证据（判例-30）。
    if line.has_prefix("///") || line.has_prefix("//") {
      continue
    }
    code = code + line + "\n"
  }
  if !in_block {
    abort("chat_group 注册块没找到：" + tool_line)
  }
  code
}

///|
fn chat_read_server_src() -> String {
  @fs.read_file_to_string("src/server/server.mbt", encoding="utf8") catch {
    _ => abort("读不到 src/server/server.mbt")
  }
}

///|
test "chat_group_create schema: required 仅 name，四属性齐全" {
  let required = schema_required(chat_group_create_schema())
  assert_eq(required, ["name"])
  let props = schema_properties(chat_group_create_schema())
  assert_eq(props.length(), 4)
  for key in ["name", "title", "members", "by"] {
    assert_true(props.contains(key))
  }
}

///|
test "chat_group_member_add schema: group_id + member 必填" {
  let required = schema_required(chat_group_member_add_schema())
  assert_eq(required, ["group_id", "member"])
  let props = schema_properties(chat_group_member_add_schema())
  assert_eq(props.length(), 3)
  assert_true(props.contains("by"))
}

///|
test "chat_group_send schema: group_id/sender/content 三必填" {
  let required = schema_required(chat_group_send_schema())
  assert_eq(required, ["group_id", "sender", "content"])
  let props = schema_properties(chat_group_send_schema())
  assert_eq(props.length(), 3)
}

///|
test "chat_group_history schema: group_id 必填，since_id/limit 可选" {
  let required = schema_required(chat_group_history_schema())
  assert_eq(required, ["group_id"])
  let props = schema_properties(chat_group_history_schema())
  assert_eq(props.length(), 3)
  for key in ["since_id", "limit"] {
    assert_true(props.contains(key))
  }
}

///|
test "chat_members_parse: 容错解析（损坏列不炸 server）" {
  assert_eq(chat_members_parse("").length(), 0)
  assert_eq(chat_members_parse("not json").length(), 0)
  assert_eq(chat_members_parse("{\"a\":1}").length(), 0)
  // 数组里混入非字符串元素 ⇒ 逐项跳过
  let mixed = chat_members_parse("[1,\"svc-1\",true]")
  assert_eq(mixed.length(), 1)
  assert_eq(mixed[0], "svc-1")
  // 空字符串成员剔除
  let clean = chat_members_parse("[\"svc-1\",\"\",\"svc-2\"]")
  assert_eq(clean.length(), 2)
  assert_eq(clean[0], "svc-1")
  assert_eq(clean[1], "svc-2")
}

///|
test "chat_delivered: mentions 非空 ⇒ 1（@ 才回落库影子）" {
  assert_eq(chat_delivered([]), 0)
  assert_eq(chat_delivered(["svc-1"]), 1)
  assert_eq(chat_delivered(["svc-1", "svc-2"]), 1)
}

///|
test "chat_group tools: create/member_add 注册块接线锁" {
  let src = chat_read_server_src()
  let create_block = chat_scan_tool_block(src, "\"chat_group_create\",")
  for
    needle in [
      "chat_group_create_schema()", "@store.MultiStore::safe_ns(name)", "engine.chat_group_get(group_id)",
      "engine.chat_group_upsert(", "ab_to_json(member_arr)",
    ] {
    if !create_block.contains(needle) {
      abort("chat_group_create 注册块缺少实现路径：" + needle)
    }
  }
  let add_block = chat_scan_tool_block(src, "\"chat_group_member_add\",")
  for
    needle in [
      "chat_group_member_add_schema()", "chat_members_parse(rec.members)", "members_arr.push(member)",
      "engine.chat_group_upsert(",
    ] {
    if !add_block.contains(needle) {
      abort("chat_group_member_add 注册块缺少实现路径：" + needle)
    }
  }
}

///|
test "chat_group tools: send/history 注册块接线锁（@ 裁决真接落库路径）" {
  let src = chat_read_server_src()
  let send_block = chat_scan_tool_block(src, "\"chat_group_send\",")
  for
    needle in [
      "chat_group_send_schema()", "@engine.chat_resolve_mentions(", "chat_delivered(mentions)",
      "engine.chat_message_insert(", "ab_to_json(mentions)",
    ] {
    if !send_block.contains(needle) {
      abort("chat_group_send 注册块缺少实现路径：" + needle)
    }
  }
  let hist_block = chat_scan_tool_block(src, "\"chat_group_history\",")
  for
    needle in [
      "chat_group_history_schema()", "engine.chat_group_get(group_id)", "engine.chat_message_list(",
      "chat_members_parse(m.mentions)",
    ] {
    if !hist_block.contains(needle) {
      abort("chat_group_history 注册块缺少实现路径：" + needle)
    }
  }
}
