/// 白盒测试：直接触达私有 db 句柄，验证
/// ① WAL/NORMAL PRAGMA 生效；② FTS5 external-content 触发器真同步
/// （insert/delete/update 三面；删行即 FTS 移除 = 变异对照语义：没有触发器
/// 这些断言必红，因为 external-content 表自身不存正文）。

///|
fn idx_wb_exec(s : IndexDb, sql : String) -> Unit {
  match s.db {
    None => abort("index db not open")
    Some(db) => if !db.exec(sql) { abort("exec failed: " + sql) }
  }
}

///|
/// 单行单列文本读取；无行返回 ""（解码惯例照抄 store 的 str_from_bytes）。
fn idx_wb_scalar(s : IndexDb, sql : String) -> String {
  match s.db {
    None => ""
    Some(db) =>
      match db.query(sql) {
        None => ""
        Some(stmt) =>
          if stmt.step() {
            match stmt.column(0) {
              @sqlite.SqlValue::Int64(v) => v.to_string()
              @sqlite.SqlValue::Text(b) => str_from_bytes(b)
              _ => ""
            }
          } else {
            ""
          }
      }
  }
}

///|
fn str_from_bytes(b : Bytes) -> String {
  let sb = StringBuilder()
  @encoding.decode_to(b, sb, encoding=UTF8) catch {
    _ => ()
  }
  sb.to_string()
}

///|
/// 白盒夹具：temp/ 下跨进程唯一路径。
fn idx_unique_db_wb(tag : String) -> String {
  let rand_part = match @env.rand(8) {
    Some(bs) => {
      let mut s = ""
      for i = 0; i < bs.length(); i = i + 1 {
        if i > 0 {
          s = s + "-"
        }
        s = s + bs[i].to_int().to_string()
      }
      s
    }
    None => "noentropy"
  }
  "temp/idxwb_" + tag + "_" + rand_part + ".db"
}

///|
/// PRAGMA 三件套真的生效：journal_mode=wal、synchronous=NORMAL(1)。
test "wb: pragmas wal/normal" {
  let path = idx_unique_db_wb("pragma")
  let s = match IndexDb::open(path) {
    Some(s) => s
    None => abort("open failed")
  }
  let jm = idx_wb_scalar(s, "PRAGMA journal_mode")
  assert_eq(jm, "wal")
  let sync = idx_wb_scalar(
    s, "SELECT CAST(synchronous AS TEXT) FROM pragma_synchronous",
  )
  assert_eq(sync, "1")
  s.close()
}

///|
/// FTS5 external-content 触发器：INSERT 同步、UPDATE 双写、DELETE 移除。
test "wb: fts triggers sync" {
  let path = idx_unique_db_wb("fts")
  let s = match IndexDb::open(path) {
    Some(s) => s
    None => abort("open failed")
  }
  // INSERT → FTS 可命中
  idx_wb_exec(
    s, "INSERT INTO fs_nodes (ns, path, name, node_type) VALUES ('default', 'src/index/db.mbt', 'db.mbt', 'file')",
  )
  let hit = idx_wb_scalar(
    s, "SELECT name FROM fs_fts WHERE fs_fts MATCH '\"db.mbt\"'",
  )
  assert_eq(hit, "db.mbt")
  // UPDATE → FTS 旧条目移除 + 新条目命中
  idx_wb_exec(
    s, "UPDATE fs_nodes SET path='src/index/schema.mbt', name='schema.mbt' WHERE path='src/index/db.mbt'",
  )
  let old_hit = idx_wb_scalar(
    s, "SELECT name FROM fs_fts WHERE fs_fts MATCH '\"db.mbt\"'",
  )
  assert_eq(old_hit, "")
  let new_hit = idx_wb_scalar(
    s, "SELECT name FROM fs_fts WHERE fs_fts MATCH '\"schema\"'",
  )
  assert_eq(new_hit, "schema.mbt")
  // DELETE → FTS 条目移除
  idx_wb_exec(s, "DELETE FROM fs_nodes WHERE path='src/index/schema.mbt'")
  let gone = idx_wb_scalar(
    s, "SELECT name FROM fs_fts WHERE fs_fts MATCH '\"schema\"'",
  )
  assert_eq(gone, "")
  s.close()
}
