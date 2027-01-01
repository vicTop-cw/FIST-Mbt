/// engine_chat.mbt —— 聊天群业务核心（2026-12-31 定案 M1：群登记 + 消息账本 + @ 才回裁决）。
///
/// store 层（store_chat.mbt）薄委托 + 一条纯函数裁决：`chat_resolve_mentions`
/// 是「@ 才回 + 无 @ 静默」（定案裁决 3）的服务端裁决点——白盒锁
/// engine_chat_wbtest.mbt 用变异对照锁它（@ 在场必命中 / 无 @ 空 / 边界不误报）。

///|
/// 判断字符是否属于名称字符集 `[A-Za-z0-9_-]`（与 MultiStore::safe_ns 同口径，
/// 同族守卫不设两套规则）。
fn chat_name_char(u : Int32) -> Bool {
  (u >= 48 && u <= 57) ||
  (u >= 65 && u <= 90) ||
  (u >= 97 && u <= 122) ||
  u == 45 ||
  u == 95
}

///|
/// @ 才回裁决（定案裁决 3）：扫描 content 中 `@<member>` 的**完整**出现。
/// 边界规则：@ 前一个字符与其后成员名结束处，都不许是名称字符——
/// 防 `@svc-1` 误命中 `@svc-12`、防邮箱 `foo@svc-1` 误报。
/// 返回按 members 顺序去重的命中列表；无 @ 或 @ 了非成员 ⇒ 空数组（静默）。
pub fn chat_resolve_mentions(
  content : String,
  members : Array[String],
) -> Array[String] {
  let out : Array[String] = []
  let chars = content.to_array()
  let n = chars.length()
  for member in members {
    if member == "" || out.contains(member) {
      continue
    }
    let name = member.to_array()
    let needle_len = name.length() + 1
    if needle_len > n {
      continue
    }
    let mut i = 0
    let mut hit = false
    while i + needle_len <= n && !hit {
      if chars[i].to_int() == 64 {
        let mut ok = true
        let mut k = 0
        while k < name.length() {
          if chars[i + 1 + k] != name[k] {
            ok = false
            break
          }
          k += 1
        }
        if ok {
          let front_ok = i == 0 || !chat_name_char(chars[i - 1].to_int())
          let back_ok = i + needle_len == n ||
            !chat_name_char(chars[i + needle_len].to_int())
          if front_ok && back_ok {
            hit = true
          }
        }
      }
      i += 1
    }
    if hit {
      out.push(member)
    }
  }
  out
}

///|
/// 群登记/更新（M1；仅 SQLite 后端，时间戳由调用方传入）。
pub fn FistEngine::chat_group_upsert(
  self : FistEngine,
  group_id~ : String,
  title~ : String,
  members~ : String,
  created_by~ : String,
  created_at~ : String,
  updated_at~ : String,
) -> Result[Unit, String] {
  match self.store.sqlite_store() {
    None => Err("聊天群账本仅 SQLite 后端可用")
    Some(s) =>
      s.chat_group_upsert(
        group_id~,
        title~,
        members~,
        created_by~,
        created_at~,
        updated_at~,
      )
  }
}

///|
/// 按 group_id 读取群行（不存在返回 None）。
pub fn FistEngine::chat_group_get(
  self : FistEngine,
  group_id : String,
) -> @store.ChatGroupRecord? {
  match self.store.sqlite_store() {
    None => None
    Some(s) => s.chat_group_get(group_id)
  }
}

///|
/// 全量群清单。
pub fn FistEngine::chat_group_list(
  self : FistEngine,
) -> Array[@store.ChatGroupRecord] {
  match self.store.sqlite_store() {
    None => []
    Some(s) => s.chat_group_list()
  }
}

///|
/// 写入一条群消息（delivered=mentions 非空即 1 由调用方算好传入），
/// 返回自增 msg_id（history 翻页游标）。
pub fn FistEngine::chat_message_insert(
  self : FistEngine,
  group_id~ : String,
  sender~ : String,
  content~ : String,
  mentions~ : String,
  delivered~ : Int32,
  created_at~ : String,
) -> Result[Int32, String] {
  match self.store.sqlite_store() {
    None => Err("聊天群账本仅 SQLite 后端可用")
    Some(s) =>
      s.chat_message_insert(
        group_id~,
        sender~,
        content~,
        mentions~,
        delivered~,
        created_at~,
      )
  }
}

///|
/// 群消息翻页（msg_id 升序；since_id 之后的至多 limit 条）。
pub fn FistEngine::chat_message_list(
  self : FistEngine,
  group_id~ : String,
  since_id~ : Int32,
  limit~ : Int32,
) -> Array[@store.ChatMessageRecord] {
  match self.store.sqlite_store() {
    None => []
    Some(s) => s.chat_message_list(group_id~, since_id~, limit~)
  }
}
