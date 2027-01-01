/// engine_chat_task_wbtest.mbt —— chat_to_task 三态 + chat_struct_validate 白盒锁
/// （2026-12-31 定案 M2）。
///
/// 为什么锁这些点：模板路由三态是 M2 的行为契约——唯一命中必须产出确定性草稿、
/// 未命中必须带原文走 LLM 提示、多命中必须显式歧义（绝不静默降级成空任务）；
/// chat_struct_validate 是入池前格式校验层，占位符口径必须与 audit_execute_gate
/// 一致（整串等于才拒，不是 contains——否则「done x」这类合法任务名被误拒）。

///|
test "chat_to_task: 唯一命中 ⇒ Hit（草稿四字段齐）" {
  let tpl = [
    ChatTaskTemplate::{
      kind: "t1",
      keywords: ["部署"],
      title: "部署发布",
      priority: "medium",
    },
  ]
  match chat_to_task(content="帮我部署到生产环境", templates=tpl) {
    ChatTaskHit(d) => {
      assert_eq(d.title, "部署发布")
      assert_eq(d.description, "帮我部署到生产环境")
      assert_eq(d.priority, "medium")
      assert_eq(d.source_kind, "t1")
    }
    _ => fail("关键词命中必须产出 Hit")
  }
}

///|
test "chat_to_task: 未命中 ⇒ NeedLLM（hint 带抽取字段说明与消息原文）" {
  let tpl = [
    ChatTaskTemplate::{
      kind: "t1",
      keywords: ["部署"],
      title: "部署发布",
      priority: "medium",
    },
  ]
  match chat_to_task(content="今天天气不错", templates=tpl) {
    ChatTaskNeedLlm(hint) => {
      assert_true(hint.contains("未命中模板路由"))
      assert_true(hint.contains("title"))
      assert_true(hint.contains("priority"))
      assert_true(hint.contains("今天天气不错"))
    }
    _ => fail("未命中必须走 LLM 提示，绝不静默产出空任务")
  }
}

///|
test "chat_to_task: 多模板命中 ⇒ Ambiguous（显式歧义，不产出草稿）" {
  let tpl = [
    ChatTaskTemplate::{
      kind: "t1",
      keywords: ["bug"],
      title: "修复缺陷",
      priority: "high",
    },
    ChatTaskTemplate::{
      kind: "t2",
      keywords: ["部署"],
      title: "部署发布",
      priority: "medium",
    },
  ]
  match
    chat_to_task(
      content="这个 bug 需要部署到环境里复现",
      templates=tpl,
    ) {
    ChatTaskAmbiguous(titles) => {
      assert_eq(titles.length(), 2)
      assert_true(titles.contains("修复缺陷"))
      assert_true(titles.contains("部署发布"))
    }
    _ => fail("多命中必须显式歧义，绝不静默挑一个")
  }
}

///|
test "chat_to_task: 关键词大小写不敏感（变异对照）+ 无关词不误报" {
  let tpl = [
    ChatTaskTemplate::{
      kind: "t1",
      keywords: ["Deploy"],
      title: "部署发布",
      priority: "medium",
    },
  ]
  // 变异对照：命中逻辑若没做 to_lower，此格必红
  match chat_to_task(content="please deploy now", templates=tpl) {
    ChatTaskHit(d) => assert_eq(d.title, "部署发布")
    _ => fail("关键词匹配必须大小写不敏感")
  }
  // 负样本：完全不含关键词子串的内容不误报
  match chat_to_task(content="nothing here matches", templates=tpl) {
    ChatTaskNeedLlm(_) => ()
    _ => fail("不含关键词子串的内容不应命中 Deploy 模板")
  }
}

///|
test "chat_to_task: 内置缺省模板表冒烟（4 条 + bugfix 关键词命中）" {
  let tpl = chat_default_templates()
  assert_eq(tpl.length(), 4)
  match chat_to_task(content="线上报错了，帮看看", templates=tpl) {
    ChatTaskHit(d) => {
      assert_eq(d.source_kind, "bugfix")
      assert_eq(d.priority, "high")
    }
    _ => fail("「报错」必须命中内置 bugfix 模板")
  }
}

///|
test "chat_struct_validate: 合法输入通过（六格校验的绿面）" {
  assert_eq(
    chat_struct_validate(
      title="修复登录超时",
      ns="dev-1_x",
      priority="high",
    ),
    Ok(()),
  )
}

///|
test "chat_struct_validate: title 空 / 占位符（trim 后整串口径）被拒" {
  match chat_struct_validate(title="", ns="dev", priority="high") {
    Err(m) => assert_true(m.contains("title 为空"))
    Ok(_) => fail("空 title 必须被拒")
  }
  match chat_struct_validate(title="done", ns="dev", priority="high") {
    Err(m) => assert_true(m.contains("占位符"))
    Ok(_) => fail("占位符 title 必须被拒")
  }
  // trim 后整串等于占位符词也拒（与 audit_execute_gate 同口径）
  match chat_struct_validate(title="  完成  ", ns="dev", priority="high") {
    Err(m) => assert_true(m.contains("占位符"))
    Ok(_) => fail("trim 后占位符必须被拒")
  }
}

///|
test "chat_struct_validate: 变异对照——整串口径的负样本「done x」不误拒" {
  // contains 语义会误拒此串；整串等于口径必须放行
  assert_eq(
    chat_struct_validate(title="done x 记录", ns="dev", priority="low"),
    Ok(()),
  )
}

///|
test "chat_struct_validate: priority 越界 / ns 空 / ns 非法字符被拒" {
  match chat_struct_validate(title="x", ns="dev", priority="urgent") {
    Err(m) => assert_true(m.contains("priority"))
    Ok(_) => fail("priority 越界必须被拒")
  }
  match chat_struct_validate(title="x", ns="", priority="low") {
    Err(m) => assert_true(m.contains("ns 为空"))
    Ok(_) => fail("空 ns 必须被拒")
  }
  match chat_struct_validate(title="x", ns="dev.x", priority="low") {
    Err(m) => assert_true(m.contains("非法字符"))
    Ok(_) => fail("ns 含非法字符必须被拒")
  }
}
