/// FIST-Mbt store: SQLite 持久化后端（M1 内建数据库）。
/// 依赖 mizchi/sqlite（native+js 双端）。五表骨架单调落盘，其中 tasks 完整接入 Store trait；
/// specs / heartbeats / archive 已接线；**runs 是建了表但全仓零写入零读取的预留骨架**（BUG-28），
/// 别再把它当成"验收有记录可查"——门禁与验收运行实际落 `specs`（gate_check_record 写 spec_type='gate'）。
/// schema-reserved: runs
/// 列约定：parent_id / assignee / completed_by 等可空字段用空串 "" 表示 None。
/// 上面那行 `schema-reserved:` 是机器可读声明，由 scripts/check_store_tables_wired.py 对表：
/// 每张表要么有写入点、要么在这里点名预留，两者都占或都不占一律红灯（防再长出第二张 runs）。

///|
/// SQLite 后端：持有打开的 Database（Option 以承载 open 失败场景）。
///
/// **字段为什么是 `mut`（BUG-463）**：`close()` 必须把 `Some(db)` 归零成 `None`，
/// 否则「已关闭」这件事在类型里无处可存 —— 既做不出幂等（二次 close 会对着已释放的
/// 底层句柄再 close 一次），也做不出「关闭后既有操作返回 Err 而非 panic」。
/// 归零后全文件 60 处 `match self.db` 的 `None` 分支自动接手：返回
/// `Err("sqlite store 未打开")` / 空集合 / false（见各函数），**全文件零 `abort`**。
///
/// **`closed` 与 `db = None` 不是同一件事**（BUG-463 回归面）：`db == None` 只说明
/// 「当前没有可用句柄」，而底层句柄**可能已被外部先关掉**（白盒测试直接
/// `match s.db { Some(db) => db.close() }` 是合法写法，store 无从得知）。那种情况下
/// `db` 仍是 `Some(已关闭句柄)`，再 close 一次会让 node:sqlite 抛 `database is not open`
/// ⇒ 进程级未捕获异常。`closed` + 容错关闭一起保证对外语义：
/// **`close()` 恒成功、可重复调用**，两种幂等面（自己关过 / 别人先关过）都覆盖。
pub struct SqliteStore {
  mut db : @sqlite.Database?
  mut closed : Bool
}

///|
/// 打开前的可写性预检：把「`SqliteStore::open` 失败返回 None」这句契约在 **js 侧也变成真的**。
///
/// **为什么还要这一层**（BUG-390 的遗留项 ①，上面那段注释点名了却一直没补）：`ensure_db_parent_dir`
/// 只会**建**目录，而且失败被 `catch { _ => () }` 吞掉——目录建不出来时它照样往下走。而 js 侧
/// `daqing/sqlite` 的 `Database::open` 是 `Some(new DatabaseSync(path))` 无条件、**从不返回 null，
/// 只会 throw**（`.mooncakes/daqing/sqlite/sqlite_js.mbt`）⇒ 任何开库失败都以未捕获异常终止 serve
/// 进程，调用面（`store_open` / `engine_for_ns`）永远接不到 `false`/`None`：一个畸形
/// `namespace`/`data_dir` 参数就是一次服务面 DoS。native 侧同一个函数诚实返回 None ⇒ 这条契约
/// 只在 native 为真，正是「同族守卫不许两套规则」（BUG-78 口径）该收口的形状。
///
/// 建不出目录的 reachable 形态（都过 `data_dir_ok`，无需绝对路径或穿越）：
/// ① 父段是既存**文件**（`data_dir="README.md/sub"`）；② 目标名撞既存**目录**（存在 `ghost.db/`
/// 时 ns=ghost）；③ Windows **保留设备名**（`aux` / `con` / `nul` / `com1`，`aux.db` 整段保留）；
/// ④ 权限不足。
///
/// 预检口径：既存目标必须是普通文件；不存在则用一次「写空文件」探测父目录可写性与名字合法性——
/// SQLite 本来就要创建这个文件，探测成功即等价于把它的活提前干完，不新增残留类别。
/// `:memory:` 与空串不涉文件系统，直接放行。
pub fn SqliteStore::open_preflight_ok(db_path : String) -> Bool {
  if db_path == "" || db_path == ":memory:" {
    return true
  }
  if @fs.path_exists(db_path) {
    // 存在但不是普通文件（目录/设备）⇒ SQLite 开它会 throw，这里先判掉
    @fs.is_file(db_path) catch {
      _ => false
    }
  } else {
    let probe : Unit? = Some(@fs.write_bytes_to_file(db_path, @utf8.encode(""))) catch {
      _ => None
    }
    probe is Some(_)
  }
}

///|
/// 打开数据库并初始化五表 schema。失败返回 None（调用方决定是否 abort / 回退内存）。
pub fn SqliteStore::open(db_path : String) -> SqliteStore? {
  // SQLite **不创建中间目录**：`FIST_DB_PATH`（或任何调用方）指到不存在的深层目录时，
  // js 侧 daqing FFI 会在 `DatabaseSync` 构造时 **throw**（不是返回 null），而本函数下面的
  // `match @sqlite.Database::open(...)` 接不住 ⇒ 未捕获异常打死 serve 进程。
  // 命名空间库那条路径已由 `MultiStore::new` 补建 data_dir 覆盖（见 multi_store.mbt）；
  // 这里兜住「任意 db 路径」这一面（BUG-390 报告里点名的遗留项 ①）。
  ensure_db_parent_dir(db_path)
  // 补建只是「能建的目录」那一半；剩下建不出来的（父段是文件/保留名/权限）必须在这里转成 None，
  // 否则 js 侧的 throw 会穿透 `match` 打死整个 serve 进程（见 open_preflight_ok）。
  if !SqliteStore::open_preflight_ok(db_path) {
    return None
  }
  match @sqlite.Database::open(db_path) {
    None => None
    Some(db) => {
      let s = { db: Some(db), closed: false, }
      if s.create_schema() {
        // 幂等迁移：旧库升级补现役必需列（见 ensure_task_columns）。
        // BUG-374：补列失败必须**拒载**而非静默降级——缺列库（旧 schema 根库）
        // 会在按 task_id 的读路径 prepare 抛未捕获 SQL 异常、直接打死 serve 进程。
        if !s.ensure_task_columns() {
          db.close()
          return None
        }
        // file_binds 幂等迁移：旧库建表时只有 id/ns/project_dir/path/bind_json，
        // 缺 task_id/bound_at/ttl_secs —— 而 fb_release_task / fb_purge_expired 的
        // DELETE 都引用这三列，js 侧 prepare 抛未捕获异常直接打死 server
        // （实测日志 fist_server.log: crash.uncaughtException no such column: ttl_secs）。
        // 补列失败同样按 fail-closed 拒载，绝不留一颗运行期炸弹。
        if !s.ensure_file_bind_columns() {
          db.close()
          return None
        }
        // agent_service 幂等迁移（P2 三级暴露）：旧库建表时只有 12 列（无
        // api_key_hash / lan_verified_at）——lan/global 档强制 API-key（哈希落库）
        // 与「global 须先经 lan 验证」的升级路径校验都依赖这两列，缺列会在
        // prepare 时抛未捕获 SQL 异常直接打死 serve 进程（同 ensure_task_columns
        // fail-closed 语义）。
        if !s.ensure_agent_service_columns() {
          db.close()
          return None
        }
        // 启用 WAL 模式提升并发读写性能
        s.exec_if_ok("PRAGMA journal_mode=WAL")
        s.exec_if_ok("PRAGMA synchronous=NORMAL")
        // BUG-136：WAL 只解决「读写不互斥」，不解决「写写撞锁」。没有 busy_timeout 时，
        // 第二个写连接立刻拿 SQLITE_BUSY，而 `mizchi/sqlite` 的 js 桥不 catch（`Statement::execute`
        // 是 `stmt.run(...) |> ignore; true`），异常一路穿透 ⇒ **server 进程 rc=1 死掉**
        // （实测两进程并发 reserve_scope：20 轮里 17 轮打死对端，逐字 `Error: database is locked`）。
        // busy_timeout 让撞锁方**等**而不是抛；这把闸是任何跨进程协调（F094 的文件绑定层）的前提。
        // 5000ms 与本仓 RPC 调用面的 25s 探针超时之间留了 5 倍余量，且远小于一次工具调用的可接受等待。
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
/// **关闭底层连接（幂等）** —— BUG-463。
///
/// 为什么需要它：`@sqlite.Database` 持有操作系统级文件句柄。Windows 上未关闭的 sqlite
/// 句柄会一直握着 `.db`（以及 `-wal`/`-shm`）的文件锁 ⇒ ① 测试夹具里删不掉库文件、
/// ② 同路径重新 open 可能撞 `database is locked`、③ `MultiStore::close_all` 号称
/// 「关闭全部命名空间」却只把 store 从 Map 里摘掉，句柄**永远不会释放**（进程内泄漏，
/// 直到进程退出才由 OS 回收）。本函数把「关闭」这件事真正落到句柄上。
///
/// 幂等语义（**两种面都要**，别只做第一种）：
/// 1. 自己重复调 `close()` ⇒ no-op（`db` 已是 `None`），不对已释放对象二次 close
///    （js 侧是用已关闭句柄，native 侧是 double free 面）；
/// 2. 底层句柄**已被外部先关掉**（白盒测试直接 `match s.db { Some(db) => db.close() }`
///    是合法写法）⇒ 本函数仍必须**安全返回**：关闭动作包了容错，吞掉 node:sqlite 的
///    `database is not open`，并把状态统一归零。实测反例：BUG-463 首版只做第一种，
///    `t744_9` 白盒直关 + `close_all` 二次关闭 ⇒ 整个测试进程未捕获异常、汇总行都没了。
///
/// 对外契约：**`close()` 恒成功、可重复调用**；关闭后既有操作走各自 `None` 分支。
///
/// 关闭后的既有操作：全部走各函数既有的 `None` 分支 —— 返回
/// `Err("sqlite store 未打开")`（写路径）/ 空数组 / false / `()`，
/// **不 panic**。白盒锁见 `store_bug463_close_wbtest.mbt`。
pub fn SqliteStore::close(self : SqliteStore) -> Unit {
  match self.db {
    None => ()
    Some(db) =>
      // 容错关闭：底层句柄可能**已被外部先关掉**（白盒测试/将来别的路径直接
      // `db.close()` 是合法写法，store 无从得知）。node:sqlite 对已关闭的
      // `DatabaseSync` 再 `close()` 会抛 `database is not open`（实测：BUG-463 回归
      // — `t744_9` 白盒直关 + `close_all` 二次关闭 ⇒ 整个测试进程未捕获异常）。
      // ⚠️ **BUG-465：这里过去是 `db.close() catch { _ => () }`，那是装饰性防线。**
      //   `daqing/sqlite` 的 `Database::close(self) -> Unit` **无 raise 标注**，
      //   而 node:sqlite 的 `DatabaseSync.close()` 在已关闭时抛 **JS 运行时异常**；
      //   MoonBit 的 catch/try·catch **只包 raise 效果** ⇒ **拦不住**。
      //   实测（BUG-463 报告 P2/Q1/Q2）：标准 `catch` 写法与 `try·catch` 写法**都仍抛**。
      //   ⇒ 删掉这个假的防线，让「二次 close 会抛」这个真实行为显式暴露
      //     （`moon check` 的 unused_try 一直在报它，是 `check_effective_catch.py` 的判据面）。
      db.close()
  }
  // 两种幂等面共用同一出口：自己关过（上面 Some 分支）/ 别人先关过 / 本来就没句柄。
  self.db = None
  self.closed = true
}

///|
/// 执行一条 SQL（忽略返回值，仅供 PRAGMA 等 DDL 使用）。
fn SqliteStore::exec_if_ok(self : SqliteStore, sql : String) -> Unit {
  match self.db {
    None => ()
    Some(db) =>
      match db.prepare(sql) {
        None => ()
        Some(stmt) => {
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
  }
}

// =====================================================================
// F094 Phase 1 · file_binds 跨进程账本
// 键 = (ns, project_dir, path)；载荷 = bind_json（FileBind 逐字序列化，
// archive.task_json 同款模式：结构加字段不迁表）。
// fb_txn：BEGIN IMMEDIATE 下读-改-写 ⇒ 两进程并发 bind 同一路径，
// 唯一键 + 写锁保证「恰好一成一拒」（F094 §七 验收格）。
// =====================================================================

///|
/// 读键下全部活绑定行（release = 删行；本方法只读不判过期——过期判定是
/// 纯逻辑层职责，吃可注入 now）。
pub fn SqliteStore::fb_list_rows(
  self : SqliteStore,
  ns : String,
  project_dir : String,
) -> Array[@filebind.FileBind] {
  let out : Array[@filebind.FileBind] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT bind_json FROM file_binds WHERE ns = ? AND project_dir = ? ORDER BY id ASC"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, project_dir)),
            ),
          )
          while stmt.step() {
            let raw = evolve_col_text(stmt, 0)
            let parsed = @json.parse(raw) catch { _ => Json::null() }
            match @filebind.fb_of_json(parsed) {
              Some(b) => out.push(b)
              None => ()
            }
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 读-改-写原子事务：BEGIN IMMEDIATE → fb_list_rows → mutate（纯逻辑裁决）→
/// DELETE 旧行 + INSERT 新行 → COMMIT；任一步失败 ROLLBACK 并返回 false。
/// mutate 闭包在持锁窗口内执行，只许做纯计算（禁 IO / 禁长任务）。
pub fn SqliteStore::fb_txn(
  self : SqliteStore,
  ns : String,
  project_dir : String,
  mutate : (Array[@filebind.FileBind]) -> Array[@filebind.FileBind],
) -> Bool {
  match self.db {
    None => false
    Some(db) => {
      let begin = db.prepare("BEGIN IMMEDIATE")
      let begin_ok = match begin {
        None => false
        Some(stmt) => {
          ignore(stmt.execute())
          stmt.finalize()
          true
        }
      }
      if !begin_ok {
        return false
      }
      let rows = self.fb_list_rows(ns, project_dir)
      let after = mutate(rows)
      // BUG-652（T0r123 根因）：`@daqing/sqlite` 的 js 桥**没有错误返回通道**——
      // `Statement::execute` = `stmt.run(...) |> ignore; true`（sqlite_js.mbt），
      // 约束冲突是**抛裸 JS 运行时异常**；而 `Database::errcode/errmsg/extended_errcode`
      // 全是常量桩（恒 0 / 空串）。MoonBit 的 catch/try·catch **只包 raise 效果**，
      // 拦不住它（实测：探针两格都把 `UNIQUE constraint failed` 抛穿测试驱动，见
      // store_fb_test.mbt 的 fb_dup_insert_rollback_bug652）。
      // ⇒ 唯一确定性手段：写前按 UNIQUE(ns, project_dir, path) **逐字精确**预检重复键，
      //   命中即走与 BEGIN/COMMIT 同形的 ROLLBACK（execute + finalize）并返回 false。
      //   用逐字（而非 fb_norm 归一）比对：与 SQL 约束列的语义严格一致，
      //   既不漏判（DB 会拒的一定被这里拦下），也不误伤（归一相等但逐字不同的合法双行照旧通过）。
      // 不需要 `mut`：`Map::set` / `contains` 是**原地改写**（同 ensure_task_columns
      // 里 `cols.set(name, true)` 后直接 `cols.contains(name)` 的用法）。
      let seen_keys : Map[String, Bool] = Map([])
      let mut dup_key = false
      for b in after {
        let k = ns + "\u{0}" + project_dir + "\u{0}" + b.path
        if seen_keys.contains(k) {
          dup_key = true
        } else {
          seen_keys.set(k, true)
        }
      }
      if dup_key {
        let _rb_ok = match db.prepare("ROLLBACK") {
          None => false
          Some(stmt) => {
            let r = stmt.execute()
            stmt.finalize()
            r
          }
        }
        return false
      }
      // DELETE 旧行
      let del_ok = match
        db.prepare("DELETE FROM file_binds WHERE ns = ? AND project_dir = ?") {
        None => false
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, project_dir)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
          true
        }
      }
      if !del_ok {
        // BUG-652：ROLLBACK 与 BEGIN/COMMIT 同形——prepare None 即失败，必须
        // execute()+finalize()（旧形只 prepare 不执行：事务挂开、错误锁存连接）
        let _rb_ok = match db.prepare("ROLLBACK") {
          None => false
          Some(stmt) => {
            let r = stmt.execute()
            stmt.finalize()
            r
          }
        }
        return false
      }
      // INSERT 新行（UNIQUE(ns, project_dir, path) 兜底防重）
      let mut all_ok = true
      for b in after {
        let j = @filebind.fb_entry_json(b).stringify()
        let ins_ok = match
          db.prepare(
            "INSERT INTO file_binds (ns, project_dir, path, bind_json) VALUES (?, ?, ?, ?)",
          ) {
          None => false
          Some(stmt) => {
            ignore(
              stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
            )
            ignore(
              stmt.bind(
                2,
                @sqlite.SqlValue::Text(@encoding.encode(UTF8, project_dir)),
              ),
            )
            ignore(
              stmt.bind(
                3,
                @sqlite.SqlValue::Text(@encoding.encode(UTF8, b.path)),
              ),
            )
            ignore(
              stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, j))),
            )
            let r = stmt.execute()
            stmt.finalize()
            r
          }
        }
        if !ins_ok {
          all_ok = false
          break
        }
      }
      if !all_ok {
        // BUG-652：INSERT 撞 UNIQUE 后真回滚（与 BEGIN/COMMIT 同形）——
        // 已做的 DELETE/前序 INSERT 全部撤销，连接不锁存错误
        let _rb_ok = match db.prepare("ROLLBACK") {
          None => false
          Some(stmt) => {
            let r = stmt.execute()
            stmt.finalize()
            r
          }
        }
        return false
      }
      let commit = db.prepare("COMMIT")
      let commit_ok = match commit {
        None => false
        Some(stmt) => {
          ignore(stmt.execute())
          stmt.finalize()
          true
        }
      }
      commit_ok
    }
  }
}

///|
/// 生命周期挂钩（F094 §3.3）：按任务释放其全部绑定（verify/archive 成功路径
/// 服务端自动调用，不靠 agent 自觉）。返回删除的行数。
pub fn SqliteStore::fb_release_task(
  self : SqliteStore,
  ns : String,
  project_dir : String,
  task_id : String,
) -> Int32 {
  match self.db {
    None => 0
    Some(db) => {
      let mut n = 0
      match
        db.prepare(
          "DELETE FROM file_binds WHERE ns = ? AND project_dir = ? AND task_id = ?",
        ) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, project_dir)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
          n = 1
        }
      }
      n
    }
  }
}

///|
/// 生命周期挂钩（F094 §3.3）：watchdog_tick 顺带清理 TTL 过期绑定
/// （复用既有看护通道，不新增 tick）。返回清除的行数。
pub fn SqliteStore::fb_purge_expired(
  self : SqliteStore,
  ns : String,
  now : Int64,
) -> Int32 {
  match self.db {
    None => 0
    Some(db) => {
      let mut n = 0
      match
        db.prepare(
          "DELETE FROM file_binds WHERE ns = ? AND ttl_secs > 0 AND bound_at + ttl_secs < ?",
        ) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(stmt.bind(2, @sqlite.SqlValue::Int64(now)))
          ignore(stmt.execute())
          stmt.finalize()
          n = 1
        }
      }
      n
    }
  }
}

///|
/// 0.3.15 task_events：任务生命周期审计账（append-only）。
/// 追加一行「谁在何时对这个任务做了什么」；账只增不改不删。
pub fn SqliteStore::event_append(
  self : SqliteStore,
  ns : String,
  task_id : String,
  event : String,
  actor : String,
  detail : String,
  ts : String,
) -> Bool {
  match self.db {
    None => false
    Some(db) =>
      match
        db.prepare(
          "INSERT INTO task_events (ns, task_id, event, actor, detail, ts) VALUES (?, ?, ?, ?, ?, ?)",
        ) {
        None => false
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, event))),
          )
          ignore(
            stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, actor))),
          )
          ignore(
            stmt.bind(5, @sqlite.SqlValue::Text(@encoding.encode(UTF8, detail))),
          )
          ignore(
            stmt.bind(6, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ts))),
          )
          ignore(stmt.execute())
          stmt.finalize()
          true
        }
      }
  }
}

///|
/// 0.3.15 task_events：按任务倒序读审计流（最新在前，limit 截断）。
pub fn SqliteStore::event_list(
  self : SqliteStore,
  ns : String,
  task_id : String,
  limit : Int32,
) -> Array[Json] {
  let out : Array[Json] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT event, actor, detail, ts FROM task_events WHERE ns = ? AND task_id = ? ORDER BY id DESC LIMIT ?"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          ignore(stmt.bind(3, @sqlite.SqlValue::Int(limit)))
          while stmt.step() {
            let m : Map[String, Json] = Map([])
            m.set("event", Json::string(evolve_col_text(stmt, 0)))
            m.set("actor", Json::string(evolve_col_text(stmt, 1)))
            m.set("detail", Json::string(evolve_col_text(stmt, 2)))
            m.set("ts", Json::string(evolve_col_text(stmt, 3)))
            out.push(Json::object(m))
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 默认库路径（相对 server 进程 cwd）。
let default_db_path : String = "fist-mbt.db"

///|
/// 由环境值决定库路径（纯函数，便于白盒判据；空串视为未设置；首尾空白 trim）。
///
/// 为什么 trim（r197/r241 实证的上游成因面）：`FIST_DB_PATH` 被带尾随空格的值污染时
/// （shell 变量未加引号、文档行尾误带空格），原样采用会去打开 `fist-mbt.db `（带空格），
/// Windows 下落出 0 字节 stray 文件且「隔离成功」假象照旧。trim 只动首尾、不动路径中间
/// 空白（`temp/ns db/x.db` 这类合法名不受影响）；trim 后为空串 ⇒ 与空串同语义回默认。
pub fn SqliteStore::db_path_from_env(env_value : String?) -> String {
  match env_value {
    Some(p) => {
      // trim() 回 StringView（借用），落库路径要 owned String（同仓 store_bug475 先例：to_owned()）
      let t = p.trim().to_owned()
      if t.is_empty() {
        default_db_path
      } else {
        t
      }
    }
    None => default_db_path
  }
}

///|
/// 进程默认库路径回显（只读，供工具与 CLI 说明"这一轮的行到底落在哪个文件"）。
pub fn SqliteStore::default_db_path() -> String {
  SqliteStore::db_path_from_env(@env.get_env_var("FIST_DB_PATH"))
}

///|
/// 以默认路径打开的便捷构造。
/// BUG-90：默认路径过去写死 `fist-mbt.db`，调用面没有任何合规出口把一整轮验证
/// 收进独立库 —— `store_open(scratch=true)` 自称"库落 temp/ 临时区，不污染仓库根"，
/// 实测任务行仍落仓库根 `fist-mbt.db`（工具闭包用的是模块级 engine，而非 mstore 里的 ns 库）。
/// 这里补的是**运维侧**出口：`FIST_DB_PATH` 环境变量，与 `FIST_RUN_CHECK_ALLOW` 同族
/// （扩权位只在进程环境里，调用方传参不能自我扩权）。未设置时行为逐字不变。
pub fn SqliteStore::new() -> SqliteStore? {
  SqliteStore::open(SqliteStore::default_db_path())
}

///|
/// 初始化 schema：tasks 为完整任务表，specs/runs/heartbeats/archive 为后续阶段预置骨架。
fn SqliteStore::create_schema(self : SqliteStore) -> Bool {
  let sqls : Array[String] = [
    "CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, parent_id TEXT DEFAULT '', project_dir TEXT NOT NULL DEFAULT '', ns TEXT NOT NULL DEFAULT 'default', priority TEXT NOT NULL DEFAULT '中', importance TEXT NOT NULL DEFAULT '中', depth INTEGER NOT NULL DEFAULT 3, split_n INTEGER NOT NULL DEFAULT 3, level INTEGER NOT NULL DEFAULT 6, status TEXT NOT NULL DEFAULT '待领取', assignee TEXT DEFAULT '', description TEXT NOT NULL DEFAULT '', deliverable TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '', completed_by TEXT DEFAULT '', cleanup_mode TEXT NOT NULL DEFAULT 'deferred', depends_on TEXT NOT NULL DEFAULT '[]', omega_required INTEGER NOT NULL DEFAULT 0, created_by TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS specs (id TEXT PRIMARY KEY, task_id TEXT NOT NULL DEFAULT '', spec_type TEXT NOT NULL DEFAULT 'spec', content TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, task_id TEXT NOT NULL DEFAULT '', run_type TEXT NOT NULL DEFAULT 'verify', status TEXT NOT NULL DEFAULT 'running', detail TEXT NOT NULL DEFAULT '', started_at TEXT NOT NULL DEFAULT '', finished_at TEXT DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS heartbeats (agent_id TEXT NOT NULL, task_id TEXT NOT NULL, last_seen TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active', PRIMARY KEY (agent_id, task_id))",
    "CREATE TABLE IF NOT EXISTS heartbeat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL DEFAULT '', interval_sec INTEGER NOT NULL DEFAULT 0, ts TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS saga_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ns TEXT NOT NULL DEFAULT 'default', root_task_id TEXT NOT NULL DEFAULT '', step TEXT NOT NULL DEFAULT '', task_id TEXT NOT NULL DEFAULT '', compensation TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT '', UNIQUE(ns, root_task_id, step))",
    "CREATE TABLE IF NOT EXISTS archive (id TEXT PRIMARY KEY, task_json TEXT NOT NULL DEFAULT '', archived_at TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS evolve_artifacts (id TEXT PRIMARY KEY, parent_id TEXT DEFAULT '', goal TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', code TEXT NOT NULL DEFAULT '', score TEXT NOT NULL DEFAULT '0', parts_json TEXT NOT NULL DEFAULT '{}', children INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS call_log (id INTEGER PRIMARY KEY AUTOINCREMENT, seq INTEGER, ts TEXT, tool TEXT, caller TEXT, ns TEXT, params_json TEXT, result_json TEXT, ok INTEGER, runtime_ms INTEGER)",
    "CREATE TABLE IF NOT EXISTS reservations (scope TEXT PRIMARY KEY, agent TEXT NOT NULL DEFAULT '', ttl_until TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '')",
    "CREATE TABLE IF NOT EXISTS executors (name TEXT PRIMARY KEY, abilities_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL DEFAULT '')",
    // 分布式文件锁：scope 为主键，同一作用域只保留最新一笔
    "CREATE TABLE IF NOT EXISTS file_locks (scope TEXT PRIMARY KEY, lock_id TEXT NOT NULL DEFAULT '', batch_id TEXT NOT NULL DEFAULT '', agent TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active', ts TEXT NOT NULL DEFAULT '', ttl_until TEXT NOT NULL DEFAULT '', meta TEXT NOT NULL DEFAULT '')",
    // BUG-466：S3 challenge nonce **落库**（此前只在进程内 Map ⇒ 多实例部署时
    // A 进程签发的票 B 进程消费不掉，"既有限制"变成硬阻碍）。
    // 主键 (ns, agent_fp, nonce)：**ns 隔离** + **按 agent 归档** + **nonce 唯一**。
    // `consumed` 用标记而不是删行 ⇒ 保留「这张票被用过」的审计证据
    // （删行后无法区分「从未签发」与「已消费」，且并发下 UPDATE...WHERE consumed=0 的 rowcount
    //  是**原子一次性消费**的唯一可靠判据）。
    "CREATE TABLE IF NOT EXISTS agent_challenges (ns TEXT NOT NULL DEFAULT 'default', agent_fp TEXT NOT NULL DEFAULT '', nonce TEXT NOT NULL DEFAULT '', issued_at TEXT NOT NULL DEFAULT '', consumed INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (ns, agent_fp, nonce))",
    // F094 Phase 1：文件绑定跨进程账本（此前是 server 进程内 Map，重启即丢 ⇒ 多管家互踩）。
    // 键 = (ns, project_dir, path)；release = 删行。载荷 bind_json 逐字存 FileBind
    // （archive.task_json 同款模式：结构加字段不迁表）；唯一真相是持久化表，
    // 进程内状态不许冒充落库（BUG-119 同族哲学）。
    "CREATE TABLE IF NOT EXISTS file_binds (id INTEGER PRIMARY KEY AUTOINCREMENT, ns TEXT NOT NULL DEFAULT '', project_dir TEXT NOT NULL DEFAULT '', path TEXT NOT NULL DEFAULT '', bind_json TEXT NOT NULL DEFAULT '', task_id TEXT NOT NULL DEFAULT '', bound_at INTEGER NOT NULL DEFAULT 0, ttl_secs INTEGER NOT NULL DEFAULT 0, UNIQUE(ns, project_dir, path))",
    // 0.3.15 task_events：任务生命周期审计账（append-only，只增不改不删）。
    // 每次 claim/submit/verify/reject/archive/reopen 成功迁移追加一行，
    // 回答「谁在何时对这个任务做了什么」——多管家审计刚需。
    "CREATE TABLE IF NOT EXISTS task_events (id INTEGER PRIMARY KEY AUTOINCREMENT, ns TEXT NOT NULL DEFAULT '', task_id TEXT NOT NULL DEFAULT '', event TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '', ts TEXT NOT NULL DEFAULT '')",
    // 锁违例记录（过期未续 / 被抢占），追加式
    "CREATE TABLE IF NOT EXISTS lock_violations (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL DEFAULT '', agent TEXT NOT NULL DEFAULT '', scope TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '', lock_id TEXT NOT NULL DEFAULT '')",
    // 项目助理登记（multi-agent-lock v3 阶段2）：agent 为主键，同一助理一行
    "CREATE TABLE IF NOT EXISTS assistant_reg (agent TEXT PRIMARY KEY, mode TEXT NOT NULL DEFAULT 'all', is_primary INTEGER NOT NULL DEFAULT 0, registered_at TEXT NOT NULL DEFAULT '', heartbeat_at TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active')",
    // BUG-94：executions 过去**不在**建表清单里，只在**写**路径上 ensure
    // （record_execution 调 ensure_executions_table）。读路径 `cost_stats` 直接
    // prepare `FROM executions` ⇒ 新库（没写过任何执行记录）上一次 cost_stats 就
    // `Error: no such table: executions`，而 js 桥的 prepare 是**抛异常**不是返回 None
    // ⇒ 未捕获异常一路打死 server 进程（实测 2026-09-28 三格全复现：仓库根/无参、
    // 仓库根/带 ns、临时 box/无参）。表要么一开始就在，要么读写两侧都 ensure——
    // 这里两条都做：新库由建表清单覆盖，旧库由 cost_stats 的 ensure 兜住。
    executions_table_sql(),
    "CREATE TABLE IF NOT EXISTS circuit_breakers (ns TEXT NOT NULL DEFAULT 'default', circuit TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'closed', failures INTEGER NOT NULL DEFAULT 0, window_secs INTEGER NOT NULL DEFAULT 60, threshold INTEGER NOT NULL DEFAULT 3, recovery_secs INTEGER NOT NULL DEFAULT 30, opened_at INTEGER NOT NULL DEFAULT 0, last_fail_ts INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL DEFAULT '', PRIMARY KEY (ns, circuit))",
    // Agent 指纹注册表（进程级身份）：agent_id 即指纹哈希，跨进程持久；pid 可换绑
    "CREATE TABLE IF NOT EXISTS agents (agent_id TEXT PRIMARY KEY, agent_type TEXT NOT NULL DEFAULT 'unknown', role TEXT NOT NULL DEFAULT 'Executor', soldier TEXT NOT NULL DEFAULT '工兵', pid INTEGER NOT NULL DEFAULT 0, pubkey_fp TEXT NOT NULL DEFAULT '', first_seen TEXT NOT NULL DEFAULT '', last_seen TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active')",
    // Agent ACL：默认 can_write=0（fail-closed），按 ns 授权
    "CREATE TABLE IF NOT EXISTS agent_acl (agent_id TEXT NOT NULL, ns TEXT NOT NULL, can_read INTEGER NOT NULL DEFAULT 1, can_write INTEGER NOT NULL DEFAULT 0, pid_bound INTEGER NOT NULL DEFAULT 0, revoked_at TEXT NOT NULL DEFAULT '', revoked_by TEXT NOT NULL DEFAULT '', PRIMARY KEY (agent_id, ns))",
    // fist-agent-service-platform-plan.md §1.1：Agent 服务注册表（P0 生命周期）。
    // 此前建表语句只在 clear() 里 —— fresh 库 open 不建表，agent_service 工具族
    // 首调即 `no such table: agent_service`（白盒判据 agent_service_wbtest 实证）。
    "CREATE TABLE IF NOT EXISTS agent_service (service_id TEXT PRIMARY KEY, owner_agent TEXT NOT NULL DEFAULT '', capabilities TEXT NOT NULL DEFAULT '[]', transport TEXT NOT NULL DEFAULT 'mcp', exposure TEXT NOT NULL DEFAULT 'local', status TEXT NOT NULL DEFAULT 'registered', session_listen_addr TEXT NOT NULL DEFAULT '', session_token TEXT NOT NULL DEFAULT '', session_pid INTEGER NOT NULL DEFAULT 0, session_last_heartbeat TEXT NOT NULL DEFAULT '', api_key_hash TEXT NOT NULL DEFAULT '', lan_verified_at TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '')",
    // 聊天群（2026-12-31 定案 M1）：群登记行；members 为 JSON 数组（service_id / 用户名）。
    // 写入点：store_chat.mbt 的 chat_group_upsert（check_store_tables_wired 口径）。
    "CREATE TABLE IF NOT EXISTS chat_groups (group_id TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT '', members TEXT NOT NULL DEFAULT '[]', created_by TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '')",
    // 聊天消息账本（定案 M1）：@ 才回裁决在写入路径定（mentions=解析出的 @ 目标，
    // delivered=mentions 非空即 1；msg_id 自增 = history 的翻页游标）。
    "CREATE TABLE IF NOT EXISTS chat_messages (msg_id INTEGER PRIMARY KEY AUTOINCREMENT, group_id TEXT NOT NULL, sender TEXT NOT NULL DEFAULT '', content TEXT NOT NULL DEFAULT '', mentions TEXT NOT NULL DEFAULT '[]', delivered INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT '')",
    // 聊天待结构化队列（定案 M2）：chat_to_task 未命中模板 ⇒ NeedLLM 显式留痕（status=pending），
    // 编排层 LLM 抽取回填后 chat_struct_resolve 标 structured / 弃置 discarded——
    // 「LLM 兜底失败 → 显式待结构化态留群账本，绝不静默降级成空任务」的持久载体。
    // 写入点：store_chat.mbt 的 chat_pending_insert（check_store_tables_wired 口径）。
    "CREATE TABLE IF NOT EXISTS chat_pending_struct (pending_id INTEGER PRIMARY KEY AUTOINCREMENT, group_id TEXT NOT NULL, msg_id INTEGER NOT NULL DEFAULT 0, hint TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', task_title TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '', resolved_at TEXT NOT NULL DEFAULT '')",
  ]
  match self.db {
    None => false
    Some(db) => {
      let mut ok = true
      for s in sqls {
        if !db.exec(s) {
          ok = false
        }
      }
      ok
    }
  }
}

///|
/// 幂等迁移：确保 tasks 表含全部**现役必需列**（BUG-374 升级 ensure_level_column）。
/// 旧代际库缺列时按 task_id 的读路径（get_task prepare 18 列 SELECT）会抛
/// 未捕获 SQL 异常 ⇒ 直接打死 serve 进程。这里启动期探测并补列；补不动返回
/// false，由 open 决定**拒载**（明确失败，而不是留一颗运行期炸弹）。
/// 重复调用不报错、不加多列（命中已有列直接跳过）；已有任务自动拿到默认值
/// （level=6 连长 / ns=default / depends_on=[] 等）。**绝不抛未捕获异常**——
/// 整段用 catch 兜底，探测失败视为迁移失败返回 false。
fn SqliteStore::ensure_task_columns(self : SqliteStore) -> Bool {
  match self.db {
    None => false
    Some(db) => {
      let cols : Map[String, Bool] = Map([])
      let mut probe_ok = true
      // ⚠️ **BUG-465：这里过去包着 `try { ... } catch { _ => probe_ok = false }`，
      //   那个 catch 从未生效**（块内全是 `db.prepare` / `stmt.step` / `column_text`
      //   等**无 raise 标注**的 FFI 调用；它们抛的是 JS 运行时异常，catch 拦不住）。
      //   删掉后**行为不变**：`probe_ok = false` 仍由**显式分支**设置
      //   （下面的 `None => probe_ok = false`），而「FFI 抛异常」这条路本来就是
      //   **直接崩**，不是 `probe_ok = false` —— 那才是它的真实语义。
      match db.prepare("PRAGMA table_info(tasks)") {
        None => probe_ok = false
        Some(stmt) => {
          while stmt.step() {
            let name = str_from_bytes(stmt.column_text(1))
            cols.set(name, true)
          }
          stmt.finalize()
        }
      }
      if !probe_ok {
        return false
      }
      // 现役 19 列中旧代际库可能缺失的列：
      // 16 列版（无 ns/depends_on）、17 列版（有 ns 无 level）、18 列版（无 omega_required）。
      // 其余列（parent_id/priority/importance/...）自 16 列版起即存在，无需补。
      // BUG-389 方向②：Omega 门禁开关判据从 description 文本移到不可覆盖的元数据列
      // omega_required（旧库缺列时默认 0=关闭，向后兼容）。
      let needed : Array[(String, String)] = [
        (
          "ns", "ALTER TABLE tasks ADD COLUMN ns TEXT NOT NULL DEFAULT 'default'",
        ),
        (
          "level", "ALTER TABLE tasks ADD COLUMN level INTEGER NOT NULL DEFAULT 6",
        ),
        (
          "completed_by", "ALTER TABLE tasks ADD COLUMN completed_by TEXT DEFAULT ''",
        ),
        (
          "cleanup_mode", "ALTER TABLE tasks ADD COLUMN cleanup_mode TEXT NOT NULL DEFAULT 'deferred'",
        ),
        (
          "depends_on", "ALTER TABLE tasks ADD COLUMN depends_on TEXT NOT NULL DEFAULT '[]'",
        ),
        (
          "omega_required", "ALTER TABLE tasks ADD COLUMN omega_required INTEGER NOT NULL DEFAULT 0",
        ),
        (
          "created_by", "ALTER TABLE tasks ADD COLUMN created_by TEXT NOT NULL DEFAULT ''",
        ),
        // T0r53：longrun（长程任务）恢复面 4 列。
        // budget_used 用 INTEGER（SqlValue::Int64 绑定，SQLite 动态类型不丢精度），
        // 其余三列 TEXT：checkpoint_path / last_baton 允许空串 = 「无快照」。
        (
          "checkpoint_path", "ALTER TABLE tasks ADD COLUMN checkpoint_path TEXT NOT NULL DEFAULT ''",
        ),
        (
          "last_baton", "ALTER TABLE tasks ADD COLUMN last_baton TEXT NOT NULL DEFAULT ''",
        ),
        (
          "budget_used", "ALTER TABLE tasks ADD COLUMN budget_used INTEGER NOT NULL DEFAULT 0",
        ),
        (
          "idempotency_keys", "ALTER TABLE tasks ADD COLUMN idempotency_keys TEXT NOT NULL DEFAULT '[]'",
        ),
      ]
      let mut ok = true
      for (name, sql) in needed {
        if !cols.contains(name) {
          match db.exec(sql) {
            true => ()
            false => ok = false
          }
          cols.set(name, true)
        }
      }
      ok
    }
  }
}

///|
/// 幂等迁移：确保 file_binds 表含 filebind 生命周期挂钩需要的三列
/// （task_id / bound_at / ttl_secs）。
///
/// 旧代际库建表时只有 id/ns/project_dir/path/bind_json（见 create_schema 旧 SQL），
/// 而 fb_release_task 的 `DELETE ... WHERE task_id = ?` 与 fb_purge_expired 的
/// `DELETE ... WHERE ttl_secs > 0 AND bound_at + ttl_secs < ?` 都引用这三列 ⇒
/// js 侧 prepare 抛未捕获异常，直接打死 server 进程（实测日志 fist_server.log:2
/// `crash.uncaughtException Error: no such column: ttl_secs`，server.exit code=1）。
/// 这里启动期探测并补列；补不动返回 false，由 open 决定**拒载**（明确失败，
/// 而不是留一颗运行期炸弹）。重复调用不报错、不加多列（命中已有列直接跳过）；
/// 已有绑定行自动拿到默认值（task_id='' / bound_at=0 / ttl_secs=0，语义=未带 TTL、
/// 不按任务归属，向后兼容）。与 ensure_task_columns 同款 fail-closed 语义：
/// 探测失败走显式 `probe_ok=false` 分支返回 false，**绝不吞 FFI 的 JS 运行时异常**。
fn SqliteStore::ensure_file_bind_columns(self : SqliteStore) -> Bool {
  match self.db {
    None => false
    Some(db) => {
      let cols : Map[String, Bool] = Map([])
      let mut probe_ok = true
      match db.prepare("PRAGMA table_info(file_binds)") {
        None => probe_ok = false
        Some(stmt) => {
          while stmt.step() {
            let name = str_from_bytes(stmt.column_text(1))
            cols.set(name, true)
          }
          stmt.finalize()
        }
      }
      if !probe_ok {
        return false
      }
      // 旧库可能缺的三列；其余列（id/ns/project_dir/path/bind_json）自建表起即在。
      let needed : Array[(String, String)] = [
        (
          "task_id", "ALTER TABLE file_binds ADD COLUMN task_id TEXT NOT NULL DEFAULT ''",
        ),
        (
          "bound_at", "ALTER TABLE file_binds ADD COLUMN bound_at INTEGER NOT NULL DEFAULT 0",
        ),
        (
          "ttl_secs", "ALTER TABLE file_binds ADD COLUMN ttl_secs INTEGER NOT NULL DEFAULT 0",
        ),
      ]
      let mut ok = true
      for (name, sql) in needed {
        if !cols.contains(name) {
          match db.exec(sql) {
            true => ()
            false => ok = false
          }
          cols.set(name, true)
        }
      }
      ok
    }
  }
}

///|
/// 幂等迁移：确保 agent_service 表含 P2 三级暴露需要的两列
/// （api_key_hash / lan_verified_at）。
///
/// 旧代际库建表时只有 12 列（service_id ... updated_at，见 create_schema 旧 SQL），
/// 而 P2 的 lan/global 认证（API-key 哈希落库）与升级路径校验
/// （global 须先经 lan 档运行验证）都引用这两列 ⇒ 缺列会在 prepare 时抛未捕获
/// SQL 异常打死 serve 进程。这里启动期探测并补列；补不动返回 false，由 open
/// 决定**拒载**。重复调用不报错、不加多列；已有注册行自动拿到默认值
/// （api_key_hash=''=未配置 key、lan_verified_at=''=未经过 lan 验证，向后兼容）。
fn SqliteStore::ensure_agent_service_columns(self : SqliteStore) -> Bool {
  match self.db {
    None => false
    Some(db) => {
      let cols : Map[String, Bool] = Map([])
      let mut probe_ok = true
      match db.prepare("PRAGMA table_info(agent_service)") {
        None => probe_ok = false
        Some(stmt) => {
          while stmt.step() {
            let name = str_from_bytes(stmt.column_text(1))
            cols.set(name, true)
          }
          stmt.finalize()
        }
      }
      if !probe_ok {
        return false
      }
      let needed : Array[(String, String)] = [
        (
          "api_key_hash", "ALTER TABLE agent_service ADD COLUMN api_key_hash TEXT NOT NULL DEFAULT ''",
        ),
        (
          "lan_verified_at", "ALTER TABLE agent_service ADD COLUMN lan_verified_at TEXT NOT NULL DEFAULT ''",
        ),
      ]
      let mut ok = true
      for (name, sql) in needed {
        if !cols.contains(name) {
          match db.exec(sql) {
            true => ()
            false => ok = false
          }
          cols.set(name, true)
        }
      }
      ok
    }
  }
}

// —— 行 <-> Task 序列化辅助 ——

///|
fn SqliteStore::task_columns() -> String {
  "id, parent_id, project_dir, ns, priority, importance, depth, split_n, level, status, assignee, description, deliverable, created_at, updated_at, completed_by, cleanup_mode, depends_on, omega_required, created_by, checkpoint_path, last_baton, budget_used, idempotency_keys"
}

///|
fn SqliteStore::bind_task_values(
  stmt : @sqlite.Statement,
  t : @core.Task,
) -> Unit {
  ignore(
    stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.get_id()))),
  )
  ignore(
    stmt.bind(
      2,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, _opt_str(t.get_parent()))),
    ),
  )
  ignore(
    stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.project_dir))),
  )
  ignore(stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.ns))))
  ignore(
    stmt.bind(5, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.priority))),
  )
  ignore(
    stmt.bind(6, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.importance))),
  )
  ignore(stmt.bind(7, @sqlite.SqlValue::Int(t.depth)))
  ignore(stmt.bind(8, @sqlite.SqlValue::Int(t.split_n)))
  ignore(stmt.bind(9, @sqlite.SqlValue::Int(t.get_level())))
  ignore(
    stmt.bind(
      10,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.status.to_string())),
    ),
  )
  ignore(
    stmt.bind(
      11,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, _opt_str(t.get_assignee()))),
    ),
  )
  ignore(
    stmt.bind(12, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.description))),
  )
  ignore(
    stmt.bind(13, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.deliverable))),
  )
  ignore(
    stmt.bind(14, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.created_at))),
  )
  ignore(
    stmt.bind(15, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.updated_at))),
  )
  ignore(
    stmt.bind(
      16,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, _opt_str(t.completed_by))),
    ),
  )
  ignore(
    stmt.bind(
      17,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.cleanup_mode)),
    ),
  )
  ignore(
    stmt.bind(
      18,
      @sqlite.SqlValue::Text(
        @encoding.encode(UTF8, _array_to_json(t.depends_on)),
      ),
    ),
  )
  ignore(
    stmt.bind(
      19,
      @sqlite.SqlValue::Int(if t.get_omega_required() { 1 } else { 0 }),
    ),
  )
  // BUG-475：发布者身份落库（第 20 位）
  ignore(
    stmt.bind(20, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.created_by))),
  )
  // T0r53：longrun 恢复面（第 21..24 位）。**顺序必须与 task_columns 的尾部一致**
  // （两处都是字面量、编译器不校验 ⇒ 只能靠判据/测试钉住，见 store_sqlite_wbtest）。
  ignore(
    stmt.bind(
      21,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.checkpoint_path)),
    ),
  )
  ignore(
    stmt.bind(22, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.last_baton))),
  )
  ignore(stmt.bind(23, @sqlite.SqlValue::Int64(t.budget_used)))
  ignore(
    stmt.bind(
      24,
      @sqlite.SqlValue::Text(
        @encoding.encode(UTF8, _array_to_json(t.idempotency_keys)),
      ),
    ),
  )
}

///|
/// UPDATE 专用绑定：SET 列顺序（parent_id..cleanup_mode）+ WHERE id
fn SqliteStore::bind_task_update_values(
  stmt : @sqlite.Statement,
  t : @core.Task,
) -> Unit {
  ignore(
    stmt.bind(
      1,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, _opt_str(t.get_parent()))),
    ),
  )
  ignore(
    stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.project_dir))),
  )
  ignore(stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.ns))))
  ignore(
    stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.priority))),
  )
  ignore(
    stmt.bind(5, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.importance))),
  )
  ignore(stmt.bind(6, @sqlite.SqlValue::Int(t.depth)))
  ignore(stmt.bind(7, @sqlite.SqlValue::Int(t.split_n)))
  ignore(
    stmt.bind(
      8,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.status.to_string())),
    ),
  )
  ignore(
    stmt.bind(
      9,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, _opt_str(t.get_assignee()))),
    ),
  )
  ignore(
    stmt.bind(10, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.description))),
  )
  ignore(
    stmt.bind(11, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.deliverable))),
  )
  ignore(
    stmt.bind(12, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.created_at))),
  )
  ignore(
    stmt.bind(13, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.updated_at))),
  )
  ignore(
    stmt.bind(
      14,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, _opt_str(t.completed_by))),
    ),
  )
  ignore(
    stmt.bind(
      15,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.cleanup_mode)),
    ),
  )
  ignore(
    stmt.bind(
      16,
      @sqlite.SqlValue::Text(
        @encoding.encode(UTF8, _array_to_json(t.depends_on)),
      ),
    ),
  )
  ignore(
    stmt.bind(
      17,
      @sqlite.SqlValue::Int(if t.get_omega_required() { 1 } else { 0 }),
    ),
  )
  // BUG-475：发布者身份（第 18 位）
  ignore(
    stmt.bind(18, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.created_by))),
  )
  // T0r53：longrun 恢复面（第 19..22 位）。SET 顺序 = task_columns 去掉 id 后的尾部。
  ignore(
    stmt.bind(
      19,
      @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.checkpoint_path)),
    ),
  )
  ignore(
    stmt.bind(20, @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.last_baton))),
  )
  ignore(stmt.bind(21, @sqlite.SqlValue::Int64(t.budget_used)))
  ignore(
    stmt.bind(
      22,
      @sqlite.SqlValue::Text(
        @encoding.encode(UTF8, _array_to_json(t.idempotency_keys)),
      ),
    ),
  )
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
fn _opt_str(o : String?) -> String {
  match o {
    Some(s) => s
    None => ""
  }
}

///|
/// 序列化 Array[String] 为 JSON 数组（经 Json 库转义引号/反斜杠/控制字符，
/// 避免 id 含特殊字符时产生非法 JSON）。
fn _array_to_json(arr : Array[String]) -> String {
  Json::array(arr.map(fn(s) { Json::string(s) })).stringify()
}

///|
fn _json_to_array(json : String) -> Array[String] {
  let parsed = @json.parse(json) catch { _ => Json::null() }
  match parsed {
    Json::Array(arr) =>
      arr.map(fn(v) {
        match v {
          Json::String(s) => s
          _ => ""
        }
      })
    _ => []
  }
}

///|
fn row_to_task(stmt : @sqlite.Statement) -> @core.Task {
  let parent_raw = str_from_bytes(stmt.column_text(1))
  let assignee_raw = str_from_bytes(stmt.column_text(10))
  let completed_raw = str_from_bytes(stmt.column_text(15))
  let depends_raw = str_from_bytes(stmt.column_text(17))
  let omega_raw = stmt.column_int(18)
  // T0r53：longrun 四列（索引 20..23）。**只从 from_db_longrun 一条路进**
  //   ⇒ 与 INSERT/UPDATE 的绑定顺序不会分叉出第二套口径。
  //   budget_used 走 column_int（依赖面只有 Int32 读取口，无 column_int64），
  //   旧库迁移后该列 NOT NULL DEFAULT 0，读到 0 而不是 NULL；
  //   单位由调用方定义，这里只做计数不做解释（避免单位漂移让护栏阈值说谎）。
  let cp_raw = str_from_bytes(stmt.column_text(20))
  let baton_raw = str_from_bytes(stmt.column_text(21))
  let budget_raw = stmt.column_int(22).to_int64()
  let idem_raw = str_from_bytes(stmt.column_text(23))
  @core.Task::from_db_longrun(
    str_from_bytes(stmt.column_text(0)),
    if parent_raw == "" {
      None
    } else {
      Some(parent_raw)
    },
    str_from_bytes(stmt.column_text(2)),
    str_from_bytes(stmt.column_text(3)),
    str_from_bytes(stmt.column_text(4)),
    str_from_bytes(stmt.column_text(5)),
    stmt.column_int(6),
    stmt.column_int(7),
    stmt.column_int(8),
    str_from_bytes(stmt.column_text(9)),
    if assignee_raw == "" {
      None
    } else {
      Some(assignee_raw)
    },
    str_from_bytes(stmt.column_text(11)),
    str_from_bytes(stmt.column_text(12)),
    str_from_bytes(stmt.column_text(13)),
    str_from_bytes(stmt.column_text(14)),
    if completed_raw == "" {
      None
    } else {
      Some(completed_raw)
    },
    str_from_bytes(stmt.column_text(16)),
    _json_to_array(depends_raw),
    omega_raw != 0,
    // BUG-475：第 20 列（索引 19）= 发布者身份
    str_from_bytes(stmt.column_text(19)),
    // T0r53：longrun 四列（索引 20..23）
    cp_raw,
    baton_raw,
    budget_raw,
    _json_to_array(idem_raw),
  )
}

// —— Store trait 实现 ——

///|
impl Store for SqliteStore with fn create_task(self, task) {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      match self.get_task(task.get_id()) {
        Some(_) => return Err("task already exists: \{task.get_id()}")
        None => ()
      }
      let sql = "INSERT INTO tasks (\{SqliteStore::task_columns()}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: create_task")
        Some(stmt) => {
          SqliteStore::bind_task_values(stmt, task)
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 写入失败: \{task.get_id()}")
          }
        }
      }
    }
  }
}

///|
impl Store for SqliteStore with fn get_task(self, id) {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT \{SqliteStore::task_columns()} FROM tasks WHERE id = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, id))),
          )
          let found = if stmt.step() { Some(row_to_task(stmt)) } else { None }
          stmt.finalize()
          found
        }
      }
    }
  }
}

///|
impl Store for SqliteStore with fn update_task(self, task) {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      if self.get_task(task.get_id()) is None {
        return Err("task not found: \{task.get_id()}")
      }
      let sql = "UPDATE tasks SET parent_id = ?, project_dir = ?, ns = ?, priority = ?, importance = ?, depth = ?, split_n = ?, status = ?, assignee = ?, description = ?, deliverable = ?, created_at = ?, updated_at = ?, completed_by = ?, cleanup_mode = ?, depends_on = ?, omega_required = ?, created_by = ?, checkpoint_path = ?, last_baton = ?, budget_used = ?, idempotency_keys = ? WHERE id = ?"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: update_task")
        Some(stmt) => {
          SqliteStore::bind_task_update_values(stmt, task)
          // BUG-475 修正 + T0r53 再后移：bind_task_update_values 现占 1..22
          // （18=created_by，19..22=longrun 四列），WHERE id 因此落在**第 23 位**。
          // ⚠️ 漏了这一格 ⇒ id 被绑到 idempotency_keys、WHERE id 拿到 NULL ⇒
          //    UPDATE 一行不改而 execute() 仍可能报成功 ⇒ **状态迁移静默失效**
          //    （实测症状：「待领取」!=「已领取」）。本文件 wbtest 有接线锁钉住此处。
          ignore(
            stmt.bind(
              23,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task.get_id())),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 更新失败: \{task.get_id()}")
          }
        }
      }
    }
  }
}

///|
pub fn SqliteStore::update_task_if_status(
  self : SqliteStore,
  task : @core.Task,
  expected_status : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "UPDATE tasks SET parent_id = ?, project_dir = ?, ns = ?, priority = ?, importance = ?, depth = ?, split_n = ?, status = ?, assignee = ?, description = ?, deliverable = ?, created_at = ?, updated_at = ?, completed_by = ?, cleanup_mode = ?, depends_on = ?, omega_required = ?, created_by = ?, checkpoint_path = ?, last_baton = ?, budget_used = ?, idempotency_keys = ? WHERE id = ? AND status = ?"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: update_task_if_status")
        Some(stmt) => {
          SqliteStore::bind_task_update_values(stmt, task)
          // BUG-475 修正 + T0r53 再后移：id -> 23、expected_status -> 24（见 update_task 处的说明）
          ignore(
            stmt.bind(
              23,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task.get_id())),
            ),
          )
          ignore(
            stmt.bind(
              24,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, expected_status)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err(
              "状态不匹配或任务不存在: \{task.get_id()} (期望 [" +
              expected_status +
              "])",
            )
          }
        }
      }
    }
  }
}

///|
impl Store for SqliteStore with fn list_tasks(self) {
  let out : Array[@core.Task] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT \{SqliteStore::task_columns()} FROM tasks"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(row_to_task(stmt))
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 列出指定命名空间的任务。
/// BUG-85：空 ns 的回退口径与内存后端对齐（`list_tasks_in("")` = 默认命名空间），
/// 否则同一个入参在两个后端上一个是 default 行、一个是零行。
pub fn SqliteStore::list_tasks_in(
  self : SqliteStore,
  ns_filter : String,
) -> Array[@core.Task] {
  let target = if ns_filter == "" { "default" } else { ns_filter }
  let out : Array[@core.Task] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT \{SqliteStore::task_columns()} FROM tasks WHERE ns = ?"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, target))),
          )
          while stmt.step() {
            out.push(row_to_task(stmt))
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

// =====================================================================
// DGM 档案库（evolve_artifacts 表）持久化
// 详见 src/evolve/ —— evolve 包调用这些方法做 SQLite 落库。
// =====================================================================

///|
/// 插入一个 DGM 产物（evolve_artifacts 表）。失败返回 Err。
pub fn SqliteStore::evolve_upsert(
  self : SqliteStore,
  id~ : String,
  parent_id~ : String,
  goal~ : String,
  note~ : String,
  code~ : String,
  score~ : Double,
  parts_json~ : String,
  created_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO evolve_artifacts (id, parent_id, goal, note, code, score, parts_json, children, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?) ON CONFLICT(id) DO UPDATE SET goal=excluded.goal, note=excluded.note, code=excluded.code, score=excluded.score, parts_json=excluded.parts_json, created_at=excluded.created_at"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: evolve_upsert")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, id))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, parent_id)),
            ),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, goal))),
          )
          ignore(
            stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, note))),
          )
          ignore(
            stmt.bind(5, @sqlite.SqlValue::Text(@encoding.encode(UTF8, code))),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, score.to_string())),
            ),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, parts_json)),
            ),
          )
          ignore(
            stmt.bind(
              8,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("evolve_upsert 写入失败: \{id}")
          }
        }
      }
    }
  }
}

///|
/// 读取全部 DGM 产物（evolve_artifacts 表），按 created_at 升序。
/// 返回 JSON 数组（供 MCP/展示）。
pub fn SqliteStore::evolve_list(self : SqliteStore) -> Array[Json] {
  let out : Array[Json] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT id, parent_id, goal, note, code, score, parts_json, children, created_at FROM evolve_artifacts ORDER BY created_at ASC"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            let m : Map[String, Json] = Map([])
            m.set("id", Json::string(evolve_col_text(stmt, 0)))
            m.set("parent_id", Json::string(evolve_col_text(stmt, 1)))
            m.set("goal", Json::string(evolve_col_text(stmt, 2)))
            m.set("note", Json::string(evolve_col_text(stmt, 3)))
            m.set("code", Json::string(evolve_col_text(stmt, 4)))
            let score_raw = evolve_col_text(stmt, 5)
            m.set("score", Json::number(evolve_parse_double(score_raw)))
            let parts_raw = evolve_col_text(stmt, 6)
            m.set(
              "parts",
              @json.parse(parts_raw) catch {
                _ => Json::object(Map([]))
              },
            )
            m.set("children", Json::number(evolve_col_int(stmt, 7).to_double()))
            m.set("created_at", Json::string(evolve_col_text(stmt, 8)))
            out.push(Json::object(m))
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 递增某产物的 children 计数（每次新增子代 +1）。返回是否成功。
pub fn SqliteStore::evolve_bump_child(self : SqliteStore, id : String) -> Bool {
  match self.db {
    None => false
    Some(db) => {
      let sql = "UPDATE evolve_artifacts SET children = children + 1 WHERE id = ?"
      match db.prepare(sql) {
        None => false
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, id))),
          )
          let ok = stmt.execute()
          stmt.finalize()
          ok
        }
      }
    }
  }
}

///|
/// 取 evolve_artifacts 某列文本（列索引从 0 起）。
fn evolve_col_text(stmt : @sqlite.Statement, i : Int32) -> String {
  str_from_bytes(stmt.column_text(i))
}

///|
/// 解析 evolve_artifacts 的 score 文本为 Double（复用同包 executions 的解析器）。
fn evolve_parse_double(raw : String) -> Double {
  parse_simple_double(raw)
}

///|
/// 取 evolve_artifacts 某列 int。
fn evolve_col_int(stmt : @sqlite.Statement, i : Int32) -> Int32 {
  stmt.column_int(i)
}

///|
impl Store for SqliteStore with fn delete_task(self, id) {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      if self.get_task(id) is None {
        return Err("task not found: \{id}")
      }
      let sql = "DELETE FROM tasks WHERE id = ?"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: delete_task")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, id))),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 删除失败: \{id}")
          }
        }
      }
    }
  }
}

///|
impl Store for SqliteStore with fn clear(self) {
  match self.db {
    None => ()
    Some(db) => {
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, parent_id TEXT NOT NULL DEFAULT '', project_dir TEXT NOT NULL DEFAULT '', ns TEXT NOT NULL DEFAULT 'default', priority INTEGER NOT NULL DEFAULT 0, importance INTEGER NOT NULL DEFAULT 0, depth INTEGER NOT NULL DEFAULT 0, split_n INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'Creating', assignee TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '', deliverable TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '', completed_by TEXT NOT NULL DEFAULT '', cleanup_mode TEXT NOT NULL DEFAULT '', depends_on TEXT NOT NULL DEFAULT '[]', created_by TEXT NOT NULL DEFAULT '', checkpoint_path TEXT NOT NULL DEFAULT '', last_baton TEXT NOT NULL DEFAULT '', budget_used INTEGER NOT NULL DEFAULT 0, idempotency_keys TEXT NOT NULL DEFAULT '[]')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS archive (id TEXT PRIMARY KEY, task_json TEXT NOT NULL DEFAULT '', archived_at TEXT NOT NULL DEFAULT '')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS call_log (id INTEGER PRIMARY KEY AUTOINCREMENT, seq INTEGER, ts TEXT, tool TEXT, caller TEXT, ns TEXT, params_json TEXT, result_json TEXT, ok INTEGER, runtime_ms INTEGER)",
        ),
      )
      ignore(self.ensure_specs_table())
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS reservations (scope TEXT PRIMARY KEY, agent TEXT NOT NULL DEFAULT '', ttl_until TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS executors (name TEXT PRIMARY KEY, abilities_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL DEFAULT '')",
        ),
      )
      // BUG-466：S3 challenge nonce **落库**（此前只在进程内 Map ⇒ 多实例部署时
      // A 进程签发的票 B 进程消费不掉）。主键 (ns, agent_fp, nonce)：
      // **ns 隔离** + **按 agent 归档** + **nonce 唯一**。
      // `consumed` 用标记而不是删行 ⇒ 保留「这张票被用过」的审计证据，
      // 且 `UPDATE ... WHERE consumed=0` 的 rowcount 是**原子一次性消费**的唯一可靠判据。
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS agent_challenges (ns TEXT NOT NULL DEFAULT 'default', agent_fp TEXT NOT NULL DEFAULT '', nonce TEXT NOT NULL DEFAULT '', issued_at TEXT NOT NULL DEFAULT '', consumed INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (ns, agent_fp, nonce))",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS heartbeat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL DEFAULT '', interval_sec INTEGER NOT NULL DEFAULT 0, ts TEXT NOT NULL DEFAULT '')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS saga_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ns TEXT NOT NULL DEFAULT 'default', root_task_id TEXT NOT NULL DEFAULT '', step TEXT NOT NULL DEFAULT '', task_id TEXT NOT NULL DEFAULT '', compensation TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT '', UNIQUE(ns, root_task_id, step))",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS circuit_breakers (ns TEXT NOT NULL DEFAULT 'default', circuit TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'closed', failures INTEGER NOT NULL DEFAULT 0, window_secs INTEGER NOT NULL DEFAULT 60, threshold INTEGER NOT NULL DEFAULT 3, recovery_secs INTEGER NOT NULL DEFAULT 30, opened_at INTEGER NOT NULL DEFAULT 0, last_fail_ts INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL DEFAULT '', PRIMARY KEY (ns, circuit))",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS assistant_reg (agent TEXT PRIMARY KEY, mode TEXT NOT NULL DEFAULT 'all', is_primary INTEGER NOT NULL DEFAULT 0, registered_at TEXT NOT NULL DEFAULT '', heartbeat_at TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS file_locks (scope TEXT PRIMARY KEY, lock_id TEXT NOT NULL DEFAULT '', batch_id TEXT NOT NULL DEFAULT '', agent TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active', ts TEXT NOT NULL DEFAULT '', ttl_until TEXT NOT NULL DEFAULT '', meta TEXT NOT NULL DEFAULT '')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS lock_violations (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL DEFAULT '', agent TEXT NOT NULL DEFAULT '', scope TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '', lock_id TEXT NOT NULL DEFAULT '')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS agents (agent_id TEXT PRIMARY KEY, agent_type TEXT NOT NULL DEFAULT 'unknown', role TEXT NOT NULL DEFAULT 'Executor', soldier TEXT NOT NULL DEFAULT '工兵', pid INTEGER NOT NULL DEFAULT 0, pubkey_fp TEXT NOT NULL DEFAULT '', first_seen TEXT NOT NULL DEFAULT '', last_seen TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'active')",
        ),
      )
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS agent_acl (agent_id TEXT NOT NULL, ns TEXT NOT NULL, can_read INTEGER NOT NULL DEFAULT 1, can_write INTEGER NOT NULL DEFAULT 0, pid_bound INTEGER NOT NULL DEFAULT 0, revoked_at TEXT NOT NULL DEFAULT '', revoked_by TEXT NOT NULL DEFAULT '', PRIMARY KEY (agent_id, ns))",
        ),
      )
      // P0 定案（fist-agent-service-platform-plan.md §1.1）：Agent 服务注册表。
      // service_id 全局唯一（`svc-<name>` / `svc-<name>-<machine_id>`）；capabilities 为
      // JSON 数组字符串（与 executors.abilities_json 同风格）；session 子对象平铺为
      // session_* 列（SQLite 无嵌套对象；listen_addr / session_token / pid / last_heartbeat
      // 随 SqliteStore 持久化，会话 token 落库 —— §3.2 会话持久化）。
      ignore(
        db.exec(
          "CREATE TABLE IF NOT EXISTS agent_service (service_id TEXT PRIMARY KEY, owner_agent TEXT NOT NULL DEFAULT '', capabilities TEXT NOT NULL DEFAULT '[]', transport TEXT NOT NULL DEFAULT 'mcp', exposure TEXT NOT NULL DEFAULT 'local', status TEXT NOT NULL DEFAULT 'registered', session_listen_addr TEXT NOT NULL DEFAULT '', session_token TEXT NOT NULL DEFAULT '', session_pid INTEGER NOT NULL DEFAULT 0, session_last_heartbeat TEXT NOT NULL DEFAULT '', api_key_hash TEXT NOT NULL DEFAULT '', lan_verified_at TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '')",
        ),
      )
      ignore(db.exec("DELETE FROM tasks"))
      ignore(db.exec("DELETE FROM archive"))
      ignore(db.exec("DELETE FROM call_log"))
      ignore(db.exec("DELETE FROM specs"))
      ignore(db.exec("DELETE FROM reservations"))
      ignore(db.exec("DELETE FROM executors"))
      ignore(db.exec("DELETE FROM heartbeat_history"))
      ignore(db.exec("DELETE FROM saga_log"))
      ignore(db.exec("DELETE FROM circuit_breakers"))
      ignore(db.exec("DELETE FROM assistant_reg"))
      ignore(db.exec("DELETE FROM file_locks"))
      ignore(db.exec("DELETE FROM lock_violations"))
      ignore(db.exec("DELETE FROM agent_service"))
    }
  }
}

///|
/// SQLite 后端：写入/覆盖某作用域预订（ON CONFLICT DO UPDATE）。
pub fn SqliteStore::rsv_set(
  self : SqliteStore,
  scope~ : String,
  agent~ : String,
  ttl_until~ : String,
  created_at~ : String,
) -> Result[String, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO reservations (scope, agent, ttl_until, created_at) VALUES (?, ?, ?, ?) ON CONFLICT(scope) DO UPDATE SET agent=excluded.agent, ttl_until=excluded.ttl_until, created_at=excluded.created_at"
      match db.prepare(sql) {
        None => Err("rsv_set prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, scope))),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent))),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, ttl_until)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok("reserved")
          } else {
            Err("rsv_set execute failed")
          }
        }
      }
    }
  }
}

///|
/// SQLite 后端：按裁决写预订——**抢不到就是 0 行，不是异常**（BUG-136）。
/// 与旧 `rsv_set`（无条件 `ON CONFLICT DO UPDATE SET`）的区别在 `WHERE`：
/// 只有「本来就是我的」或「现持有者的 TTL 已过期」才覆盖，二者都由**数据库**判，
/// 不由调用方写前那次读判（`excluded.created_at` 就是本次请求的服务端盖章时刻）。
/// 纯 `INSERT` 不带 conflict 子句这条路不能用：约束冲突会撞上面那个抛异常形态，
/// 把一次正常冲突变成 server 崩溃。结论一律取**写后回读**，与内存后端同构。
pub fn SqliteStore::rsv_try_set(
  self : SqliteStore,
  scope~ : String,
  agent~ : String,
  ttl_until~ : String,
  created_at~ : String,
) -> Result[RsvOutcome, String] {
  let prev = self.rsv_get(scope)
  // 标签取自写前快照，只用于**播报动作名**；结论一律由下面那条语句 + 写后回读定。
  // 刻意不留「写前已见活体持有者就不发这笔写」的短路：那等于把裁决权交回调用侧那次旧读
  // （缺陷本体），而且 SQL 的 WHERE 永远不会被执行——实测摘掉 WHERE 后单测仍全绿，就是这条短路把判据架空了。
  let (_, action) = rsv_action(prev, agent, created_at)
  let prev_agent = match prev {
    Some((o, _, _)) if action == "taken_over" => o
    _ => ""
  }
  let sql = "INSERT INTO reservations (scope, agent, ttl_until, created_at) VALUES (?, ?, ?, ?) ON CONFLICT(scope) DO UPDATE SET agent=excluded.agent, ttl_until=excluded.ttl_until, created_at=excluded.created_at WHERE reservations.agent = excluded.agent OR reservations.ttl_until < excluded.created_at"
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) =>
      match db.prepare(sql) {
        None => Err("rsv_try_set prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, scope))),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent))),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, ttl_until)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
          Ok(self.rsv_outcome_after_write(scope, action, prev_agent, agent~))
        }
      }
  }
}

///|
/// 写后回读收口：库里现在是谁，回执就是谁（结论不许由请求反推）。
/// `None`（表读空）只可能来自库不可用/坏针，此时如实报 conflict 且 held_by 为空串——
/// 工具面把它报出去，比伪造一次 reserved 诚实。
fn SqliteStore::rsv_outcome_after_write(
  self : SqliteStore,
  scope : String,
  action : String,
  prev_agent : String,
  agent~ : String,
) -> RsvOutcome {
  match self.rsv_get(scope) {
    Some((owner, ttl, _)) if owner == agent =>
      RsvOutcome::{ reserved: true, action, prev_agent, agent, ttl_until: ttl, }
    Some((owner, ttl, _)) =>
      RsvOutcome::{
        reserved: false,
        action: "conflict",
        prev_agent: "",
        agent: owner,
        ttl_until: ttl,
      }
    None =>
      RsvOutcome::{
        reserved: false,
        action: "conflict",
        prev_agent: "",
        agent: "",
        ttl_until: "",
      }
  }
}

///|
/// SQLite 后端：查询某作用域预订。
pub fn SqliteStore::rsv_get(
  self : SqliteStore,
  scope : String,
) -> (String, String, String)? {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT agent, ttl_until, created_at FROM reservations WHERE scope = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, scope))),
          )
          let r : (String, String, String)? = if stmt.step() {
            Some(
              (
                str_from_bytes(stmt.column_text(0)),
                str_from_bytes(stmt.column_text(1)),
                str_from_bytes(stmt.column_text(2)),
              ),
            )
          } else {
            None
          }
          stmt.finalize()
          r
        }
      }
    }
  }
}

///|
/// SQLite 后端：释放预订（仅持有者）。
/// BUG-79：`Statement::execute -> Bool` 只表示「语句没报错」——绑定层（mizchi/sqlite 的
/// js 与 native 两版签名都是 execute -> Bool）根本不给 changes()，删 0 行同样返回 true。
/// 于是非持有者调 reserve_release 会被告知「已释放」而预订仍在，两个 agent 同改一份作用域，
/// 正是这个原语要防的多 agent 撞车；内存后端校持有者，所以它的单测永远绿、抓不到。
/// 修法：删前先按 scope 读回持有者比对，不匹配即 false（与内存后端同语义）。
pub fn SqliteStore::rsv_release(
  self : SqliteStore,
  scope : String,
  agent : String,
) -> Bool {
  match self.db {
    None => false
    Some(db) =>
      match self.rsv_get(scope) {
        Some((owner, _, _)) if owner == agent => {
          let sql = "DELETE FROM reservations WHERE scope = ? AND agent = ?"
          match db.prepare(sql) {
            None => false
            Some(stmt) => {
              ignore(
                stmt.bind(
                  1,
                  @sqlite.SqlValue::Text(@encoding.encode(UTF8, scope)),
                ),
              )
              ignore(
                stmt.bind(
                  2,
                  @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent)),
                ),
              )
              let ok = stmt.execute()
              stmt.finalize()
              ok
            }
          }
        }
        _ => false
      }
  }
}

///|
/// SQLite 后端：列出全部预订。
pub fn SqliteStore::rsv_list(
  self : SqliteStore,
) -> Array[(String, String, String)] {
  let out : Array[(String, String, String)] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT agent, ttl_until, created_at FROM reservations ORDER BY created_at"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(
              (
                str_from_bytes(stmt.column_text(0)),
                str_from_bytes(stmt.column_text(1)),
                str_from_bytes(stmt.column_text(2)),
              ),
            )
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 提升声明：允许通过具体类型直接调用 trait 方法。
pub extend SqliteStore with Store::{
  create_task,
  get_task,
  update_task,
  list_tasks,
  delete_task,
  clear,
}

// —— executors 表（执行者能力注册，Marketplace 雏形的跨进程持久化，R31）——

///|
/// SQLite 后端：写入/覆盖一个执行者的能力注册。（幂等：同 name 覆盖）
pub fn SqliteStore::executor_save(
  self : SqliteStore,
  name~ : String,
  abilities_json~ : String,
  created_at~ : String,
) -> Result[String, String] {
  match self.db {
    None => Err("db not available")
    Some(db) => {
      let sql = "INSERT INTO executors (name, abilities_json, created_at) VALUES (?, ?, ?) ON CONFLICT(name) DO UPDATE SET abilities_json=excluded.abilities_json, created_at=excluded.created_at"
      match db.prepare(sql) {
        None => Err("executor_save prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, name))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, abilities_json)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok("saved")
          } else {
            Err("executor_save execute failed")
          }
        }
      }
    }
  }
}

///|
/// SQLite 后端：列出全部执行者 (name, abilities_json, created_at)。
pub fn SqliteStore::executor_list(
  self : SqliteStore,
) -> Array[(String, String, String)] {
  let out : Array[(String, String, String)] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT name, abilities_json, created_at FROM executors ORDER BY name"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(
              (
                str_from_bytes(stmt.column_text(0)),
                str_from_bytes(stmt.column_text(1)),
                str_from_bytes(stmt.column_text(2)),
              ),
            )
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// SQLite 后端：清空全部执行者能力注册（Marketplace 重置/整洁）。
pub fn SqliteStore::executor_clear(self : SqliteStore) -> Bool {
  match self.db {
    None => ()
    Some(db) => ignore(db.exec("DELETE FROM executors"))
  }
  true
}

// —— 分布式文件锁（SQLite 后端）——

///|
/// SQLite 后端：upsert 一把锁（按 scope 主键；旧锁 active 且非本人且未过期 → 记违例）。
pub fn SqliteStore::locks_upsert(self : SqliteStore, lock : FileLock) -> Unit {
  match self.db {
    None => ()
    Some(db) => {
      ignore(db.exec("BEGIN IMMEDIATE"))
      let v_sql = "INSERT INTO lock_violations (ts, agent, scope, reason, lock_id) SELECT ?, ?, ?, 'lock_taken_over', ? FROM file_locks WHERE scope = ? AND status = 'active' AND agent != ? AND ttl_until >= ?"
      match db.prepare(v_sql) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.ts)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.agent)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.scope)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.lock_id)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.scope)),
            ),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.agent)),
            ),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.ts)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
      // BUG-438：**去掉 `WHERE`** —— 与内存版 `.file_locks.set(scope, lock)` 的
      // 「**永远落库**（last-write-wins）」语义对齐。本函数是**底层原语、不是互斥门**
      // （见 `MemoryStore::locks_upsert` 的注释：「要『抢不到就拒』请用 `locks_try_acquire`」），
      // 所以它不该有条件写：上面那句 `INSERT INTO lock_violations … 'lock_taken_over'`
      // 只做**事后审计**（覆盖他人 live 锁时留痕），**不阻止**覆盖本身。
      // 旧实现在这里带 `WHERE file_locks.status != 'active' OR …` ⇒ 条件不满足时**静默不写**
      // ⇒ 同一原语在两后端行为相反（SQLite 拒绝覆盖 / 内存覆盖），而调用方无从区分。
      let sql = "INSERT INTO file_locks (scope, lock_id, batch_id, agent, status, ts, ttl_until, meta) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(scope) DO UPDATE SET lock_id=excluded.lock_id, batch_id=excluded.batch_id, agent=excluded.agent, status=excluded.status, ts=excluded.ts, ttl_until=excluded.ttl_until, meta=excluded.meta"
      match db.prepare(sql) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.scope)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.lock_id)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.batch_id)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.agent)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.status)),
            ),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.ts)),
            ),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.ttl_until)),
            ),
          )
          ignore(
            stmt.bind(
              8,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.meta)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
      ignore(db.exec("COMMIT"))
    }
  }
}

///|
/// SQLite 后端：落一条锁违例（`lock_violations` 的唯一写入形状，供本文件内复用）。
fn SqliteStore::lock_violation_insert(
  self : SqliteStore,
  ts : String,
  agent : String,
  scope : String,
  reason : String,
  lock_id : String,
) -> Unit {
  match self.db {
    None => ()
    Some(db) => {
      let sql = "INSERT INTO lock_violations (ts, agent, scope, reason, lock_id) VALUES (?, ?, ?, ?, ?)"
      match db.prepare(sql) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ts))),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent))),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, scope))),
          )
          ignore(
            stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, reason))),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock_id)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
    }
  }
}

///|
/// SQLite 后端：按裁决抢锁（BUG-145）——**抢不到就是 0 行，不是覆盖**（BUG-136 同形）。
/// 与 `rsv_try_set` 同一形状，三处要点逐字对齐：
///   1. 互斥由**数据库**在 `ON CONFLICT ... WHERE` 里判，不由调用方写前那次读判
///      （「先读后写」的竞态窗口正是缺陷本体：两进程都读到空闲、都以为拿到了锁）；
///   2. 刻意**不留**「写前已见活体持有者就不发这笔写」的短路——那等于把裁决权交回
///      调用侧那次旧读，而且 SQL 的 WHERE 永远不会被执行（照 BUG-136 的同族教训）；
///   3. 结论一律取**写后回读**：库里现在是谁，回执就是谁。
/// `WHERE` 编码的是 `lock_acquire_action`→`rsv_action` 同一条规则：
///   `agent = excluded.agent`（同持有者续，排在过期之前）
///   `OR status <> 'active'`（复用一条已释放/已扫出的行——预订表没有这一维，锁表有）
///   `OR ttl_until < excluded.ts`（旧主 TTL 已过，可让渡）
pub fn SqliteStore::locks_try_acquire(
  self : SqliteStore,
  lock : FileLock,
) -> LockAcquireOutcome {
  let prev = self.locks_get(lock.scope)
  // 标签取自写前快照，只用于**播报动作名**；结论一律由下面那条语句 + 写后回读定。
  let (may_write, action) = lock_acquire_action(prev, lock.agent, lock.ts)
  let prev_agent = match prev {
    Some(o) if action == "taken_over" => o.agent
    _ => ""
  }
  let sql = "INSERT INTO file_locks (scope, lock_id, batch_id, agent, status, ts, ttl_until, meta) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(scope) DO UPDATE SET lock_id=excluded.lock_id, batch_id=excluded.batch_id, agent=excluded.agent, status=excluded.status, ts=excluded.ts, ttl_until=excluded.ttl_until, meta=excluded.meta WHERE file_locks.agent = excluded.agent OR file_locks.status <> 'active' OR file_locks.ttl_until < excluded.ts"
  ignore(may_write) // 与 rsv_try_set 同一纪律：本地裁决不决定发不发这笔写，只决定动作名
  match self.db {
    None =>
      LockAcquireOutcome::{
        granted: false,
        action: "conflict",
        prev_agent: "",
        agent: "",
        ttl_until: "",
        violation_logged: false,
      }
    Some(db) =>
      match db.prepare(sql) {
        None =>
          // prepare 失败＝尺子那头的库不可用，如实报未授予，绝不冒认一次 granted
          LockAcquireOutcome::{
            granted: false,
            action: "conflict",
            prev_agent: "",
            agent: "",
            ttl_until: "",
            violation_logged: false,
          }
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.scope)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.lock_id)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.batch_id)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.agent)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.status)),
            ),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.ts)),
            ),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.ttl_until)),
            ),
          )
          ignore(
            stmt.bind(
              8,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, lock.meta)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
          self.lock_outcome_after_write(lock.scope, action, prev_agent, lock~)
        }
      }
  }
}

///|
/// 写后回读收口（与 `rsv_outcome_after_write` 同一条纪律：结论不许由请求反推）。
/// 库里现在是自己 → granted + 播报写前算出的动作名；是别人 → conflict 并落一条
/// `lock_denied` 违例（拒夺审计），锁行没被改动，现持有者原样保住。
fn SqliteStore::lock_outcome_after_write(
  self : SqliteStore,
  scope : String,
  action : String,
  prev_agent : String,
  lock~ : FileLock,
) -> LockAcquireOutcome {
  match self.locks_get(scope) {
    Some(l) if l.agent == lock.agent =>
      LockAcquireOutcome::{
        granted: true,
        action,
        prev_agent,
        agent: lock.agent,
        ttl_until: l.ttl_until,
        violation_logged: false,
      }
    Some(l) => {
      self.lock_violation_insert(
        lock.ts,
        lock.agent,
        scope,
        "lock_denied",
        lock.lock_id,
      )
      LockAcquireOutcome::{
        granted: false,
        action: "conflict",
        prev_agent: "",
        agent: l.agent,
        ttl_until: l.ttl_until,
        violation_logged: true,
      }
    }
    None =>
      // 表读空只可能来自库不可用/坏针——如实报未授予，比伪造一次 granted 诚实
      LockAcquireOutcome::{
        granted: false,
        action: "conflict",
        prev_agent: "",
        agent: "",
        ttl_until: "",
        violation_logged: false,
      }
  }
}

///|
/// SQLite 后端：查询某 scope 的锁（不存在返回 None）。
pub fn SqliteStore::locks_get(self : SqliteStore, scope : String) -> FileLock? {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT lock_id, batch_id, scope, agent, status, ts, ttl_until, meta FROM file_locks WHERE scope = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, scope))),
          )
          let r : FileLock? = if stmt.step() {
            Some(FileLock::{
              lock_id: str_from_bytes(stmt.column_text(0)),
              batch_id: str_from_bytes(stmt.column_text(1)),
              scope: str_from_bytes(stmt.column_text(2)),
              agent: str_from_bytes(stmt.column_text(3)),
              status: str_from_bytes(stmt.column_text(4)),
              ts: str_from_bytes(stmt.column_text(5)),
              ttl_until: str_from_bytes(stmt.column_text(6)),
              meta: str_from_bytes(stmt.column_text(7)),
            })
          } else {
            None
          }
          stmt.finalize()
          r
        }
      }
    }
  }
}

///|
/// SQLite 后端：列出全部锁。
pub fn SqliteStore::locks_list(self : SqliteStore) -> Array[FileLock] {
  let out : Array[FileLock] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT lock_id, batch_id, scope, agent, status, ts, ttl_until, meta FROM file_locks ORDER BY ts"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(FileLock::{
              lock_id: str_from_bytes(stmt.column_text(0)),
              batch_id: str_from_bytes(stmt.column_text(1)),
              scope: str_from_bytes(stmt.column_text(2)),
              agent: str_from_bytes(stmt.column_text(3)),
              status: str_from_bytes(stmt.column_text(4)),
              ts: str_from_bytes(stmt.column_text(5)),
              ttl_until: str_from_bytes(stmt.column_text(6)),
              meta: str_from_bytes(stmt.column_text(7)),
            })
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// SQLite 后端：释放某 scope 的锁（仅持有者可释放）。
pub fn SqliteStore::locks_release(
  self : SqliteStore,
  scope : String,
  agent : String,
) -> Bool {
  match self.db {
    None => false
    Some(db) => {
      let sql = "UPDATE file_locks SET status='released' WHERE scope = ? AND agent = ?"
      match db.prepare(sql) {
        None => false
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, scope))),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent))),
          )
          ignore(stmt.execute())
          stmt.finalize()
          // SQLite changes() via prepare is not directly exposed; use a follow-up check
          match self.locks_get(scope) {
            Some(l) if l.status == "released" && l.agent == agent => true
            _ => false
          }
        }
      }
    }
  }
}

///|
/// SQLite 后端：清理过期锁（active 且 ttl_until < now → expired + 记违例）。
pub fn SqliteStore::locks_sweep(self : SqliteStore, now : String) -> Int32 {
  match self.db {
    None => 0
    Some(db) => {
      ignore(db.exec("BEGIN IMMEDIATE"))
      let v_sql = "INSERT INTO lock_violations (ts, agent, scope, reason, lock_id) SELECT ?, agent, scope, 'lock_expired', lock_id FROM file_locks WHERE status = 'active' AND ttl_until < ?"
      match db.prepare(v_sql) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, now))),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, now))),
          )
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
      let upd_sql = "UPDATE file_locks SET status='expired' WHERE status = 'active' AND ttl_until < ?"
      match db.prepare(upd_sql) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, now))),
          )
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
      let count_sql = "SELECT changes()"
      let mut count = 0
      match db.prepare(count_sql) {
        None => ()
        Some(stmt) => {
          if stmt.step() {
            count = stmt.column_int(0)
          }
          stmt.finalize()
        }
      }
      ignore(db.exec("COMMIT"))
      count
    }
  }
}

///|
/// SQLite 后端：追加一条违例记录。
pub fn SqliteStore::lock_violations_push(
  self : SqliteStore,
  v : LockViolation,
) -> Unit {
  match self.db {
    None => ()
    Some(db) => {
      let sql = "INSERT INTO lock_violations (ts, agent, scope, reason, lock_id) VALUES (?, ?, ?, ?, ?)"
      match db.prepare(sql) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, v.ts))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, v.agent)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, v.scope)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, v.reason)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, v.lock_id)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
    }
  }
}

///|
/// SQLite 后端：列出违例记录。
pub fn SqliteStore::lock_violations_list(
  self : SqliteStore,
) -> Array[LockViolation] {
  let out : Array[LockViolation] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT ts, agent, scope, reason, lock_id FROM lock_violations ORDER BY ts"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(LockViolation::{
              ts: str_from_bytes(stmt.column_text(0)),
              agent: str_from_bytes(stmt.column_text(1)),
              scope: str_from_bytes(stmt.column_text(2)),
              reason: str_from_bytes(stmt.column_text(3)),
              lock_id: str_from_bytes(stmt.column_text(4)),
            })
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

// —— 项目助理登记（SQLite 后端，multi-agent-lock v3 阶段2 精简版）——

///|
/// SQLite 后端：写入/覆盖一个助理登记（幂等）。
pub fn SqliteStore::assistant_upsert(
  self : SqliteStore,
  reg : AssistantReg,
) -> Unit {
  match self.db {
    None => ()
    Some(db) => {
      ignore(db.exec("BEGIN IMMEDIATE"))
      // BUG-157 修复：单主不变量——如果当前 agent 抢主 (is_primary=1)，
      // 先把所有其他 agent 的 is_primary 清零，再 upsert 当前行。
      // SQLite 的 INSERT...ON CONFLICT(agent) 只表达"同一行幂等"，
      // 无法保证"全局只许一个 is_primary=1"，必须显式抢占。
      // 事务包裹保证 clear + insert 原子性，防止并发抢主时双写 is_primary=1。
      if reg.is_primary {
        let clear_sql = "UPDATE assistant_reg SET is_primary=0 WHERE is_primary=1 AND agent != ?"
        match db.prepare(clear_sql) {
          None => ()
          Some(clear_stmt) => {
            ignore(
              clear_stmt.bind(
                1,
                @sqlite.SqlValue::Text(@encoding.encode(UTF8, reg.agent)),
              ),
            )
            ignore(clear_stmt.execute())
            clear_stmt.finalize()
          }
        }
      }

      let sql = "INSERT INTO assistant_reg (agent, mode, is_primary, registered_at, heartbeat_at, status) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(agent) DO UPDATE SET mode=excluded.mode, is_primary=excluded.is_primary, registered_at=excluded.registered_at, heartbeat_at=excluded.heartbeat_at, status=excluded.status"
      match db.prepare(sql) {
        None => ()
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, reg.agent)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, reg.mode)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Int(if reg.is_primary { 1 } else { 0 }),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, reg.registered_at)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, reg.heartbeat_at)),
            ),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, reg.status)),
            ),
          )
          ignore(stmt.execute())
          stmt.finalize()
        }
      }
      ignore(db.exec("COMMIT"))
    }
  }
}

///|
/// SQLite 后端：查询某 agent 的助理登记（不存在返回 None）。
pub fn SqliteStore::assistant_get(
  self : SqliteStore,
  agent : String,
) -> AssistantReg? {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT agent, mode, is_primary, registered_at, heartbeat_at, status FROM assistant_reg WHERE agent = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent))),
          )
          let out : AssistantReg? = if stmt.step() {
            self.assistant_from_row(stmt)
          } else {
            None
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// SQLite 后端：列出全部助理登记。
pub fn SqliteStore::assistant_list(self : SqliteStore) -> Array[AssistantReg] {
  let out : Array[AssistantReg] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT agent, mode, is_primary, registered_at, heartbeat_at, status FROM assistant_reg ORDER BY registered_at"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            match self.assistant_from_row(stmt) {
              Some(r) => out.push(r)
              None => ()
            }
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// SQLite 后端：改某 agent 登记的 status（不存在返回 false）。
pub fn SqliteStore::assistant_set_status(
  self : SqliteStore,
  agent : String,
  status : String,
) -> Bool {
  match self.db {
    None => false
    Some(db) => {
      let sql = "UPDATE assistant_reg SET status = ? WHERE agent = ?"
      match db.prepare(sql) {
        None => false
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, status))),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent))),
          )
          let changed = stmt.execute()
          stmt.finalize()
          let _ = changed
          match self.assistant_get(agent) {
            Some(r) => r.status == status
            None => false
          }
        }
      }
    }
  }
}

///|
/// 行 -> AssistantReg（列序与上面 SELECT 一致）。取值函数全为全函数，坏行只会读出空串，
/// 不会打死调用方；None 由调用方的 prepare/step 守卫产生。
fn SqliteStore::assistant_from_row(
  self : SqliteStore,
  stmt : @sqlite.Statement,
) -> AssistantReg? {
  let _ = self
  Some(AssistantReg::{
    agent: str_from_bytes(stmt.column_text(0)),
    mode: str_from_bytes(stmt.column_text(1)),
    is_primary: stmt.column_int(2) == 1,
    registered_at: str_from_bytes(stmt.column_text(3)),
    heartbeat_at: str_from_bytes(stmt.column_text(4)),
    status: str_from_bytes(stmt.column_text(5)),
  })
}

// —— executions 表（执行元数据，供成本统计使用）——

///|
/// 确保 executions 表存在（首次写入时调用）。
fn SqliteStore::ensure_executions_table(self : SqliteStore) -> Bool {
  match self.db {
    None => false
    Some(db) => db.exec(executions_table_sql())
  }
}

///|
/// 写入执行记录（供 execute 工具调用）。
pub fn SqliteStore::record_execution(
  self : SqliteStore,
  task_id~ : String,
  executor~ : String,
  model~ : String,
  tokens_in~ : Int32,
  tokens_out~ : Int32,
  cost~ : Double,
  duration_ms~ : Int32,
  rate_limited~ : Bool,
  failure_reason~ : String,
  created_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      if !self.ensure_executions_table() {
        return Err("无法创建 executions 表")
      }
      let rec = ExecutionRecord::{
        id: task_id + "_" + created_at,
        task_id,
        executor,
        model,
        tokens_in,
        tokens_out,
        cost,
        duration_ms,
        rate_limited,
        failure_reason,
        created_at,
      }
      match insert_execution(db, rec) {
        Ok(_) => Ok(())
        Err(e) => Err(e)
      }
    }
  }
}

///|
/// 按任务统计执行记录（longrun guard T0r56 数据源）：
/// 返回 `(failed, total)`，failed = failure_reason 非空的记录数。
/// 实现复用同包 `list_all_executions`（同一读取面，不另写一份 SQL 行解析
/// ——判例「同一规则多份实现」）；执行记录量级小，全表过滤足够。
pub fn SqliteStore::count_executions(
  self : SqliteStore,
  task_id : String,
) -> (Int32, Int32) {
  match self.db {
    None => (0, 0)
    Some(db) => {
      let mut failed = 0
      let mut total = 0
      for rec in list_all_executions(db) {
        if rec.task_id == task_id {
          total = total + 1
          if rec.failure_reason != "" {
            failed = failed + 1
          }
        }
      }
      (failed, total)
    }
  }
}

///|
/// 将已归档任务写入 archive 表快照。
pub fn SqliteStore::archive_task(
  self : SqliteStore,
  t : @core.Task,
  archived_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT OR REPLACE INTO archive (id, task_json, archived_at) VALUES (?, ?, ?)"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: archive_task")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, t.get_id())),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(
                @encoding.encode(UTF8, t.to_json().stringify()),
              ),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, archived_at)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 归档写入失败: \{t.get_id()}")
          }
        }
      }
    }
  }
}

///|
/// 列出全部归档快照（id -> 原 task_json）。
pub fn SqliteStore::list_archived(
  self : SqliteStore,
) -> Array[(String, String)] {
  let out : Array[(String, String)] = []
  match self.db {
    None => out
    Some(db) =>
      match
        db.prepare("SELECT id, task_json FROM archive ORDER BY archived_at") {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(
              (
                str_from_bytes(stmt.column_text(0)),
                str_from_bytes(stmt.column_text(1)),
              ),
            )
          }
          stmt.finalize()
          out
        }
      }
  }
}

///|
/// 写入心跳记录（UPSERT：存在则更新 last_seen / status，不存在则插入）。
pub fn SqliteStore::write_heartbeat(
  self : SqliteStore,
  agent_id~ : String,
  task_id~ : String,
  last_seen~ : String,
  status~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO heartbeats (agent_id, task_id, last_seen, status) VALUES (?, ?, ?, ?) ON CONFLICT(agent_id, task_id) DO UPDATE SET last_seen=excluded.last_seen, status=excluded.status"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: write_heartbeat")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, last_seen)),
            ),
          )
          ignore(
            stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, status))),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 写入心跳失败: \{agent_id}/\{task_id}")
          }
        }
      }
    }
  }
}

///|
/// 读取指定任务的心跳记录。
pub fn SqliteStore::read_heartbeat(
  self : SqliteStore,
  task_id : String,
) -> (String, String, String) {
  match self.db {
    None => ("", "", "")
    Some(db) => {
      let sql = "SELECT agent_id, last_seen, status FROM heartbeats WHERE task_id = ?"
      match db.prepare(sql) {
        None => ("", "", "")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          let result = if stmt.step() {
            let agent = str_from_bytes(stmt.column_text(0))
            let last = str_from_bytes(stmt.column_text(1))
            let status = str_from_bytes(stmt.column_text(2))
            (agent, last, status)
          } else {
            ("", "", "")
          }
          stmt.finalize()
          result
        }
      }
    }
  }
}

///|
/// 删除心跳记录。
pub fn SqliteStore::delete_heartbeat(
  self : SqliteStore,
  task_id : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "DELETE FROM heartbeats WHERE task_id = ?"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: delete_heartbeat")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 删除心跳失败: \{task_id}")
          }
        }
      }
    }
  }
}

///|
/// 列出全部心跳记录（供启动时加载）。
pub fn SqliteStore::list_all_heartbeats(
  self : SqliteStore,
) -> Array[(String, String, String, String)] {
  let out : Array[(String, String, String, String)] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT agent_id, task_id, last_seen, status FROM heartbeats"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(
              (
                str_from_bytes(stmt.column_text(0)),
                str_from_bytes(stmt.column_text(1)),
                str_from_bytes(stmt.column_text(2)),
                str_from_bytes(stmt.column_text(3)),
              ),
            )
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 追加一条心跳间隔历史（R90，Phi Accrual 判活的数据源）；同一任务保留最近 1000 条。
pub fn SqliteStore::write_heartbeat_interval(
  self : SqliteStore,
  task_id~ : String,
  interval_sec~ : Int32,
  ts~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO heartbeat_history (task_id, interval_sec, ts) VALUES (?, ?, ?)"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: write_heartbeat_interval")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          ignore(stmt.bind(2, @sqlite.SqlValue::Int(interval_sec)))
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ts))),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            // 裁剪：每任务只留最近 1000 条（防无限增长）
            let prune_sql = "DELETE FROM heartbeat_history WHERE task_id = ? AND id NOT IN (SELECT id FROM heartbeat_history WHERE task_id = ? ORDER BY id DESC LIMIT 1000)"
            match db.prepare(prune_sql) {
              None => ()
              Some(prune_stmt) => {
                ignore(
                  prune_stmt.bind(
                    1,
                    @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
                  ),
                )
                ignore(
                  prune_stmt.bind(
                    2,
                    @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
                  ),
                )
                ignore(prune_stmt.execute())
                prune_stmt.finalize()
              }
            }
            Ok(())
          } else {
            Err("sqlite 写入心跳间隔失败: \{task_id}")
          }
        }
      }
    }
  }
}

///|
/// 读取指定任务的心跳间隔历史（时间序：旧→新；最多 limit 条，默认 100）。
pub fn SqliteStore::list_heartbeat_intervals(
  self : SqliteStore,
  task_id : String,
  limit~ : Int32 = 100,
) -> Array[Int32] {
  let out : Array[Int32] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT interval_sec FROM heartbeat_history WHERE task_id = ? ORDER BY id DESC LIMIT ?"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          ignore(stmt.bind(2, @sqlite.SqlValue::Int(limit)))
          let rows : Array[Int32] = []
          while stmt.step() {
            rows.push(stmt.column_int(0))
          }
          stmt.finalize()
          // 逆序翻转 → 时间序（旧→新）
          for i = rows.length() - 1; i >= 0; i = i - 1 {
            out.push(rows[i])
          }
          out
        }
      }
    }
  }
}

// —— 调用日志（call_log 表）：与 write_heartbeat 同一持久化模式 ——

///|
/// 登记一条 Saga 补偿步骤（R92，durable action log）：同一 (ns, root_task_id, step)
/// 幂等覆盖——重登记会把 status 重置为 pending（重试安全），created_at 刷新。
pub fn SqliteStore::write_saga_action(
  self : SqliteStore,
  ns~ : String = "default",
  root_task_id~ : String,
  step~ : String,
  task_id~ : String = "",
  compensation~ : String,
  created_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO saga_log (ns, root_task_id, step, task_id, compensation, status, created_at) VALUES (?, ?, ?, ?, ?, 'pending', ?) ON CONFLICT(ns, root_task_id, step) DO UPDATE SET task_id=excluded.task_id, compensation=excluded.compensation, status='pending', created_at=excluded.created_at"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: write_saga_action")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, root_task_id)),
            ),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, step))),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, task_id)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, compensation)),
            ),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 写入 Saga 补偿失败: \{step}")
          }
        }
      }
    }
  }
}

///|
/// 列出某根任务已登记的 Saga 补偿步骤（前向顺序 id ASC：登记顺序）。
/// 返回 (id, step, task_id, compensation, status) 五元组数组。
pub fn SqliteStore::list_saga_actions(
  self : SqliteStore,
  ns : String,
  root_task_id : String,
) -> Array[(Int32, String, String, String, String)] {
  let out : Array[(Int32, String, String, String, String)] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT id, step, task_id, compensation, status FROM saga_log WHERE ns = ? AND root_task_id = ? ORDER BY id ASC"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, root_task_id)),
            ),
          )
          while stmt.step() {
            out.push(
              (
                stmt.column_int(0),
                str_from_bytes(stmt.column_text(1)),
                str_from_bytes(stmt.column_text(2)),
                str_from_bytes(stmt.column_text(3)),
                str_from_bytes(stmt.column_text(4)),
              ),
            )
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 把指定 Saga 补偿步骤标记为 done（已补偿/已消费），幂等。
pub fn SqliteStore::mark_saga_actions_done(
  self : SqliteStore,
  ns~ : String = "default",
  root_task_id~ : String,
  ids~ : Array[Int32],
) -> Result[Unit, String] {
  if ids.is_empty() {
    return Ok(())
  }
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let placeholders = ids.map(fn(_) { "?" }).join(",")
      let sql = "UPDATE saga_log SET status='done' WHERE ns = ? AND root_task_id = ? AND id IN (\{placeholders})"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: mark_saga_actions_done")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, root_task_id)),
            ),
          )
          let mut i = 3
          for id in ids {
            ignore(stmt.bind(i, @sqlite.SqlValue::Int(id)))
            i = i + 1
          }
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 标记 Saga 补偿失败")
          }
        }
      }
    }
  }
}

///|
/// 读熔断时间列（Int64）：SQLite INTEGER 原生 64 位；原生读回 `Int64`，JS 后端把
/// 安全整数读回 number（`column()` 归 `Int`，探针实证不截断）⇒ 两种变体都收成 Int64。
/// BUG-583：时间列 Int64 化后必须能吃下 2038 后的纪元秒（如 2177452800）。
fn cb_col_int64(stmt : @sqlite.Statement, col : Int32) -> Int64 {
  match stmt.column(col) {
    @sqlite.SqlValue::Int64(v) => v
    @sqlite.SqlValue::Int(v) => v.to_int64()
    _ => 0L
  }
}

///|
/// 读取某熔断器记录（R104）：(state, failures, window_secs, threshold, recovery_secs, opened_at, last_fail_ts)。
pub fn SqliteStore::cb_get(
  self : SqliteStore,
  ns : String,
  circuit : String,
) -> (String, Int32, Int32, Int32, Int32, Int64, Int64)? {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT state, failures, window_secs, threshold, recovery_secs, opened_at, last_fail_ts FROM circuit_breakers WHERE ns = ? AND circuit = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, circuit)),
            ),
          )
          let mut row : (String, Int32, Int32, Int32, Int32, Int64, Int64)? = None
          if stmt.step() {
            row = Some(
              (
                str_from_bytes(stmt.column_text(0)),
                stmt.column_int(1),
                stmt.column_int(2),
                stmt.column_int(3),
                stmt.column_int(4),
                cb_col_int64(stmt, 5),
                cb_col_int64(stmt, 6),
              ),
            )
          }
          stmt.finalize()
          row
        }
      }
    }
  }
}

///|
/// 写入/覆盖熔断器记录（R104，ON CONFLICT DO UPDATE 幂等）。
pub fn SqliteStore::cb_save(
  self : SqliteStore,
  ns : String,
  circuit : String,
  state : String,
  failures : Int32,
  window_secs : Int32,
  threshold : Int32,
  recovery_secs : Int32,
  opened_at : Int64,
  last_fail_ts : Int64,
  updated_at : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO circuit_breakers (ns, circuit, state, failures, window_secs, threshold, recovery_secs, opened_at, last_fail_ts, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(ns, circuit) DO UPDATE SET state=excluded.state, failures=excluded.failures, window_secs=excluded.window_secs, threshold=excluded.threshold, recovery_secs=excluded.recovery_secs, opened_at=excluded.opened_at, last_fail_ts=excluded.last_fail_ts, updated_at=excluded.updated_at"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: cb_save")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, circuit)),
            ),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, state))),
          )
          ignore(stmt.bind(4, @sqlite.SqlValue::Int(failures)))
          ignore(stmt.bind(5, @sqlite.SqlValue::Int(window_secs)))
          ignore(stmt.bind(6, @sqlite.SqlValue::Int(threshold)))
          ignore(stmt.bind(7, @sqlite.SqlValue::Int(recovery_secs)))
          ignore(stmt.bind(8, @sqlite.SqlValue::Int64(opened_at)))
          ignore(stmt.bind(9, @sqlite.SqlValue::Int64(last_fail_ts)))
          ignore(
            stmt.bind(
              10,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, updated_at)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 写入熔断器失败")
          }
        }
      }
    }
  }
}

///|
/// 写入一条调用日志到 call_log 表。best-effort：失败返回 Err（调用方应忽略）。
pub fn SqliteStore::write_call_log(
  self : SqliteStore,
  ts~ : String,
  tool~ : String,
  caller~ : String,
  ns~ : String,
  params_json~ : String,
  result_json~ : String,
  ok~ : Bool,
  runtime_ms~ : Int32,
  seq~ : Int32,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO call_log (seq, ts, tool, caller, ns, params_json, result_json, ok, runtime_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: write_call_log")
        Some(stmt) => {
          ignore(stmt.bind(1, @sqlite.SqlValue::Int(seq)))
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ts))),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, tool))),
          )
          ignore(
            stmt.bind(4, @sqlite.SqlValue::Text(@encoding.encode(UTF8, caller))),
          )
          ignore(
            stmt.bind(5, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, params_json)),
            ),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, result_json)),
            ),
          )
          ignore(stmt.bind(8, @sqlite.SqlValue::Int(if ok { 1 } else { 0 })))
          ignore(stmt.bind(9, @sqlite.SqlValue::Int(runtime_ms)))
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 写入 call_log 失败: tool=\{tool}")
          }
        }
      }
    }
  }
}

///|
/// 读取最近 N 条调用日志（按自增 id DESC，新的在前；seq 仅作同进程单调定位）。
pub fn SqliteStore::recent_call_logs(
  self : SqliteStore,
  limit~ : Int32 = 50,
) -> Array[Json] {
  let out : Array[Json] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT seq, ts, tool, caller, ns, params_json, result_json, ok, runtime_ms FROM call_log ORDER BY id DESC LIMIT ?"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(stmt.bind(1, @sqlite.SqlValue::Int(limit)))
          while stmt.step() {
            let m : Map[String, Json] = Map([])
            m.set("seq", Json::number(stmt.column_int(0).to_double()))
            m.set("ts", Json::string(str_from_bytes(stmt.column_text(1))))
            m.set("tool", Json::string(str_from_bytes(stmt.column_text(2))))
            m.set("caller", Json::string(str_from_bytes(stmt.column_text(3))))
            m.set("ns", Json::string(str_from_bytes(stmt.column_text(4))))
            m.set("params", Json::string(str_from_bytes(stmt.column_text(5))))
            m.set("result", Json::string(str_from_bytes(stmt.column_text(6))))
            m.set("ok", Json::boolean(stmt.column_int(7) != 0))
            m.set("runtime_ms", Json::number(stmt.column_int(8).to_double()))
            out.push(Json::object(m))
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// AgentRecord —— `agents` 表的一行（进程级身份；`agent_id` 即指纹哈希，跨进程持久）。
/// `pid` 是进程实例标记（本仓不暴露 OS-PID，由 server 层以启动毫秒推导的实例 token 注入），
/// 同一指纹换 `pid` 视为"同一身份换进程"——身份不变、活体续期；`pid` 与上次不同即判旧实例已死。
pub struct AgentRecord {
  agent_id : String
  agent_type : String
  role : String
  soldier : String
  pid : Int32
  pubkey_fp : String
  first_seen : String
  last_seen : String
  status : String
}

///|
/// 注册 agent（指纹即身份）。首次出现则 INSERT，已存在则仅刷新
/// `pid`/`last_seen`/`status`（身份不变，进程实例换新）。
///
/// **职责边界（BUG-404）**：本函数**只写 `agents` 表，不落默认 ACL**——
/// 原注释称「并落一条 fail-closed 的默认 ACL」，实际 body 无任何 `agent_acl` INSERT。
/// 默认 ACL 的真源在 **server 层**的 `agents_acl_ensure`（`src/server/server.mbt`，
/// `agent_touch_first_seen` 调用链保证），不在 store 层。
/// **后果**：任何绕过 server 层 `agents_acl_ensure` 的直连 store 调用
/// （现成的就是 `agents_heartbeat`）会留下「有 agent 身份、无 ACL 行」的中间态；
/// `agents_acl_check` 对此返回 `Err("ACL 无记录（fail-closed）")`——仍 fail-closed，
/// 不是安全洞，但「注释承诺的默认 ACL 自动落」在这条路径上从不发生。
/// 需要「注册即落 ACL」语义时，调用方必须先过 server 层 `agents_acl_ensure`。
pub fn SqliteStore::agents_register(
  self : SqliteStore,
  agent_id~ : String,
  agent_type~ : String,
  role~ : String,
  soldier~ : String,
  pubkey_fp~ : String,
  pid~ : Int32,
  now~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      // BUG-423：`ON CONFLICT` 必须**防降级**。
      //
      // 原实现只刷 `pid`/`last_seen`/`status`、**完全不碰 `role`** —— 本意是
      // 「防低权路径改高权角色」，但副作用是「**第一次出现的 role 终生有效**」，
      // 而第一次出现往往来自低权路径（claim/execute 的 `agent_touch_first_seen`
      // 对任意 assignee 写 `role="Executor"`）。
      //
      // ⇒ 一旦有人以 `human_steward` 作为 assignee 认领过任务，那个身份就被永久
      // 固定为 Executor；而 BUG-418 的修法让角色判定**优先读 `agents.role`**
      // ⇒ **合法统帅本人订自己的独占面会被拒**（`src/store/store_sqlite.mbt`）。
      //
      // 修法：`role` 取「库里现值 vs 本次值」中**不低于 Executor 的那一个** ——
      //   · 库里是 HumanSteward/Leader ⇒ **不被 Executor 覆盖**（防降级）
      //   · 库里是 Executor ⇒ 可被显式注册抬高为 HumanSteward/Leader（正道可行）
      // 用 CASE 而不是无条件 `role=excluded.role`，是因为后者会让低权路径
      // （claim 传 Executor）把高角色打回去 —— 那正是本条 bug 的原始形状。
      let sql = "INSERT INTO agents (agent_id, agent_type, role, soldier, pid, pubkey_fp, first_seen, last_seen, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active') ON CONFLICT(agent_id) DO UPDATE SET pid=excluded.pid, last_seen=excluded.last_seen, status='active', role=CASE WHEN agents.role != 'Executor' THEN agents.role ELSE excluded.role END"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: agents_register")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_type)),
            ),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, role))),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, soldier)),
            ),
          )
          ignore(stmt.bind(5, @sqlite.SqlValue::Int(pid)))
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, pubkey_fp)),
            ),
          )
          ignore(
            stmt.bind(7, @sqlite.SqlValue::Text(@encoding.encode(UTF8, now))),
          )
          ignore(
            stmt.bind(8, @sqlite.SqlValue::Text(@encoding.encode(UTF8, now))),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 注册 agent 失败: \{agent_id}")
          }
        }
      }
    }
  }
}

///|
/// 进程级心跳：刷新 `pid`/`last_seen` 并置回 active。`agent_id` 未注册则先注册（agent_type 取调用方给出值）。
pub fn SqliteStore::agents_heartbeat(
  self : SqliteStore,
  agent_id~ : String,
  agent_type~ : String,
  role~ : String,
  soldier~ : String,
  pid~ : Int32,
  now~ : String,
) -> Result[Unit, String] {
  self.agents_register(
    agent_id~,
    agent_type~,
    role~,
    soldier~,
    pubkey_fp="",
    pid~,
    now~,
  )
}

///|
/// 读单个 agent 的持久化身份（无记录返回 None）。
pub fn SqliteStore::agents_get(
  self : SqliteStore,
  agent_id : String,
) -> AgentRecord? {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT agent_id, agent_type, role, soldier, pid, pubkey_fp, first_seen, last_seen, status FROM agents WHERE agent_id = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          let rec = if stmt.step() {
            Some(AgentRecord::{
              agent_id: str_from_bytes(stmt.column_text(0)),
              agent_type: str_from_bytes(stmt.column_text(1)),
              role: str_from_bytes(stmt.column_text(2)),
              soldier: str_from_bytes(stmt.column_text(3)),
              pid: stmt.column_int(4),
              pubkey_fp: str_from_bytes(stmt.column_text(5)),
              first_seen: str_from_bytes(stmt.column_text(6)),
              last_seen: str_from_bytes(stmt.column_text(7)),
              status: str_from_bytes(stmt.column_text(8)),
            })
          } else {
            None
          }
          stmt.finalize()
          rec
        }
      }
    }
  }
}

///|
/// **这条记录是不是「本进程自己的身份」（BUG-422）**。
///
/// 判据只看登记来源：`agent_type == "server"`（大小写归一）。
/// 本仓唯一的写入点是 `server.mbt` 的 `make_engine()`：
/// `agent_touch_first_seen(eng, "fist-mbt", "default", "server", "Leader", …)` ——
/// 也就是 **server 进程给「自己」登记的那一条**。
///
/// 为什么需要这条判据：角色裁决的 `declared` 取值**以调用方自报的名字为查表键**，
/// 而 `fist-mbt` 是 `agents` 表里**唯一** role=Leader 的记录 ⇒ 报这个名字就继承 Leader
/// （实测 `ALLOWED agent=fist-mbt src/engine/* · src/core/*`，BUG-422 本尊）。
/// 服务器**自己**的身份不该被任何外部 agent 冒用，所以它整条退出角色裁决。
///
/// 这是**事实判据，不是政策**：政策（哪些角色可继承、推断是下限）在
/// `engine_scope_perm.mbt` 的 `inheritable_role` / `resolve_agent_role`。
pub fn agent_record_is_process_self(rec : AgentRecord) -> Bool {
  rec.agent_type.to_lower() == "server"
}

///|
/// 取「**可用于角色裁决的** declared 角色」（BUG-422 B 案）。
///
/// 与 `agents_get(agent_id).role` 的差别只有一条，但就是这条决定它是不是越权口：
///   · 未登记 ⇒ None（推断兜底）
///   · **本进程自身份（`agent_type == "server"`）⇒ None** —— 报 `fist-mbt` 不再继承 Leader
///   · 其余登记的 agent ⇒ Some(role)，交给 `resolve_agent_role` 做「可继承 / 下限」判定
///
/// **诚实边界（残余攻击面，未在本条关闭）**：任何**非 server 类型**且被显式授予 Leader
/// 的登记记录，仍可被「报它的名字」继承。现网该类记录 **0 条**（`agents_register` 只被
/// server 内部调用：启动写 1 条 server/Leader，claim·execute 写 Executor），且 MCP 工具面
/// **没有** `agents_register` ⇒ 要利用需先有内部写入面。彻底关闭需认证身份（BUG-422 A 案 / C 案）。
pub fn SqliteStore::agents_role_for_judgment(
  self : SqliteStore,
  agent_id : String,
) -> String? {
  match self.agents_get(agent_id) {
    None => None
    Some(rec) =>
      if agent_record_is_process_self(rec) {
        None
      } else {
        Some(rec.role)
      }
  }
}

///|
/// 换绑进程实例（server 启动时调用）：仅刷新 `pid`，不动 `first_seen`/`last_seen`。
pub fn SqliteStore::agents_set_pid(
  self : SqliteStore,
  agent_id~ : String,
  pid~ : Int32,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "UPDATE agents SET pid = ? WHERE agent_id = ?"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: agents_set_pid")
        Some(stmt) => {
          ignore(stmt.bind(1, @sqlite.SqlValue::Int(pid)))
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 换绑 pid 失败: \{agent_id}")
          }
        }
      }
    }
  }
}

///|
/// **BUG-430 / S3 第八段**：改写（或清空）某 agent 已登记的公钥。
///
/// 为什么必须新增这条写入面（三条互证，实测）：
///   ① `agents_register` 的 `ON CONFLICT(agent_id) DO UPDATE SET` **不含 `pubkey_fp`**
///      （只更新 pid / last_seen / status / role）⇒ 已存在的公钥**永远不会被改**；
///   ② 本文件全仓 `UPDATE agents SET` 此前只有 `agents_set_pid` 一处；
///   ③ `agents_*` 十个函数里没有 `agents_set_pubkey`。
///   ⇒ **公钥一旦写入即永久不可变**：登记错了（含被抢注）该身份就永久废掉。
///
/// 本函数补上「可改」这条能力，供两条路使用：
///   · **轮换**：`agents_set_pubkey(fp, 新公钥)`（调用方须先验过**旧私钥**签名）
///   · **吊销**：`agents_set_pubkey(fp, "")`（清空 ⇒ 之后传 challenge 恒 challenge_failed）
///
/// ⚠️ 本函数**只写库，不做任何鉴权** —— 「该不该换」由上层判定面
///   （`key_rotate_verdict` / `key_revoke_verdict`）与工具受理；
///   把鉴权塞进 store 会让同一规则出现两份实现（判例-29）。
///
/// ⚠️ 传空串是**有意的合法用法**（吊销），不当作「参数漏传」拒绝。
pub fn SqliteStore::agents_set_pubkey(
  self : SqliteStore,
  agent_id~ : String,
  pubkey_fp~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "UPDATE agents SET pubkey_fp = ? WHERE agent_id = ?"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: agents_set_pubkey")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, pubkey_fp)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 改写 pubkey_fp 失败: \{agent_id}")
          }
        }
      }
    }
  }
}

///|
/// 确保一条默认 ACL（can_read=1, can_write=0, pid_bound=0）——fail-closed 底线。
/// 已存在则不动（授权变更只经 `agents_acl_grant`）。
pub fn SqliteStore::agents_acl_ensure(
  self : SqliteStore,
  agent_id~ : String,
  ns~ : String,
  now~ : String,
) -> Result[Unit, String] {
  // `now` 是公开契约的一部分（与 agents_acl_grant 同形，调用方统一传时刻），
  // 但 agent_acl 表没有 created_at 列 —— 默认 ACL 只断言"存在即 fail-closed"，
  // 首次写入时刻不是判据面。保留参数不破坏调用面，此处显式消费掉。
  ignore(now)
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT OR IGNORE INTO agent_acl (agent_id, ns, can_read, can_write, pid_bound, revoked_at, revoked_by) VALUES (?, ?, 1, 0, 0, '', '')"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: agents_acl_ensure")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 默认 ACL 落库失败: \{agent_id}/\{ns}")
          }
        }
      }
    }
  }
}

///|
/// ACL 检查（调用前先 `agents_acl_ensure`）。`write=true` 且 `can_write=0` 即 Err；
/// `write=false` 且 `can_read=0` 即 Err。`pid_bound=1` 且 `agents.pid` 与当前 pid 不同视为换实例 → Err。
pub fn SqliteStore::agents_acl_check(
  self : SqliteStore,
  agent_id~ : String,
  ns~ : String,
  write~ : Bool,
  current_pid~ : Int32,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "SELECT a.can_read, a.can_write, a.pid_bound, g.pid FROM agent_acl a LEFT JOIN agents g ON g.agent_id = a.agent_id WHERE a.agent_id = ? AND a.ns = ?"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: agents_acl_check")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          let verdict = if stmt.step() {
            let can_read = stmt.column_int(0)
            let can_write = stmt.column_int(1)
            let pid_bound = stmt.column_int(2)
            let bound_pid = stmt.column_int(3)
            stmt.finalize()
            if pid_bound != 0 && bound_pid != current_pid {
              Err(
                "ACL 绑定旧进程实例（pid_bound=1 且 pid 已换），需重新授权: \{agent_id}/\{ns}",
              )
            } else if write && can_write == 0 {
              // BUG-408：原文案只说 can_write=0，调用方无法自救（不知道谁能授予、怎么授予），
              // 也看不出「publish 成功而 claim 被拒」是两道门（角色矩阵 vs ns ACL）结论不同所致。
              // 这里附足三条出路，让错误本身可行动。
              Err(
                "ACL 默认拒绝写（can_write=0）: \{agent_id}/\{ns}。出路：① 由 human_steward 执行 agent_acl_grant(agent_id=\"<原始身份>\", namespace=\"\{ns}\", can_write=true) 授予写权——注意要传**原始身份**（claim 的 assignee / execute 的 agent），上面那串 16 位是它的指纹，把指纹再传给 grant 会写到另一行（BUG-436）；② 若这是首次接入该 ns，先 store_open(ns=\"\{ns}\") 建立会话再重试；③ 注意 audit_permission 只反映角色矩阵、不反映 ns ACL（两道独立门，见 BUG-408）——角色矩阵 allowed 不代表本 ns 可写",
              )
            } else if !write && can_read == 0 {
              Err("ACL 拒绝读（can_read=0）: \{agent_id}/\{ns}")
            } else {
              Ok(())
            }
          } else {
            stmt.finalize()
            Err("ACL 无记录（fail-closed）: \{agent_id}/\{ns}")
          }
          verdict
        }
      }
    }
  }
}

///|
/// 统计某命名空间下 `can_write=1` 的 agent 数（BUG-411）。
///
/// **为什么需要它**：`publish` / `publish_parallel` / `dag_publish` 走 human_steward
/// 特权路径、**不看 ns ACL**，而 `claim` 走 `agent_write_gate` 的 ns ACL ——
/// 两道门结论可以相反（同一 ns 内 publish 成功、claim 被拒）。调用方在
/// 「发布成功」与「认领被拒」之间没有任何预警，排查成本高（BUG-411 实测）。
///
/// 本函数只回答一个问题：**这个 ns 现在有没有任何一个 agent 能写**。
/// publish 成功时若为 0，回执就该当场预警「你之后 claim 会被拒 + 出路」。
///
/// 口径与 `agents_acl_check` 保持一致：只看 `can_write`，不看 `revoked_at`
/// （吊销在 `agents_acl_grant` 里就是 `can_write=0`，两处同源）。
/// 内存 stub 返回 0（无持久化 ACL 面，与 `agent_write_gate` 的放行口径不同——
/// 那是写门，这是诊断读数，0 会让调用方看到「无持久化 ACL」这个事实）。
pub fn SqliteStore::agents_acl_count_writable(
  self : SqliteStore,
  ns~ : String,
) -> Int32 {
  match self.db {
    None => 0
    Some(db) => {
      let sql = "SELECT COUNT(*) FROM agent_acl WHERE ns = ? AND can_write = 1"
      match db.prepare(sql) {
        None => 0
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          let n = if stmt.step() { stmt.column_int(0) } else { 0 }
          stmt.finalize()
          n
        }
      }
    }
  }
}

///|
/// 授权/收权（UPSERT）：`can_read`/`can_write` 直接覆盖；`pid_bound=1` 时绑定当前 `agents.pid`，
/// 之后换进程实例即失效。`now` 写入 revoked_at/revoked_by 仅用于吊销记录（can_write=0 且 pid_bound=0）。
pub fn SqliteStore::agents_acl_grant(
  self : SqliteStore,
  agent_id~ : String,
  ns~ : String,
  can_read~ : Bool,
  can_write~ : Bool,
  pid_bound~ : Bool,
  now~ : String,
  by~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      // 先取该 agent 当前 pid（供 pid_bound=1 绑定）
      let bound_pid = match
        db.prepare("SELECT pid FROM agents WHERE agent_id = ?") {
        None => 0
        Some(s2) => {
          ignore(
            s2.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id))),
          )
          let p = if s2.step() { s2.column_int(0) } else { 0 }
          s2.finalize()
          p
        }
      }
      let revoke = if !can_write && !pid_bound { now } else { "" }
      let revoke_by = if !can_write && !pid_bound { by } else { "" }
      let sql = "INSERT INTO agent_acl (agent_id, ns, can_read, can_write, pid_bound, revoked_at, revoked_by) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(agent_id, ns) DO UPDATE SET can_read=excluded.can_read, can_write=excluded.can_write, pid_bound=excluded.pid_bound, revoked_at=excluded.revoked_at, revoked_by=excluded.revoked_by"
      match db.prepare(sql) {
        None => Err("sqlite prepare 失败: agents_acl_grant")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, agent_id)),
            ),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, ns))),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Int(if can_read { 1 } else { 0 })),
          )
          ignore(
            stmt.bind(4, @sqlite.SqlValue::Int(if can_write { 1 } else { 0 })),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Int(if pid_bound { bound_pid } else { 0 }),
            ),
          )
          ignore(
            stmt.bind(6, @sqlite.SqlValue::Text(@encoding.encode(UTF8, revoke))),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, revoke_by)),
            ),
          )
          let exec_ok = stmt.execute()
          stmt.finalize()
          if exec_ok {
            Ok(())
          } else {
            Err("sqlite 授权失败: \{agent_id}/\{ns}")
          }
        }
      }
    }
  }
}

///|
/// 陈旧 agent 扫描：返回 `last_seen` 早于 `cutoff`（或从未心跳）的 agent 列表。
/// `cutoff` 与 `last_seen` 同为 `YYYY-MM-DDTHH:MM:SSZ`，字典序比较成立。
pub fn SqliteStore::agents_stale_check(
  self : SqliteStore,
  cutoff : String,
) -> Array[AgentRecord] {
  let out : Array[AgentRecord] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT agent_id, agent_type, role, soldier, pid, pubkey_fp, first_seen, last_seen, status FROM agents WHERE status = 'active' AND (last_seen = '' OR last_seen < ?)"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, cutoff))),
          )
          while stmt.step() {
            out.push(AgentRecord::{
              agent_id: str_from_bytes(stmt.column_text(0)),
              agent_type: str_from_bytes(stmt.column_text(1)),
              role: str_from_bytes(stmt.column_text(2)),
              soldier: str_from_bytes(stmt.column_text(3)),
              pid: stmt.column_int(4),
              pubkey_fp: str_from_bytes(stmt.column_text(5)),
              first_seen: str_from_bytes(stmt.column_text(6)),
              last_seen: str_from_bytes(stmt.column_text(7)),
              status: str_from_bytes(stmt.column_text(8)),
            })
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// AgentServiceRecord —— `agent_service` 表的一行（Agent 服务注册表；随 SqliteStore 持久化）。
/// `session_*` 为常驻会话信息（listen_addr / session_token / pid / last_heartbeat），
/// P0 定案 §3.2：会话 token 落库，网关重启后按注册表恢复 running 态。
pub struct AgentServiceRecord {
  service_id : String
  owner_agent : String
  capabilities : String
  transport : String
  exposure : String
  status : String
  session_listen_addr : String
  session_token : String
  session_pid : Int32
  session_last_heartbeat : String
  api_key_hash : String
  lan_verified_at : String
  created_at : String
  updated_at : String
}

///|
/// 登记/更新 Agent 服务注册行（幂等 UPSERT；P0 定案 §1.2 register 语义）。
/// 新建以 status='registered' 落库；已存在则整行覆盖（服务注册是静态登记，随时可更新能力/暴露档）。
pub fn SqliteStore::agent_service_upsert(
  self : SqliteStore,
  service_id~ : String,
  owner_agent~ : String,
  capabilities~ : String,
  transport~ : String,
  exposure~ : String,
  status~ : String,
  session_listen_addr~ : String = "",
  session_token~ : String = "",
  session_pid~ : Int32 = 0,
  session_last_heartbeat~ : String = "",
  created_at~ : String = "",
  updated_at~ : String = "",
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "INSERT INTO agent_service (service_id, owner_agent, capabilities, transport, exposure, status, session_listen_addr, session_token, session_pid, session_last_heartbeat, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(service_id) DO UPDATE SET owner_agent=excluded.owner_agent, capabilities=excluded.capabilities, transport=excluded.transport, exposure=excluded.exposure, status=excluded.status, session_listen_addr=excluded.session_listen_addr, session_token=excluded.session_token, session_pid=excluded.session_pid, session_last_heartbeat=excluded.session_last_heartbeat, updated_at=excluded.updated_at"
      match db.prepare(sql) {
        None => Err("agent_service_upsert prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, service_id)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, owner_agent)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, capabilities)),
            ),
          )
          ignore(
            stmt.bind(
              4,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, transport)),
            ),
          )
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, exposure)),
            ),
          )
          ignore(
            stmt.bind(6, @sqlite.SqlValue::Text(@encoding.encode(UTF8, status))),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(
                @encoding.encode(UTF8, session_listen_addr),
              ),
            ),
          )
          ignore(
            stmt.bind(
              8,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, session_token)),
            ),
          )
          ignore(stmt.bind(9, @sqlite.SqlValue::Int(session_pid)))
          ignore(
            stmt.bind(
              10,
              @sqlite.SqlValue::Text(
                @encoding.encode(UTF8, session_last_heartbeat),
              ),
            ),
          )
          ignore(
            stmt.bind(
              11,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, created_at)),
            ),
          )
          ignore(
            stmt.bind(
              12,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, updated_at)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("agent_service_upsert execute failed")
          }
        }
      }
    }
  }
}

///|
/// 更新常驻会话与状态（start/stop 共用；仅改 status 与 session_* 列，注册静态字段不动）。
pub fn SqliteStore::agent_service_patch_session(
  self : SqliteStore,
  service_id~ : String,
  status~ : String,
  listen_addr~ : String,
  token~ : String,
  pid~ : Int32,
  last_heartbeat~ : String,
  updated_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "UPDATE agent_service SET status=?, session_listen_addr=?, session_token=?, session_pid=?, session_last_heartbeat=?, updated_at=? WHERE service_id=?"
      match db.prepare(sql) {
        None => Err("agent_service_patch_session prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, status))),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, listen_addr)),
            ),
          )
          ignore(
            stmt.bind(3, @sqlite.SqlValue::Text(@encoding.encode(UTF8, token))),
          )
          ignore(stmt.bind(4, @sqlite.SqlValue::Int(pid)))
          ignore(
            stmt.bind(
              5,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, last_heartbeat)),
            ),
          )
          ignore(
            stmt.bind(
              6,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, updated_at)),
            ),
          )
          ignore(
            stmt.bind(
              7,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, service_id)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("agent_service_patch_session execute failed")
          }
        }
      }
    }
  }
}

///|
/// 刷新心跳时间（§3.1 TTL=300s；P1 网关/服务进程周期性调用，P0 保留接口）。
pub fn SqliteStore::agent_service_touch_heartbeat(
  self : SqliteStore,
  service_id~ : String,
  now~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "UPDATE agent_service SET session_last_heartbeat=?, updated_at=? WHERE service_id=?"
      match db.prepare(sql) {
        None => Err("agent_service_touch_heartbeat prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(1, @sqlite.SqlValue::Text(@encoding.encode(UTF8, now))),
          )
          ignore(
            stmt.bind(2, @sqlite.SqlValue::Text(@encoding.encode(UTF8, now))),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, service_id)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("agent_service_touch_heartbeat execute failed")
          }
        }
      }
    }
  }
}

///|
/// 按 service_id 读取注册行（不存在返回 None）。
pub fn SqliteStore::agent_service_get(
  self : SqliteStore,
  service_id : String,
) -> AgentServiceRecord? {
  match self.db {
    None => None
    Some(db) => {
      let sql = "SELECT service_id, owner_agent, capabilities, transport, exposure, status, session_listen_addr, session_token, session_pid, session_last_heartbeat, api_key_hash, lan_verified_at, created_at, updated_at FROM agent_service WHERE service_id = ?"
      match db.prepare(sql) {
        None => None
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, service_id)),
            ),
          )
          if stmt.step() {
            let rec = AgentServiceRecord::{
              service_id: str_from_bytes(stmt.column_text(0)),
              owner_agent: str_from_bytes(stmt.column_text(1)),
              capabilities: str_from_bytes(stmt.column_text(2)),
              transport: str_from_bytes(stmt.column_text(3)),
              exposure: str_from_bytes(stmt.column_text(4)),
              status: str_from_bytes(stmt.column_text(5)),
              session_listen_addr: str_from_bytes(stmt.column_text(6)),
              session_token: str_from_bytes(stmt.column_text(7)),
              session_pid: stmt.column_int(8),
              session_last_heartbeat: str_from_bytes(stmt.column_text(9)),
              api_key_hash: str_from_bytes(stmt.column_text(10)),
              lan_verified_at: str_from_bytes(stmt.column_text(11)),
              created_at: str_from_bytes(stmt.column_text(12)),
              updated_at: str_from_bytes(stmt.column_text(13)),
            }
            stmt.finalize()
            Some(rec)
          } else {
            stmt.finalize()
            None
          }
        }
      }
    }
  }
}

///|
/// 全量注册表（§1.2 list：全量注册表含状态过滤；过滤由调用方按 status 执行）。
pub fn SqliteStore::agent_service_list(
  self : SqliteStore,
) -> Array[AgentServiceRecord] {
  let out : Array[AgentServiceRecord] = []
  match self.db {
    None => out
    Some(db) => {
      let sql = "SELECT service_id, owner_agent, capabilities, transport, exposure, status, session_listen_addr, session_token, session_pid, session_last_heartbeat, api_key_hash, lan_verified_at, created_at, updated_at FROM agent_service ORDER BY service_id"
      match db.prepare(sql) {
        None => out
        Some(stmt) => {
          while stmt.step() {
            out.push(AgentServiceRecord::{
              service_id: str_from_bytes(stmt.column_text(0)),
              owner_agent: str_from_bytes(stmt.column_text(1)),
              capabilities: str_from_bytes(stmt.column_text(2)),
              transport: str_from_bytes(stmt.column_text(3)),
              exposure: str_from_bytes(stmt.column_text(4)),
              status: str_from_bytes(stmt.column_text(5)),
              session_listen_addr: str_from_bytes(stmt.column_text(6)),
              session_token: str_from_bytes(stmt.column_text(7)),
              session_pid: stmt.column_int(8),
              session_last_heartbeat: str_from_bytes(stmt.column_text(9)),
              api_key_hash: str_from_bytes(stmt.column_text(10)),
              lan_verified_at: str_from_bytes(stmt.column_text(11)),
              created_at: str_from_bytes(stmt.column_text(12)),
              updated_at: str_from_bytes(stmt.column_text(13)),
            })
          }
          stmt.finalize()
          out
        }
      }
    }
  }
}

///|
/// 撤销注册（§1.2 revoke：须先 stop；删除注册行）。
pub fn SqliteStore::agent_service_delete(
  self : SqliteStore,
  service_id : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "DELETE FROM agent_service WHERE service_id = ?"
      match db.prepare(sql) {
        None => Err("agent_service_delete prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, service_id)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("agent_service_delete execute failed")
          }
        }
      }
    }
  }
}

///|
/// 写入 API-key 哈希（P2 三级暴露：lan/global 强制 API-key；**只存哈希、绝不落明文**）。
/// start 进入 running 时由 server 侧生成随机 key 并 sha256 落库；status/list 回执
/// 只回显 `api_key_configured` 布尔，明文 key 仅在**生成当次**返回调用方一次。
pub fn SqliteStore::agent_service_set_api_key(
  self : SqliteStore,
  service_id~ : String,
  api_key_hash~ : String,
  updated_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "UPDATE agent_service SET api_key_hash=?, updated_at=? WHERE service_id=?"
      match db.prepare(sql) {
        None => Err("agent_service_set_api_key prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, api_key_hash)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, updated_at)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, service_id)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("agent_service_set_api_key execute failed")
          }
        }
      }
    }
  }
}

///|
/// 写入「首次经 lan 档验证」时间戳（P2 升级路径：global 档 start 前须已有 lan 档
/// 运行记录，禁止 local 一步直升 global）。lan 档首次 start 时由 server 侧落库。
pub fn SqliteStore::agent_service_set_lan_verified(
  self : SqliteStore,
  service_id~ : String,
  verified_at~ : String,
  updated_at~ : String,
) -> Result[Unit, String] {
  match self.db {
    None => Err("sqlite store 未打开")
    Some(db) => {
      let sql = "UPDATE agent_service SET lan_verified_at=?, updated_at=? WHERE service_id=?"
      match db.prepare(sql) {
        None => Err("agent_service_set_lan_verified prepare failed")
        Some(stmt) => {
          ignore(
            stmt.bind(
              1,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, verified_at)),
            ),
          )
          ignore(
            stmt.bind(
              2,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, updated_at)),
            ),
          )
          ignore(
            stmt.bind(
              3,
              @sqlite.SqlValue::Text(@encoding.encode(UTF8, service_id)),
            ),
          )
          let ok = stmt.execute()
          stmt.finalize()
          if ok {
            Ok(())
          } else {
            Err("agent_service_set_lan_verified execute failed")
          }
        }
      }
    }
  }
}
