/// store_chat.mbt —— 聊天群账本（2026-12-31 定案 M1：群登记 + 消息账本）。
///
/// 两张表：`chat_groups`（群登记，members 为 JSON 数组列）、
/// `chat_messages`（消息账本，msg_id 自增 = history 翻页游标）。
/// @ 才回裁决（定案裁决 3）在 engine 层 `chat_resolve_mentions` 纯函数；
/// 本文件只管行读写，时间戳一律由调用方传入（与 agent_service 族同纪律）。

///|
/// `chat_groups` 表的一行。`members` 为 JSON 数组文本（服务端解析/追加）。
pub struct ChatGroupRecord {
  group_id : String
  title : String
  members : String
  created_by : String
  created_at : String
  updated_at : String
}

///|
/// `chat_messages` 表的一行。`mentions` 为 JSON 数组文本（解析出的 @ 目标）；
/// `delivered` = mentions 非空即 1（无 @ 静默裁决的落库影子，供回放过滤）。
pub struct ChatMessageRecord {
  msg_id : Int32
  group_id : String
  sender : String
  content : String
  mentions : String
  delivered : Int32
  created_at : String
}

///|
/// 登记/更新群行（幂等 UPSERT：已存在则整行覆盖，created_by/created_at 由
/// 调用方保留原值——create 语义在 server 层先 get 拒绝重建）。
pub fn SqliteStore::chat_group_upsert(
  self : SqliteStore,
  group_id~ : String,
  title~ : String,
  members~ : String,
  created_by~ : String,
  created_at~ : String,
  updated_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO chat_groups (group_id, title, members, created_by, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(group_id) DO UPDATE SET title=excluded.title, members=excluded.members, created_by=excluded.created_by, created_at=excluded.created_at, updated_at=excluded.updated_at"
      match db.prepare(sql) {
        None => Err("chat_group_upsert prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, group_id)),
            ),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, title))),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, members)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_by)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, updated_at)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("chat_group_upsert execute failed")
          }
        }
      }
    }
  }
}

///|
/// 按 group_id 读取群行（不存在返回 None）。
pub fn SqliteStore::chat_group_get(
  self : SqliteStore,
  group_id : String,
) -> ChatGroupRecord? {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT group_id, title, members, created_by, created_at, updated_at FROM chat_groups WHERE group_id = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, group_id)),
            ),
          )
          if stmt.step() {
            let rec = ChatGroupRecord::{
              group_id: str_from_bytes(stmt.column_text(0)),
              title: str_from_bytes(stmt.column_text(1)),
              members: str_from_bytes(stmt.column_text(2)),
              created_by: str_from_bytes(stmt.column_text(3)),
              created_at: str_from_bytes(stmt.column_text(4)),
              updated_at: str_from_bytes(stmt.column_text(5)),
            }
            stmt.finalize()
            Some(rec)
          } else {
            stmt.finalize()
            None
          }
        }
      }
    }
  }
}

///|
/// 全量群清单（group_id 升序）。
pub fn SqliteStore::chat_group_list(
  self : SqliteStore,
) -> Array[ChatGroupRecord] {
  let out : Array[ChatGroupRecord] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT group_id, title, members, created_by, created_at, updated_at FROM chat_groups ORDER BY group_id"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(ChatGroupRecord::{
              group_id: str_from_bytes(stmt.column_text(0)),
              title: str_from_bytes(stmt.column_text(1)),
              members: str_from_bytes(stmt.column_text(2)),
              created_by: str_from_bytes(stmt.column_text(3)),
              created_at: str_from_bytes(stmt.column_text(4)),
              updated_at: str_from_bytes(stmt.column_text(5)),
            })
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 写入一条群消息并回读自增 msg_id（AUTOINCREMENT 全表单调，MAX 即刚插的行）。
pub fn SqliteStore::chat_message_insert(
  self : SqliteStore,
  group_id~ : String,
  sender~ : String,
  content~ : String,
  mentions~ : String,
  delivered~ : Int32,
  created_at~ : String,
) -> Result[Int32, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO chat_messages (group_id, sender, content, mentions, delivered, created_at) VALUES (?, ?, ?, ?, ?, ?)"
      match db.prepare(sql) {
        None => Err("chat_message_insert prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, group_id)),
            ),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, sender))),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, content)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, mentions)),
            ),
          )
          ignore(stmt.bind(5, @sqlite.SqlValue::Int(delivered)))
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if !ok {
            return Err("chat_message_insert execute failed")
          }
          match db.prepare("SELECT MAX(msg_id) FROM chat_messages") {
            None => Err("chat_message_insert 回读 msg_id 失败")
            Some(stmt2) => {
              let id = if stmt2.step() { stmt2.column_int(0) } else { 0 }
              stmt2.finalize()
              Ok(id)
            }
          }
        }
      }
    }
  }
}

///|
/// 群消息翻页（msg_id 升序）：`since_id` 之后的至多 `limit` 条（游标翻页，
/// 与 ops_commissar 的 since_seq 同形态；msg_id > since_id=0 即从头）。
pub fn SqliteStore::chat_message_list(
  self : SqliteStore,
  group_id~ : String,
  since_id~ : Int32,
  limit~ : Int32,
) -> Array[ChatMessageRecord] {
  let out : Array[ChatMessageRecord] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT msg_id, group_id, sender, content, mentions, delivered, created_at FROM chat_messages WHERE group_id = ? AND msg_id > ? ORDER BY msg_id ASC LIMIT ?"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, group_id)),
            ),
          )
          ignore(stmt.bind(2, @sqlite.SqlValue::Int(since_id)))
          ignore(stmt.bind(3, @sqlite.SqlValue::Int(limit)))
          while stmt.step() {
            out.push(ChatMessageRecord::{
              msg_id: stmt.column_int(0),
              group_id: str_from_bytes(stmt.column_text(1)),
              sender: str_from_bytes(stmt.column_text(2)),
              content: str_from_bytes(stmt.column_text(3)),
              mentions: str_from_bytes(stmt.column_text(4)),
              delivered: stmt.column_int(5),
              created_at: str_from_bytes(stmt.column_text(6)),
            })
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}
