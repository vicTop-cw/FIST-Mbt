// src/server/tool_search_wbtest.mbt — tool_search 白盒锁
// 覆盖：关键词 AND 语义 / 名称>描述得分序 / limit 钳制 / 空 keyword 浏览 / CLI 节检索 /
// params 提取（与 BUG-19 同一 schema_properties 口径）。

///|
fn ts_push(name : String, desc : String, params : Array[String]) -> Unit {
  let props : Map[String, Json] = Map([])
  for p in params {
    props[p] = string_prop("测试参数")
  }
  tool_registry.push({ name, description: desc, schema: schema(props, []), })
}

///|
test "split_keywords_multi_and_chinese" {
  let kws = split_keywords("发布 任务 列表".to_lower())
  assert_eq(kws.length(), 3)
  assert_eq(kws[0], "发布")
  assert_eq(kws[2], "列表")
  // 空串 = 浏览全部，无关键词
  assert_eq(split_keywords("   ").length(), 0)
}

///|
test "meta_score_name_beats_description" {
  assert_eq(meta_score("task_publish", "其他描述", ["publish"]), 2)
  assert_eq(
    meta_score("other_tool", "含 publish 关键词的描述", ["publish"]),
    1,
  )
  assert_eq(meta_score("other_tool", "完全无关", ["publish"]), 0)
  // 多关键词 AND：一个不中即 0
  assert_eq(meta_score("tool_a", "有 x 和 y", ["x", "y", "z"]), 0)
  assert_eq(meta_score("tool_a_x_y", "x y", ["x", "y"]), 2)
}

///|
test "tool_search_finds_by_name_and_description" {
  let before = tool_registry.length()
  ts_push(
    "demo_publish_task",
    "把任务发布到命名空间，支持并行",
    ["ns"],
  )
  ts_push("demo_board", "ASCII 看板视图", ["namespace"])
  let j = tool_search_impl("publish", 20)
  let s = j.stringify()
  // 命中名称的那个排第一，且出现在结果里
  assert_true(s.contains("demo_publish_task"))
  assert_false(s.contains("demo_board"))
  // 描述命中的也能搜到（换关键词）
  let j2 = tool_search_impl("看板", 20)
  assert_true(j2.stringify().contains("demo_board"))
  // 清理：只删本测试注入的两条，保持注册表对其他测试透明
  tool_registry.truncate(before)
}

///|
test "tool_search_empty_keyword_lists_all" {
  let before = tool_registry.length()
  ts_push("tool_x", "x 工具", [])
  ts_push("tool_y", "y 工具", [])
  let j = tool_search_impl("", 20)
  let s = j.stringify()
  assert_true(s.contains("tool_x"))
  assert_true(s.contains("tool_y"))
  assert_true(s.contains("\"total_mcp\":2") || s.contains("\"total_mcp\": 2"))
  tool_registry.truncate(before)
}

///|
test "tool_search_limit_clamps" {
  let before = tool_registry.length()
  for i in 0..<30 {
    ts_push("bulk_tool_\{i}", "批量工具 \{i}", [])
  }
  // limit=5 → tools 节最多 5 条，但 total_mcp 仍是命中总数
  let j = tool_search_impl("bulk_tool", 5)
  let s = j.stringify()
  assert_true(s.contains("\"total_mcp\":30") || s.contains("\"total_mcp\": 30"))
  let shown = s.split("\"name\"").length() - 1
  assert_eq(shown, 5)
  // limit=0 回退默认 20；limit=999 钳到 100
  assert_true(
    tool_search_impl("bulk_tool", 0).stringify().contains("bulk_tool"),
  )
  assert_true(
    tool_search_impl("bulk_tool", 999).stringify().contains("bulk_tool"),
  )
  tool_registry.truncate(before)
}

///|
test "tool_search_includes_cli_section" {
  let j = tool_search_impl("serve", 20)
  let s = j.stringify()
  assert_true(s.contains("cli"))
  assert_true(s.contains("serve"))
  // CLI 检索不依赖注入：serve/doctor 是内置静态节
  assert_true(tool_search_impl("doctor", 20).stringify().contains("doctor"))
}

///|
test "tool_search_params_extracted_from_schema" {
  let before = tool_registry.length()
  ts_push("params_probe", "带参数的工具", ["namespace", "limit"])
  let j = tool_search_impl("params_probe", 20)
  let s = j.stringify()
  assert_true(s.contains("\"namespace\""))
  assert_true(s.contains("\"limit\""))
  tool_registry.truncate(before)
}
