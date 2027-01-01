/// engine_chat_task.mbt —— 聊天消息 → 结构化任务转换层（2026-12-31 定案 M2）。
///
/// `chat_to_task` 是模板路由三态纯函数（定案裁决 4 混合转换的「模板路由」半）：
/// 唯一模板命中 ⇒ 确定性任务草稿；未命中 ⇒ LLM 抽取提示（编排层执行 LLM 兜底，
/// server 无出网）；多模板命中 ⇒ 歧义态，绝不静默降级成空任务。
/// `chat_struct_validate` 是抽取回填前的格式校验层（入池前校验；
/// 入池后 claim→execute 链由既有 `audit_execute_gate` 预执行审计门兜底）。
/// 模板表由调用方注入（编排层自定义业务模板）；`chat_default_templates` 只给
/// 少量通用缺省——业务模板不硬编码进引擎（定案裁决 2 精神）。

///|
/// 模板路由条目：`keywords` 任一命中（大小写不敏感包含）即算该模板命中。
/// pub(all)：server 层 chat_templates_parse 需要跨包构造（只读类型不可建值）。
pub(all) struct ChatTaskTemplate {
  kind : String
  keywords : Array[String]
  title : String
  priority : String
}

///|
/// 模板命中产出的确定性任务草稿（供编排层走 publish 入池前的组装面）。
pub struct ChatTaskDraft {
  title : String
  description : String
  priority : String
  source_kind : String
}

///|
/// 转换三态：命中 / 需 LLM 抽取（带提示原文）/ 歧义（命中模板 title 列表）。
pub enum ChatTaskVerdict {
  ChatTaskHit(ChatTaskDraft)
  ChatTaskNeedLlm(String)
  ChatTaskAmbiguous(Array[String])
}

///|
/// 抽取回填的合法档位（与任务池 publish 面的优先级枚举同口径）。
fn chat_priority_valid(priority : String) -> Bool {
  priority is ("low" | "medium" | "high")
}

///|
/// 模板路由三态（纯函数，不外呼）。关键词大小写不敏感；
/// 每模板任一关键词命中即算命中该模板；命中数决定三态。
pub fn chat_to_task(
  content~ : String,
  templates~ : Array[ChatTaskTemplate],
) -> ChatTaskVerdict {
  let lowered = content.to_lower()
  let hit_titles : Array[String] = []
  let mut first_draft : ChatTaskDraft? = None
  for t in templates {
    let mut matched = false
    for kw in t.keywords {
      if lowered.contains(kw.to_lower()) {
        matched = true
        break
      }
    }
    if matched {
      hit_titles.push(t.title)
      if first_draft is None {
        first_draft = Some(ChatTaskDraft::{
          title: t.title,
          description: content,
          priority: t.priority,
          source_kind: t.kind,
        })
      }
    }
  }
  if hit_titles.length() == 1 {
    match first_draft {
      Some(d) => ChatTaskHit(d)
      // 单命中时 first_draft 必为 Some（push 与赋值同轮），此支只为穷尽匹配。
      None => ChatTaskNeedLlm("模板状态损坏：命中但无草稿")
    }
  } else if hit_titles.length() > 1 {
    ChatTaskAmbiguous(hit_titles)
  } else {
    ChatTaskNeedLlm(
      "未命中模板路由。请用 LLM 从消息抽取任务 JSON（字段：title 必填非占位符、priority ∈ low/medium/high、ns 目标池名、depends_on 可选字符串数组），消息原文：" +
      content,
    )
  }
}

///|
/// 抽取回填前的格式校验（入池前层）：title 非空且非占位符（与 audit_execute_gate
/// 同口径：placeholder_normalize + 同词表，整串等于占位符才拒）、priority ∈
/// 合法档位、ns 非空且过 safe_ns 字符集。错误消息精确到字段，供回执直出。
pub fn chat_struct_validate(
  title~ : String,
  ns~ : String,
  priority~ : String,
) -> Result[Unit, String] {
  let trimmed = title.trim().to_owned()
  if trimmed.is_empty() {
    return Err("校验失败：title 为空")
  }
  let stripped = placeholder_normalize(trimmed)
  let placeholder_words : Array[String] = [
    "done", "完成", "ok", "yes", "通过", "finished",
  ]
  for w in placeholder_words {
    if stripped == w {
      return Err(
        "校验失败：title 是占位符 [" +
        trimmed +
        "]，请写清任务名",
      )
    }
  }
  if !chat_priority_valid(priority) {
    return Err(
      "校验失败：priority 必须是 low/medium/high，收到 [" +
      priority +
      "]",
    )
  }
  let ns_trimmed = ns.trim().to_owned()
  if ns_trimmed.is_empty() {
    return Err("校验失败：ns 为空")
  }
  for ch in ns_trimmed {
    if !chat_name_char(ch.to_int()) {
      return Err(
        "校验失败：ns 含非法字符（仅允许 A-Z a-z 0-9 _ -），收到 [" +
        ns_trimmed +
        "]",
      )
    }
  }
  Ok(())
}

///|
/// 内置通用缺省模板（少量、通用；业务模板由编排层经 templates 参数注入覆盖）。
pub fn chat_default_templates() -> Array[ChatTaskTemplate] {
  [
    ChatTaskTemplate::{
      kind: "bugfix",
      keywords: ["bug", "报错", "缺陷", "崩溃", "异常"],
      title: "修复缺陷",
      priority: "high",
    },
    ChatTaskTemplate::{
      kind: "deploy",
      keywords: ["部署", "上线", "deploy", "release"],
      title: "部署发布",
      priority: "medium",
    },
    ChatTaskTemplate::{
      kind: "review",
      keywords: ["评审", "review", "审阅"],
      title: "代码评审",
      priority: "medium",
    },
    ChatTaskTemplate::{
      kind: "decompose",
      keywords: ["拆解", "拆分", "子任务"],
      title: "任务拆解",
      priority: "low",
    },
  ]
}

///|
/// 待结构化留痕登记（M2 薄委托；仅 SQLite 后端，时间戳由调用方传入），
/// 返回自增 pending_id（回填翻页游标）。
pub fn FistEngine::chat_pending_insert(
  self : FistEngine,
  group_id~ : String,
  msg_id~ : Int32,
  hint~ : String,
  created_at~ : String,
) -> Result[Int32, String] {
  match self.store.sqlite_store() {
    None => Err("聊天群账本仅 SQLite 后端可用")
    Some(s) => s.chat_pending_insert(group_id~, msg_id~, hint~, created_at~)
  }
}

///|
/// 按 pending_id 读取留痕行（不存在返回 None）。
pub fn FistEngine::chat_pending_get(
  self : FistEngine,
  pending_id : Int32,
) -> @store.ChatPendingStructRecord? {
  match self.store.sqlite_store() {
    None => None
    Some(s) => s.chat_pending_get(pending_id)
  }
}

///|
/// 留痕清单（status 空串 = 全部）。
pub fn FistEngine::chat_pending_list(
  self : FistEngine,
  status~ : String,
) -> Array[@store.ChatPendingStructRecord] {
  match self.store.sqlite_store() {
    None => []
    Some(s) => s.chat_pending_list(status~)
  }
}

///|
/// 标记留痕终态（structured / discarded）：回填成功记 task_title。
pub fn FistEngine::chat_pending_mark(
  self : FistEngine,
  pending_id~ : Int32,
  status~ : String,
  task_title~ : String,
  resolved_at~ : String,
) -> Result[Unit, String] {
  match self.store.sqlite_store() {
    None => Err("聊天群账本仅 SQLite 后端可用")
    Some(s) =>
      s.chat_pending_mark(pending_id~, status~, task_title~, resolved_at~)
  }
}
