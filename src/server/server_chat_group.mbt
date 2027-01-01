/// server_chat_group.mbt —— 聊天群四工具的可测面（2026-12-31 定案 M1）。
///
/// schema 构造、members JSON 列解析、@ 才回裁决派生抽成独立函数：
/// 白盒锁 chat_group_tools_wbtest.mbt 直接锁这些函数与 server.mbt 注册块接线，
/// 工具注册体只做参数解析与委托（longrun_baton 薄壳同形态）。

///|
/// chat_group_create 的 schema：name 必填（作 group_id，经 safe_ns 消毒）。
pub fn chat_group_create_schema() -> Json {
  schema(
    {
      "name": string_prop(
        "群名（必填，作为 group_id，仅 [A-Za-z0-9_-]）",
      ),
      "title": string_prop("群标题（可选，默认取群名）"),
      "members": array_prop(
        "初始成员数组（可选，service_id / 用户名）",
      ),
      "by": string_prop("发起方身份（可选，默认 human_steward）"),
    },
    ["name"],
  )
}

///|
/// chat_group_member_add 的 schema：group_id + member 必填。
pub fn chat_group_member_add_schema() -> Json {
  schema(
    {
      "group_id": string_prop("群 id（必填，须已 chat_group_create）"),
      "member": string_prop("新成员（必填，service_id / 用户名）"),
      "by": string_prop("发起方身份（可选，默认 human_steward）"),
    },
    ["group_id", "member"],
  )
}

///|
/// chat_group_send 的 schema：group_id + sender + content 必填。
pub fn chat_group_send_schema() -> Json {
  schema(
    {
      "group_id": string_prop("群 id（必填）"),
      "sender": string_prop(
        "发送者（必填，user:<名> / agent:<service_id>）",
      ),
      "content": string_prop(
        "消息正文（必填；@<成员> 点名须成员在群内，无 @ 即静默）",
      ),
    },
    ["group_id", "sender", "content"],
  )
}

///|
/// chat_group_history 的 schema：group_id 必填；since_id/limit 翻页。
pub fn chat_group_history_schema() -> Json {
  schema(
    {
      "group_id": string_prop("群 id（必填）"),
      "since_id": int_prop(
        "翻页游标（可选，返回 msg_id > since_id 的消息，默认 0=从头）",
      ),
      "limit": int_prop("单页上限（可选，默认 50，1~500）"),
    },
    ["group_id"],
  )
}

///|
/// members JSON 列解析（容错：空串/非法 JSON/非数组 ⇒ 空数组；数组里
/// 非字符串元素逐项跳过——账本列损坏不炸 server，可经 member_add 重建）。
pub fn chat_members_parse(members_json : String) -> Array[String] {
  let out : Array[String] = []
  if members_json.is_empty() {
    return out
  }
  let parsed = @mcp.parse_json(members_json) catch { _ => return out }
  match parsed {
    Array(items) =>
      for item in items {
        match item {
          String(s) => if s != "" { out.push(s) }
          _ => ()
        }
      }
    _ => ()
  }
  out
}

///|
/// @ 才回裁决的落库影子（定案裁决 3）：mentions 非空 ⇒ 1，否则 0
/// （无 @ 静默行在回放时可按 delivered=0 过滤；广播/熔断通知不走本通道）。
pub fn chat_delivered(mentions : Array[String]) -> Int32 {
  if mentions.length() > 0 {
    1
  } else {
    0
  }
}
