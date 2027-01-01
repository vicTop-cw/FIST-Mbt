/// store_chat_wbtest.mbt —— 聊天群账本白盒锁（2026-12-31 定案 M1）。
///
/// 为什么锁这些点：群登记与消息账本是群聊 GUI 的持久底座，
/// 任何一条语义悄悄回退（msg_id 回读不再自增、翻页游标错序、覆盖丢列）
/// 都会让 M3 编排层的 @ 派发与回放失真，而黑盒测试看不到行内里，
/// 只能靠 wbtest 直接戳方法返回值。
/// 每条用独立库文件，避免测试相互污染；`temp/` 目录已存在（其它 store wbtest 同用）。

///|
test "chat_groups: upsert/get/list 往返 + 未命中 None" {
  match SqliteStore::open(bug462_unique_db("chat_group_wb")) {
    None => fail("sqlite open 失败：判据没跑到被测面")
    Some(s) => {
      assert_eq(
        s.chat_group_upsert(
          group_id="g1",
          title="演示群",
          members="[]",
          created_by="human_steward",
          created_at="2027-01-01T00:00:00Z",
          updated_at="2027-01-01T00:00:00Z",
        ),
        Ok(()),
      )
      match s.chat_group_get("g1") {
        None => fail("登记后 chat_group_get 必须命中")
        Some(r) => {
          assert_eq(r.group_id, "g1")
          assert_eq(r.title, "演示群")
          assert_eq(r.members, "[]")
          assert_eq(r.created_by, "human_steward")
          assert_eq(r.created_at, "2027-01-01T00:00:00Z")
          assert_eq(r.updated_at, "2027-01-01T00:00:00Z")
        }
      }
      // 未命中返回 None（ChatGroupRecord 无 Eq，用 match 判）
      match s.chat_group_get("ghost") {
        None => ()
        Some(_) => fail("未登记的群 chat_group_get 必须返回 None")
      }
      // 第二个群进 list
      assert_eq(
        s.chat_group_upsert(
          group_id="g2",
          title="二群",
          members="[\"svc-1\"]",
          created_by="agent:svc-1",
          created_at="2027-01-01T00:01:00Z",
          updated_at="2027-01-01T00:01:00Z",
        ),
        Ok(()),
      )
      let all = s.chat_group_list()
      assert_eq(all.length(), 2)
      assert_eq(all[0].group_id, "g1")
      assert_eq(all[1].group_id, "g2")
    }
  }
}

///|
test "chat_groups: upsert 幂等覆盖（整行覆盖，title/updated_at 变）" {
  match SqliteStore::open(bug462_unique_db("chat_group_cover_wb")) {
    None => fail("sqlite open 失败：判据没跑到被测面")
    Some(s) => {
      assert_eq(
        s.chat_group_upsert(
          group_id="g1",
          title="旧标题",
          members="[]",
          created_by="human_steward",
          created_at="2027-01-01T00:00:00Z",
          updated_at="2027-01-01T00:00:00Z",
        ),
        Ok(()),
      )
      // 调用方（member_add）保留 created_*、换 updated_at——store 层整行覆盖传什么写什么
      assert_eq(
        s.chat_group_upsert(
          group_id="g1",
          title="旧标题",
          members="[\"svc-9\"]",
          created_by="human_steward",
          created_at="2027-01-01T00:00:00Z",
          updated_at="2027-01-01T09:00:00Z",
        ),
        Ok(()),
      )
      match s.chat_group_get("g1") {
        None => fail("覆盖后必须仍命中")
        Some(r) => {
          assert_eq(r.members, "[\"svc-9\"]")
          assert_eq(r.updated_at, "2027-01-01T09:00:00Z")
        }
      }
    }
  }
}

///|
test "chat_messages: insert 回读自增 msg_id（连插递增）+ list 升序翻页" {
  match SqliteStore::open(bug462_unique_db("chat_msg_wb")) {
    None => fail("sqlite open 失败：判据没跑到被测面")
    Some(s) => {
      // 变异对照：回读若不是「刚插那行」的自增 id，此格必红
      match
        s.chat_message_insert(
          group_id="g1",
          sender="user:me",
          content="第一条",
          mentions="[]",
          delivered=0,
          created_at="2027-01-01T00:00:01Z",
        ) {
        Err(msg) => fail("insert 失败：" + msg)
        Ok(id) => assert_eq(id, 1)
      }
      match
        s.chat_message_insert(
          group_id="g1",
          sender="agent:svc-1",
          content="@user:me 收到",
          mentions="[\"user:me\"]",
          delivered=1,
          created_at="2027-01-01T00:00:02Z",
        ) {
        Err(msg) => fail("insert 失败：" + msg)
        Ok(id) => assert_eq(id, 2)
      }
      match
        s.chat_message_insert(
          group_id="g1",
          sender="user:me",
          content="第三条",
          mentions="[]",
          delivered=0,
          created_at="2027-01-01T00:00:03Z",
        ) {
        Err(msg) => fail("insert 失败：" + msg)
        Ok(id) => assert_eq(id, 3)
      }
      // 全量：升序
      let all = s.chat_message_list(group_id="g1", since_id=0, limit=50)
      assert_eq(all.length(), 3)
      assert_eq(all[0].msg_id, 1)
      assert_eq(all[1].msg_id, 2)
      assert_eq(all[2].msg_id, 3)
      assert_eq(all[1].sender, "agent:svc-1")
      assert_eq(all[1].mentions, "[\"user:me\"]")
      assert_eq(all[1].delivered, 1)
      // 游标翻页：since_id=1 ⇒ 只剩 2、3
      let page = s.chat_message_list(group_id="g1", since_id=1, limit=50)
      assert_eq(page.length(), 2)
      assert_eq(page[0].msg_id, 2)
      // limit 截断：取前两条
      let capped = s.chat_message_list(group_id="g1", since_id=0, limit=2)
      assert_eq(capped.length(), 2)
      assert_eq(capped[1].msg_id, 2)
      // 群隔离：另一群的消息不串
      assert_eq(
        s.chat_message_insert(
          group_id="g2",
          sender="user:me",
          content="别群的",
          mentions="[]",
          delivered=0,
          created_at="2027-01-01T00:00:04Z",
        ),
        Ok(4),
      )
      assert_eq(
        s.chat_message_list(group_id="g1", since_id=0, limit=50).length(),
        3,
      )
      // 空群返回空数组
      assert_eq(
        s.chat_message_list(group_id="ghost", since_id=0, limit=50).length(),
        0,
      )
    }
  }
}

///|
test "chat_pending_struct: insert 回读自增 + get/list 往返 + mark 状态迁移" {
  match SqliteStore::open(bug462_unique_db("chat_pending_wb")) {
    None => fail("sqlite open 失败：判据没跑到被测面")
    Some(s) => {
      // 变异对照：回读若不是「刚插那行」的自增 id，此格必红
      match
        s.chat_pending_insert(
          group_id="g1",
          msg_id=1,
          hint="hint-1",
          created_at="2027-01-01T00:00:01Z",
        ) {
        Err(msg) => fail("insert 失败：" + msg)
        Ok(id) => assert_eq(id, 1)
      }
      match
        s.chat_pending_insert(
          group_id="g1",
          msg_id=2,
          hint="hint-2",
          created_at="2027-01-01T00:00:02Z",
        ) {
        Err(msg) => fail("insert 失败：" + msg)
        Ok(id) => assert_eq(id, 2)
      }
      // get 往返：字段逐列断言（默认 pending 态、空 task_title）
      match s.chat_pending_get(1) {
        None => fail("登记后 chat_pending_get 必须命中")
        Some(r) => {
          assert_eq(r.group_id, "g1")
          assert_eq(r.msg_id, 1)
          assert_eq(r.hint, "hint-1")
          assert_eq(r.status, "pending")
          assert_eq(r.task_title, "")
          assert_eq(r.created_at, "2027-01-01T00:00:01Z")
          assert_eq(r.resolved_at, "")
        }
      }
      // 未命中返回 None
      match s.chat_pending_get(999) {
        None => ()
        Some(_) => fail("不存在的 pending_id 必须返回 None")
      }
      // list 全量 + 按状态过滤
      assert_eq(s.chat_pending_list(status="").length(), 2)
      assert_eq(s.chat_pending_list(status="structured").length(), 0)
      // mark：pending→structured 记 task_title
      assert_eq(
        s.chat_pending_mark(
          pending_id=1,
          status="structured",
          task_title="修复登录超时",
          resolved_at="2027-01-01T00:01:00Z",
        ),
        Ok(()),
      )
      match s.chat_pending_get(1) {
        None => fail("mark 后必须仍命中")
        Some(r) => {
          assert_eq(r.status, "structured")
          assert_eq(r.task_title, "修复登录超时")
          assert_eq(r.resolved_at, "2027-01-01T00:01:00Z")
        }
      }
      assert_eq(s.chat_pending_list(status="structured").length(), 1)
      // 二次 mark 覆盖（store 层允许覆盖；终态拒绝在 server 层做）
      assert_eq(
        s.chat_pending_mark(
          pending_id=1,
          status="discarded",
          task_title="",
          resolved_at="2027-01-01T00:02:00Z",
        ),
        Ok(()),
      )
      match s.chat_pending_get(1) {
        None => fail("覆盖后必须仍命中")
        Some(r) => assert_eq(r.status, "discarded")
      }
    }
  }
}
