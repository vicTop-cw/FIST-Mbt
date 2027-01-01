/// engine_chat_wbtest.mbt —— @ 才回裁决纯函数白盒锁（2026-12-31 定案 M1）。
///
/// `chat_resolve_mentions` 是「@ 才回 + 无 @ 静默」（定案裁决 3）的服务端裁决点。
/// 变异对照纪律（判例-30）：这里不靠源码模式串，直接调函数断言行为——
/// 边界规则（格 4）就是机制格：把 back_ok/front_ok 从实现里删掉，此格必红。
/// 判例-29 同族：裁决函数在 engine 包的实现被格 1~5 直接行为锁定，
/// server 注册块对它的调用由 chat_group_tools_wbtest.mbt 的接线锁覆盖。

///|
test "chat_resolve_mentions: @ 在场必命中（定案裁决 3 正向）" {
  let members = ["svc-1", "svc-2"]
  let out = chat_resolve_mentions("@svc-1 你看一下这个方案", members)
  assert_eq(out.length(), 1)
  assert_eq(out[0], "svc-1")
  // 开头 @、标点边界都在场也应命中
  let out2 = chat_resolve_mentions("@svc-2，这个改完了", members)
  assert_eq(out2.length(), 1)
  assert_eq(out2[0], "svc-2")
}

///|
test "chat_resolve_mentions: 无 @ 静默（空数组 ⇒ delivered=0）" {
  let members = ["svc-1", "svc-2"]
  assert_eq(chat_resolve_mentions("大家随便聊聊", members).length(), 0)
  assert_eq(chat_resolve_mentions("", members).length(), 0)
  // 提到群里话题但没点名任何人，同样静默
  assert_eq(
    chat_resolve_mentions("这个 bug 在 store 层", members).length(),
    0,
  )
}

///|
test "chat_resolve_mentions: @ 了非群成员不命中（不派发给陌生人）" {
  let members = ["svc-1"]
  assert_eq(chat_resolve_mentions("@nobody 在吗", members).length(), 0)
  // 群外 agent 名不被点名
  assert_eq(chat_resolve_mentions("@svc-99 请处理", members).length(), 0)
  // 空成员名不出现在结果里
  assert_eq(chat_resolve_mentions("@ 你好", ["svc-1", ""]).length(), 0)
}

///|
test "chat_resolve_mentions: 边界完整匹配（变异对照格：删边界规则必红）" {
  let members = ["svc-1"]
  // @svc-12 里包含 @svc-1 前缀，但后随名称字符 ⇒ 不命中（防前缀误报）
  assert_eq(chat_resolve_mentions("@svc-12 请处理", members).length(), 0)
  // 邮箱形态 foo@svc-1：@ 前是名称字符 ⇒ 不命中
  assert_eq(
    chat_resolve_mentions("邮箱 foo@svc-1 收件", members).length(),
    0,
  )
  // @svc-1x：后随名称字符 ⇒ 不命中
  assert_eq(chat_resolve_mentions("@svc-1x 好的", members).length(), 0)
  // 正常边界：标点/空白紧邻 ⇒ 命中
  assert_eq(chat_resolve_mentions("（@svc-1）收到", members).length(), 1)
}

///|
test "chat_resolve_mentions: 多成员按 members 顺序去重" {
  // 同一成员重复出现在名单里（脏数据）⇒ 结果只出现一次
  let dup_members = ["svc-1", "svc-1", "svc-2"]
  let out = chat_resolve_mentions("@svc-1 @svc-2 都看一下", dup_members)
  assert_eq(out.length(), 2)
  assert_eq(out[0], "svc-1")
  assert_eq(out[1], "svc-2")
  // 同一条消息里 @ 同一成员两次 ⇒ 去重
  let out2 = chat_resolve_mentions("@svc-1 @svc-1 收到没", ["svc-1"])
  assert_eq(out2.length(), 1)
}
