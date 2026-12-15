/// store_watch_index.mbt —— mcp-watcher 索引库的**只读**访问面（BACKLOG P2 索引优先）。
///
/// 边界：
///   · watcher 的 `index` 包是 native-only，JS 权威轨不能库内 import
///     ⇒ 本文件按其 schema（fs_nodes 表，路径=规范化绝对路径 / 分隔）**只读查询**，
///       不建表、不写库（`SqliteStore::open` 会跑本仓 schema 初始化，严禁用于索引库）。
///   · 打开/查询失败一律返回 None，由调用方走现行遍历兜底（降级链，照 laya 口径）。

///|
/// 只读打开 watcher 索引库（`.mcp-watch-index.db`）。打不开 ⇒ None。
/// busy_timeout=2000（R3 寻虫实证 2026-12-15）：常驻 watcher 持写锁时，无超时的
/// 打开会无限阻塞——issue_scan 间歇挂死（180s+ 无回包）的实证根因之一；
/// 2s 内拿不到锁就返回失败，由调用方走现行遍历兜底（降级链口径）。
pub fn watch_index_db_open(path : String) -> @sqlite.Database? {
  match @sqlite.Database::open(path) {
    None => None
    Some(db) => {
      match db.prepare("PRAGMA busy_timeout=2000") {
        Some(stmt) => {
          ignore(stmt.step())
          stmt.finalize()
        }
        None => ()
      }
      Some(db)
    }
  }
}

///|
/// 索引库可信度门：`fs_nodes` 表在场 **且** meta 表 `walk_state == 'done'`。
/// 先查 `sqlite_master`（该表恒存在、查询不抛）再动 fs_nodes——
/// JS 桥对缺表查询抛**裸 JS 异常**（BUG-652 同族形态），不走错误返回通道。
/// BUG-660 后续（R 探索轮）：`walk_state != done` 的索引只扫了部分树，
/// 文件清单不可信——用它会导致 issue_scan 静默扫 0 文件（空清单假命中）。
/// 返回 None = 探测本身失败（同样触发调用方兜底）。
pub fn watch_index_has_nodes(db : @sqlite.Database) -> Bool? {
  match
    db.prepare(
      "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'fs_nodes'",
    ) {
    None => return None
    Some(stmt) => {
      ignore(stmt.step())
      let n = stmt.column_int(0)
      stmt.finalize()
      if n <= 0 {
        return Some(false)
      }
    }
  }
  match db.prepare("SELECT value FROM meta WHERE key = 'walk_state'") {
    None => None
    Some(stmt) => {
      ignore(stmt.step())
      let state = str_from_bytes(stmt.column_text(0))
      stmt.finalize()
      Some(state == "done")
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
  // ext='mbt'（2026-12-14 R1 实测）：fs_nodes 在本机索引库有 2.7M 行、path 列无索引，
  // 纯 NOCASE LIKE 是全表扫（43 文件目录实测 328s）；
  // 推入 idx_type_ext(type, ext) 索引段后同查询 0.2s。
  // 下游（issue_scan）本就只收 .mbt 文件，语义不变。
  let escaped = dir
    .replace_all(old="%", new="\\%")
    .replace_all(old="_", new="\\_")
  let prefix = escaped + "/%"
  // COLLATE NOCASE：Windows 路径大小写不敏感（磁盘上 E:/AI 与 E:/ai 同目录），
  // 而索引库写入的真实盘符大小写可能与调用方 cwd 不同 ⇒ 二进制 LIKE 会漏配
  match
    db.prepare(
      "SELECT path FROM fs_nodes WHERE type = 'file' AND ext = 'mbt' AND (path = ? COLLATE NOCASE OR path LIKE ? COLLATE NOCASE ESCAPE '\\')",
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

///|
/// 读 watcher 索引库的 meta 表（key-value）。表不存在/查询失败 ⇒ None。
/// BUG-660 后续（R 探索轮）：boot_note 用它区分「完整索引 / 不完整（walk 未完成）」——
/// `walk_state != done` 的索引只扫了部分树，命中它的文件清单不可信。
pub fn watch_index_meta(db : @sqlite.Database) -> Array[(String, String)]? {
  match db.prepare("SELECT key, value FROM meta") {
    None => None
    Some(stmt) => {
      let out : Array[(String, String)] = []
      while stmt.step() {
        let k = stmt.column_text(0)
        let v = stmt.column_text(1)
        out.push((str_from_bytes(k), str_from_bytes(v)))
      }
      stmt.finalize()
      Some(out)
    }
  }
}
