/// index 包 schema：fs_nodes 元数据表 + fs_fts（FTS5 external-content）+ 同步触发器 + 索引。
/// 全部幂等（IF NOT EXISTS），重复 open 同一路径安全。
/// 注意：MoonBit 普通字符串字面量不跨行，SQL 一律单行书写（store 侧同款惯例）。

///|
/// 幂等建 schema；全部语句执行成功返回 true，任一失败返回 false（由 open 拒载）。
/// 失败即拒载、不留运行期炸弹（store 侧 fail-closed 同一口径）。
fn IndexDb::create_schema(self : IndexDb) -> Bool {
  // —— fs_nodes：文件系统节点元数据（路径级元信息，不含文件内容）——
  let ddl_fs_nodes = "CREATE TABLE IF NOT EXISTS fs_nodes (id INTEGER PRIMARY KEY AUTOINCREMENT, ns TEXT NOT NULL DEFAULT 'default', path TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', node_type TEXT NOT NULL DEFAULT 'file', size INTEGER NOT NULL DEFAULT 0, mtime INTEGER NOT NULL DEFAULT 0, content_hash TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '', UNIQUE (ns, path))"
  // —— 索引：ns 内按类型检索 + mtime 排序 ——
  let ddl_idx_type = "CREATE INDEX IF NOT EXISTS idx_fs_nodes_type ON fs_nodes (ns, node_type)"
  let ddl_idx_mtime = "CREATE INDEX IF NOT EXISTS idx_fs_nodes_mtime ON fs_nodes (ns, mtime)"
  // —— fs_fts：FTS5 external-content 表，正文锚定在 fs_nodes，不复制冗余存储 ——
  // 列集（path, name）必须与触发器写入的列严格一致。
  let ddl_fts = "CREATE VIRTUAL TABLE IF NOT EXISTS fs_fts USING fts5(path, name, content='fs_nodes', content_rowid='id')"
  // —— 触发器：fs_nodes 增/删/改自动同步进 fs_fts ——
  let ddl_trigger_ai = "CREATE TRIGGER IF NOT EXISTS fs_nodes_ai AFTER INSERT ON fs_nodes BEGIN INSERT INTO fs_fts (rowid, path, name) VALUES (new.id, new.path, new.name); END"
  let ddl_trigger_ad = "CREATE TRIGGER IF NOT EXISTS fs_nodes_ad AFTER DELETE ON fs_nodes BEGIN INSERT INTO fs_fts (fs_fts, rowid, path, name) VALUES ('delete', old.id, old.path, old.name); END"
  let ddl_trigger_au = "CREATE TRIGGER IF NOT EXISTS fs_nodes_au AFTER UPDATE ON fs_nodes BEGIN INSERT INTO fs_fts (fs_fts, rowid, path, name) VALUES ('delete', old.id, old.path, old.name); INSERT INTO fs_fts (rowid, path, name) VALUES (new.id, new.path, new.name); END"
  let stmts = Array::from_iter([|
    ddl_fs_nodes, ddl_idx_type, ddl_idx_mtime, ddl_fts, ddl_trigger_ai, ddl_trigger_ad,
    ddl_trigger_au,
  |])
  match self.db {
    None => false
    Some(db) => {
      for sql in stmts {
        if !db.exec(sql) {
          return false
        }
      }
      true
    }
  }
}
