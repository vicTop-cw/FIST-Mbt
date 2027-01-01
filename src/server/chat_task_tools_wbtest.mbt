/// chat_task_tools_wbtest.mbt —— 聊天任务两工具薄壳锁（2026-12-31 定案 M2）。
///
/// 不启动真实 MCP 服务：直接测 schema/解析纯函数，并切出 server.mbt 的真实
/// 注册块（判例-29 实现路径格：直接断言注册体里机制还在——schema 函数被引用、
/// need_llm 真写待结构化留痕、回填真过格式校验）。
/// 复用 chat_group_tools_wbtest.mbt 的块扫描 helper（同包共享，跳注释行判例-30）。

///|
test "chat_to_task schema: required group_id+content，四属性齐全" {
  let required = schema_required(chat_to_task_schema())
  assert_eq(required, ["group_id", "content"])
  let props = schema_properties(chat_to_task_schema())
  assert_true(props.contains("group_id"))
  assert_true(props.contains("content"))
  assert_true(props.contains("msg_id"))
  assert_true(props.contains("templates"))
}

///|
test "chat_struct_resolve schema: required pending_id+task，两属性齐全" {
  let required = schema_required(chat_struct_resolve_schema())
  assert_eq(required, ["pending_id", "task"])
  let props = schema_properties(chat_struct_resolve_schema())
  assert_true(props.contains("pending_id"))
  assert_true(props.contains("task"))
}

///|
test "chat_templates_parse: 容错解析（坏项跳过/keywords 逐项跳/priority 回落）" {
  let raw = @mcp.parse_json(
    "[{\"kind\":\"t1\",\"keywords\":[\"部署\",\"x\",5],\"title\":\"部署发布\",\"priority\":\"urgent\"},{\"kind\":\"\"},{\"title\":\"缺 kind\"},{\"kind\":\"t2\",\"keywords\":[],\"title\":\"T2\"}]",
  ) catch {
    _ => abort("测试夹具 JSON 必须合法")
  }
  match raw {
    Array(items) => {
      let got = chat_templates_parse(items)
      // 坏项（缺 kind / 缺 title）跳过：剩 t1 与 t2 两条
      assert_eq(got.length(), 2)
      assert_eq(got[0].kind, "t1")
      assert_eq(got[0].title, "部署发布")
      // keywords 非字符串元素逐项跳过：5 被跳，剩 2 个
      assert_eq(got[0].keywords.length(), 2)
      assert_eq(got[0].keywords[0], "部署")
      // priority 非法回落 medium（绝不带坏档位进引擎）
      assert_eq(got[0].priority, "medium")
      assert_eq(got[1].kind, "t2")
      assert_eq(got[1].priority, "medium")
    }
    _ => abort("夹具应为 JSON 数组")
  }
}

///|
test "chat_task_draft_to_json: 四键齐全且值对（经内置模板真算 Hit）" {
  match
    @engine.chat_to_task(
      content="帮我部署到生产环境",
      templates=@engine.chat_default_templates(),
    ) {
    @engine.ChatTaskHit(d) => {
      let j = chat_task_draft_to_json(d)
      assert_eq(get_str(j, "title", default=""), "部署发布")
      assert_eq(
        get_str(j, "description", default=""),
        "帮我部署到生产环境",
      )
      assert_eq(get_str(j, "priority", default=""), "medium")
      assert_eq(get_str(j, "source_kind", default=""), "deploy")
    }
    _ => abort("内置模板「部署」必须命中 deploy")
  }
}

///|
test "chat_to_task 注册块接线（判例-29 实现路径格）" {
  let src = chat_read_server_src()
  let block = chat_scan_tool_block(src, "\"chat_to_task\",")
  for
    needle in [
      "chat_to_task_schema()", "@engine.chat_to_task(", "engine.chat_pending_insert(",
      "chat_templates_parse(", "@engine.chat_default_templates()",
    ] {
    if !block.contains(needle) {
      abort("chat_to_task 注册块缺少实现路径：" + needle)
    }
  }
}

///|
test "chat_struct_resolve 注册块接线（判例-29 实现路径格）" {
  let src = chat_read_server_src()
  let block = chat_scan_tool_block(src, "\"chat_struct_resolve\",")
  for
    needle in [
      "chat_struct_resolve_schema()", "@engine.chat_struct_validate(", "engine.chat_pending_get(",
      "engine.chat_pending_mark(", "@mcp.parse_json(task_str)",
    ] {
    if !block.contains(needle) {
      abort("chat_struct_resolve 注册块缺少实现路径：" + needle)
    }
  }
}
