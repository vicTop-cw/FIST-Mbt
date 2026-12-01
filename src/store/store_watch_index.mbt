/// store_watch_index.mbt —— mcp-watcher 索引库的**只读**访问面（BACKLOG P2 索引优先）。
///
/// 边界：
///   · watcher 的 `index` 包是 native-only，JS 权威轨不能库内 import
///     ⇒ 本文件按其 schema（fs_nodes 表，路径=规范化绝对路径 / 分隔）**只读查询**，
///       不建表、不写库（`SqliteStore::open` 会跑本仓 schema 初始化，严禁用于索引库）。
///   · 打开/查询失败一律返回 None，由调用方走现行遍历兜底（降级链，照 laya 口径）。

///|
/// 只读打开 watcher 索引库（`.mcp-watch-index.db`）。打不开 ⇒ None。
pub fn watch_index_db_open(path : String) -> @sqlite.Database? {
  @sqlite.Database::open(path)
}

///|
/// 索引库可用性门：`fs_nodes` 表是否在场。
/// 先查 `sqlite_master`（该表恒存在、查询不抛）再动 fs_nodes——
/// JS 桥对缺表查询抛**裸 JS 异常**（BUG-652 同族形态），不走错误返回通道。
/// 返回 None = 探测本身失败（同样触发调用方兜底）。
pub fn watch_index_has_nodes(db : @sqlite.Database) -> Bool? {
  match
    db.prepare(
      "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'fs_nodes'",
    ) {
    None => None
    Some(stmt) => {
      ignore(stmt.step())
      let n = stmt.column_int(0)
      stmt.finalize()
      Some(n > 0)
    }
  }
}

///|
/// 查 `dir`（归一绝对路径）之下被索引的全部**文件**路径。
///   · 查询成功（含空结果）⇒ Some(列表)——空结果也信任索引（索引说了算）
///   · 表不存在/查询失败 ⇒ None（调用方回退现行遍历）
pub fn watch_index_files_under(
  db : @sqlite.Database,
  dir : String,
) -> Array[String]? {
  // LIKE 通配符防御：目录路径里的 %/_ 先转义，避免用户目录名劫持查询
  let escaped = dir
    .replace_all(old="%", new="\\%")
    .replace_all(old="_", new="\\_")
  let prefix = escaped + "/%"
  // COLLATE NOCASE：Windows 路径大小写不敏感（磁盘上 E:/AI 与 E:/ai 同目录），
  // 而索引库写入的真实盘符大小写可能与调用方 cwd 不同 ⇒ 二进制 LIKE 会漏配
  match
    db.prepare(
      "SELECT path FROM fs_nodes WHERE type = 'file' AND (path = ? COLLATE NOCASE OR path LIKE ? COLLATE NOCASE ESCAPE '\\')",
    ) {
    None => None
    Some(stmt) => {
      ignore(stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, dir))))
      ignore(
        stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, prefix))),
      )
      let out : Array[String] = []
      while stmt.step() {
        out.push(str_from_bytes(stmt.column_text(0)))
      }
      stmt.finalize()
      Some(out)
    }
  }
}
