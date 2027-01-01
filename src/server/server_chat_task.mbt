/// server_chat_task.mbt —— 聊天消息→结构化任务两工具的可测面（2026-12-31 定案 M2）。
///
/// schema 构造、templates JSON 容错解析、任务草稿 JSON 化抽成独立函数：
/// 白盒锁 chat_task_tools_wbtest.mbt 直接锁这些函数与 server.mbt 注册块接线，
/// 工具注册体只做参数解析与委托（chat_group 族同形态）。

///|
/// chat_to_task 的 schema：group_id + content 必填；msg_id 可选（留痕关联）；
/// templates 可选（数组覆盖内置缺省模板，业务模板不硬编码进引擎）。
pub fn chat_to_task_schema() -> Json {
  schema(
    {
      "group_id": string_prop("群 id（必填，须已 chat_group_create）"),
      "content": string_prop("要转换的消息正文（必填）"),
      "msg_id": int_prop(
        "关联消息 id（可选，need_llm 留痕随行落库；直传 content 时可省）",
      ),
      "templates": array_prop(
        "模板覆盖项（可选，每项 {kind, keywords:[...], title, priority}；缺省用内置通用模板）",
      ),
    },
    ["group_id", "content"],
  )
}

///|
/// chat_struct_resolve 的 schema：pending_id + task 必填。
pub fn chat_struct_resolve_schema() -> Json {
  schema(
    {
      "pending_id": int_prop(
        "待结构化留痕 id（必填，chat_to_task 的 need_llm 回执给出）",
      ),
      "task": string_prop(
        "LLM 抽取的任务 JSON 字符串（必填，字段：title 必填非占位符、ns 必填 [A-Za-z0-9_-]、priority ∈ low/medium/high、depends_on 可选字符串数组）",
      ),
    },
    ["pending_id", "task"],
  )
}

///|
/// templates 数组容错解析（每项 {kind, keywords, title, priority}）：
/// 损坏项跳过（kind/title 缺失），keywords 非字符串元素逐项跳过，
/// priority 非法回落 medium——编排层传坏模板不炸 server。
pub fn chat_templates_parse(
  items : Array[Json],
) -> Array[@engine.ChatTaskTemplate] {
  let out : Array[@engine.ChatTaskTemplate] = []
  for item in items {
    let kind = get_str(item, "kind", default="")
    let title = get_str(item, "title", default="")
    if kind.is_empty() || title.is_empty() {
      continue
    }
    let kws : Array[String] = []
    for kw in get_array(item, "keywords") {
      match kw {
        String(s) => if !s.is_empty() { kws.push(s) }
        _ => ()
      }
    }
    let prio = get_str(item, "priority", default="medium")
    let prio2 = if prio is ("low" | "medium" | "high") {
      prio
    } else {
      "medium"
    }
    out.push(@engine.ChatTaskTemplate::{
      kind,
      keywords: kws,
      title,
      priority: prio2,
    })
  }
  out
}

///|
/// Hit 态任务草稿 JSON 化（回执组装面）。
pub fn chat_task_draft_to_json(d : @engine.ChatTaskDraft) -> Json {
  Json::object({
    "title": Json::string(d.title),
    "description": Json::string(d.description),
    "priority": Json::string(d.priority),
    "source_kind": Json::string(d.source_kind),
  })
}
