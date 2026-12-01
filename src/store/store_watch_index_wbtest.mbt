/// store_watch_index_wbtest.mbt —— watcher 索引库只读访问面的白盒锁。
///
/// 判例-29：`watch_index_has_nodes` 的 ready 门（fs_nodes 在场 + walk_state=done）
/// 是 issue_scan 索引优先与 serve 启动探测的承重判定，机制格在此直接断言。
/// 内存库模拟 watcher 建库形态（fs_nodes + meta key-value）。

///|
/// 建一个模拟 watcher 索引库：fs_nodes 表 + meta 表（walk_state 可指定）。
/// daqing/sqlite 无 execute 方法，DDL 走 prepare+step（与 store_sqlite 同口径）。
fn setup_index_db(db_path : String, walk_state : String) -> @sqlite.Database? {
  match @sqlite.Database::open(db_path) {
    None => None
    Some(db) => {
      // 幂等建库：temp/ 下库文件跨次运行残留（@fs 无删除 API），IF NOT EXISTS + DELETE 清场
      match
        db.prepare(
          "CREATE TABLE IF NOT EXISTS fs_nodes (rowid INTEGER PRIMARY KEY, path TEXT, depth INTEGER, type TEXT, size INTEGER, mtime TEXT, ctime TEXT, ext TEXT)",
        ) {
        None => return None
        Some(stmt) => {
          ignore(stmt.step())
          stmt.finalize()
        }
      }
      match
        db.prepare("CREATE TABLE IF NOT EXISTS meta (key TEXT, value TEXT)") {
        None => return None
        Some(stmt) => {
          ignore(stmt.step())
          stmt.finalize()
        }
      }
      match db.prepare("DELETE FROM meta") {
        None => return None
        Some(stmt) => {
          ignore(stmt.step())
          stmt.finalize()
        }
      }
      match db.prepare("DELETE FROM fs_nodes") {
        None => return None
        Some(stmt) => {
          ignore(stmt.step())
          stmt.finalize()
        }
      }
      match
        db.prepare("INSERT INTO meta (key, value) VALUES ('walk_state', ?)") {
        None => return None
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, walk_state)),
            ),
          )
          ignore(stmt.step())
          stmt.finalize()
        }
      }
      Some(db)
    }
  }
}

///|
test "watch_index_has_nodes: walk_state=done 的库为可信（ready 门为真）" {
  match setup_index_db("temp/wi_ready_done.db", "done") {
    None => abort("建库失败")
    Some(db) =>
      match watch_index_has_nodes(db) {
        Some(true) => ()
        _ => abort("walk_state=done 应判定可信")
      }
  }
}

///|
test "watch_index_has_nodes: walk_state 未完成的库不可信（ready 门为假）" {
  match setup_index_db("temp/wi_ready_building.db", "building") {
    None => abort("建库失败")
    Some(db) =>
      match watch_index_has_nodes(db) {
        Some(false) => ()
        _ => abort("walk_state=building 的索引不可信")
      }
  }
}

///|
test "watch_index_has_nodes: 缺 fs_nodes 表的空库不可信（Some(false)，不碰 meta 查询）" {
  match @sqlite.Database::open("temp/wi_ready_empty.db") {
    None => abort("建空库失败")
    Some(db) =>
      match watch_index_has_nodes(db) {
        Some(false) => ()
        _ => abort("空库应判不可信（Some(false)）")
      }
  }
}
