/// index 包：文件系统节点元数据索引（fs_nodes + fs_fts）。
/// SQLite 接入惯例沿用 src/store 的 SqliteStore：
/// · Option 承载打开失败；· WAL + synchronous=NORMAL + busy_timeout；
/// · 幂等建表（CREATE TABLE IF NOT EXISTS）。

///|
/// index 库连接句柄（Option 以承载 open 失败场景，与 SqliteStore 同构）。
pub struct IndexDb {
  mut db : @sqlite.Database?
  mut closed : Bool
}

///|
/// 打开（或创建）一个 index 库：建 schema 成功才返回 Some，失败则关闭句柄返回 None。
pub fn IndexDb::open(db_path : String) -> IndexDb? {
  match @sqlite.Database::open(db_path) {
    None => None
    Some(db) => {
      let s = { db: Some(db), closed: false, }
      if s.create_schema() {
        // 并发读写语义与 store 侧一致：WAL 解决读写互斥，
        // synchronous=NORMAL 是 WAL 的标准搭配，busy_timeout 让写写撞锁时等而不是抛。
        s.exec_if_ok("PRAGMA journal_mode=WAL")
        s.exec_if_ok("PRAGMA synchronous=NORMAL")
        s.exec_if_ok("PRAGMA busy_timeout=5000")
        Some(s)
      } else {
        db.close()
        None
      }
    }
  }
}

///|
/// 关闭底层连接（幂等）：关过/没句柄都是 no-op。
pub fn IndexDb::close(self : IndexDb) -> Unit {
  match self.db {
    None => ()
    Some(db) => db.close()
  }
  self.db = None
  self.closed = true
}

///|
/// 执行一条 SQL（忽略返回值，仅供 PRAGMA / DDL 使用）。
fn IndexDb::exec_if_ok(self : IndexDb, sql : String) -> Unit {
  match self.db {
    None => ()
    Some(db) => ignore(db.exec(sql))
  }
}
