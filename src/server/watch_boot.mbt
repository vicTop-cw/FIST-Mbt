/// watch_boot.mbt —— serve 启动时的 watcher 索引探测（BACKLOG P2 接线）。
///
/// 口径（owner 指令 2026-11-30）：fist-mbt 项目默认享受 mcp-watcher 文件索引服务，
/// **父文件夹已开索引则子项目直接复用**。启动时从 server cwd 逐级向上探测覆盖索引库
/// （`.mcp-watch-index.db`），结果走 stderr 一行——MCP stdio 铁律：
/// stdout 是 JSON-RPC 通道，任何非 JSON 文本都会让客户端解析失败
/// （BUG-476 同款教训，见 run_server 内 auth_mode 日志注释）。
/// 探测失败/未找到都只降级打一行，零阻断（issue_scan 的 walk 兜底照旧）。

///|
/// abs 绝对路径的祖先序列（含自身、含根）：`/a/b/c` → `["/a/b/c", "/a/b", "/a", "/"]`。
/// 纯字符串处理，空段过滤（前导 `/` split 出的空串剔除）。
fn ancestor_dirs(abs : String) -> Array[String] {
  let segs : Array[String] = []
  for s in abs.split("/") {
    if s.length() > 0 {
      segs.push(s.to_string())
    }
  }
  // Unix 绝对路径的段前需要 "/"；盘符路径（"E:..."）的首段自身已是根前缀
  let is_abs_unix = abs.has_prefix("/")
  let out : Array[String] = []
  let mut i = segs.length()
  while i > 0 {
    let mut p = ""
    for k in 0..<i {
      if k == 0 && !is_abs_unix {
        p = segs[k]
      } else {
        p = p + "/" + segs[k]
      }
    }
    out.push(p)
    i = i - 1
  }
  out.push("/")
  out
}

///|
/// 启动探测：FIST_INDEX_MODE != off 时，返回要打的一行 stderr 日志（覆盖根 or 兜底提示）；
/// `off` 模式返回空串（零噪声，walk 兜底照旧）。由 run_server 启动序列调用。
pub fn index_boot_note() -> String {
  if @ops.index_mode() == "off" {
    return ""
  }
  let cwd = match @env.current_dir() {
    Some(d) => @ops.norm_dir(d)
    None => return ""
  }
  let mut root = ""
  for cand in ancestor_dirs(cwd) {
    let db_path = (if cand.has_suffix("/") { cand } else { cand + "/" }) +
      ".mcp-watch-index.db"
    if !@fs.path_exists(db_path) {
      continue
    }
    // BUG-660 后续（R 探索轮）：walk_state != done 的不完整索引跳过——
    // 它只扫了部分树，报覆盖根会误导（issue_scan 的文件清单不可信）
    match @store.watch_index_db_open(db_path) {
      Some(db) =>
        match @store.watch_index_has_nodes(db) {
          Some(true) => {
            root = cand
            break
          }
          _ => continue
        }
      None => continue
    }
  }
  if root == "" {
    "[fist-index] mode=auto no covering index (walk fallback active)"
  } else {
    "[fist-index] mode=auto covering_root=\{root}"
  }
}
