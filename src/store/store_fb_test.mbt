///|
/// store_fb_test.mbt —— F094 Phase 1 file_binds 跨进程账本的黑盒回归。
/// 「重开库再读回」是跨进程可见性的进程内代理（真两进程黑盒判据在
/// scripts/blackbox/e2e_filebind_xproc.py，见 F094 验收 §七）。
///
/// 键 = (ns, project_dir, path)；载荷 = bind_json（archive.task_json 同款模式）。
/// 唯一真相 = 持久化表；进程内状态不许冒充落库（BUG-119 同族哲学）。

///|
/// 构造一条绑定（走 fb_of_json 与服务端同一条解析路径，不抄字段表）。
fn fb_test_bind(
  ns : String,
  pd : String,
  path : String,
  holder : String,
) -> @filebind.FileBind? {
  let j : Json = {
    "ns": Json::string(ns),
    "project_dir": Json::string(pd),
    "path": Json::string(path),
    "holder": Json::string(holder),
    "task_id": Json::string("T1"),
    "kind": Json::string("file"),
    "scope": Json::string("edit"),
    "intent": Json::string("F094 roundtrip"),
    "bound_at": Json::number(100.0),
    "ttl_secs": Json::number(3600.0),
  }
  @filebind.fb_of_json(j)
}

///|
test "fb_roundtrip_reopen_persists" {
  let path = @store.bug462_unique_db("fb_roundtrip")
  let ns = "fb-roundtrip"
  let pd = "/proj/fb"
  // 进程 A：事务写一笔绑定
  match @store.SqliteStore::open(path) {
    Some(st) => {
      let b = fb_test_bind(ns, pd, "src/a.mbt", "agent-A")
      let ok = st.fb_txn(ns, pd, fn(_ledger) {
        match b {
          Some(b) => [b]
          None => []
        }
      })
      assert_true(ok)
      st.close()
    }
    None => assert_true(false)
  }
  // 进程 B：重开（跨进程代理）——绑定仍在
  match @store.SqliteStore::open(path) {
    Some(st) => {
      let rows = st.fb_list_rows(ns, pd)
      assert_eq(rows.length(), 1)
      assert_eq(rows[0].path, "src/a.mbt")
      assert_eq(rows[0].holder, "agent-A")
      assert_eq(rows[0].task_id, "T1")
      st.close()
    }
    None => assert_true(false)
  }
}

///|
test "fb_replace_all_semantics" {
  let path = @store.bug462_unique_db("fb_replace")
  let ns = "fb-replace"
  let pd = "/proj/fb2"
  match @store.SqliteStore::open(path) {
    Some(st) => {
      // 第一笔：两条绑定
      let b1 = fb_test_bind(ns, pd, "src/a.mbt", "agent-A")
      let b2 = fb_test_bind(ns, pd, "src/b.mbt", "agent-B")
      let ok1 = st.fb_txn(ns, pd, fn(_ledger) {
        match (b1, b2) {
          (Some(x), Some(y)) => [x, y]
          _ => []
        }
      })
      assert_true(ok1)
      assert_eq(st.fb_list_rows(ns, pd).length(), 2)
      // 第二笔：裁决后只剩一条（release = 删行，replace-all 落库）
      let keep = st.fb_list_rows(ns, pd)
      let ok2 = st.fb_txn(ns, pd, fn(_ledger) {
        match keep[0] {
          _ => [keep[0]]
        }
      })
      assert_true(ok2)
      let rows = st.fb_list_rows(ns, pd)
      assert_eq(rows.length(), 1)
      assert_eq(rows[0].path, "src/a.mbt")
      st.close()
    }
    None => assert_true(false)
  }
}

///|
test "fb_ns_isolation" {
  let path = @store.bug462_unique_db("fb_ns")
  let pd = "/proj/fb3"
  match @store.SqliteStore::open(path) {
    Some(st) => {
      let b = fb_test_bind("ns-x", pd, "src/a.mbt", "agent-A")
      let ok = st.fb_txn("ns-x", pd, fn(_ledger) {
        match b {
          Some(x) => [x]
          None => []
        }
      })
      assert_true(ok)
      // 跨 ns 不可见
      assert_eq(st.fb_list_rows("ns-y", pd).length(), 0)
      assert_eq(st.fb_list_rows("ns-x", pd).length(), 1)
      st.close()
    }
    None => assert_true(false)
  }
}

///|
/// BUG-652 回归锁：同 path 两条绑定 ⇒ 第 2 条 INSERT 撞 UNIQUE(ns, project_dir, path)
/// ⇒ fb_txn 必须真正 ROLLBACK（修复前 ROLLBACK 只 prepare 不 execute，事务挂死、
/// UNIQUE 错误锁存连接，同连接后续读全失败直到进程重启）。三断言缺一即失守：
/// ① 失败路径返回 false；② 同连接随后能正常读（连接未被锁存错误毒化）；
/// ③ 回滚语义——失败前的 DELETE 效果不残留，行集合回到调用前状态。
/// 变异对照（判例-29/30）：删掉任一 ROLLBACK 的 execute()，本锁必须变红。
test "fb_dup_insert_rollback_bug652" {
  let path = @store.bug462_unique_db("fb_dup652")
  let ns = "fb-dup652"
  let pd = "/proj/fbdup652"
  match @store.SqliteStore::open(path) {
    Some(st) => {
      // seed 一条（「调用前状态」）
      let s = fb_test_bind(ns, pd, "src/a.mbt", "agent-A")
      let ok_seed = st.fb_txn(ns, pd, fn(_l) {
        match s {
          Some(x) => [x]
          None => []
        }
      })
      assert_true(ok_seed)
      assert_eq(st.fb_list_rows(ns, pd).length(), 1)
      // 同一条新 path 的两个绑定 ⇒ 第 2 条 INSERT 必撞 UNIQUE
      let d1 = fb_test_bind(ns, pd, "src/dup.mbt", "agent-A")
      let d2 = fb_test_bind(ns, pd, "src/dup.mbt", "agent-B")
      let ok_dup = st.fb_txn(ns, pd, fn(_l) {
        match (d1, d2) {
          (Some(x), Some(y)) => [x, y]
          _ => []
        }
      })
      // ① 失败路径必须返回 false
      assert_true(!ok_dup)
      // ② 同连接随后正常读（修复前此处抛 UNIQUE constraint failed）
      let rows = st.fb_list_rows(ns, pd)
      // ③ 回滚语义：失败前的 DELETE 不残留，行集合 == 调用前状态
      assert_eq(rows.length(), 1)
      assert_eq(rows[0].path, "src/a.mbt")
      assert_eq(rows[0].holder, "agent-A")
      st.close()
    }
    None => assert_true(false)
  }
}
