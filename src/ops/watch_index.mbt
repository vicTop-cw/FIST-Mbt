/// watch_index.mbt —— BACKLOG P2「默认 mcp-watcher 索引服务（父子复用）」的判定面。
///
/// 边界（R1-R2 勘察口径）：
///   · mcp-watcher 的 `index` 包是 `supported_targets = "native"`，JS 权威轨不能库内 import
///     ⇒ 本文件只做**判定与编排纯逻辑**（父索引复用决策、模式开关），
///       实际索引由 watcher 守护进程（外部）承担，fist-mbt 侧只做探测与复用。
///   · 判例-29：机制格必须能被白盒直接断言——`reuse_or_create` 是纯函数。
///   · 环境变量只在本包 `index_mode()` 一处读取（同 `auth_mode` 单点口径）。

///|
/// 索引目录归一：反斜杠 → 正斜杠、去尾斜杠。
/// 与 mcp-watcher `index/model.mbt:49` 的 `pub fn normalize_slash` 同口径——
/// 该函数**已是 pub 包级导出**（2026-12-23 D2-3 评估修正：旧注释「内部未导出」过时）；
/// 但 `index` 包是 `supported_targets = "native"`，JS 权威轨**不能库内 import**
/// （即使 pub 也 import 不进），故此处自写对齐语义是 native-only 约束下的正确绕过姿势
/// （非误判，非重造——只读消费索引库产物，绕过 import 限制直写等价逻辑）。
pub fn norm_dir(path : String) -> String {
  let s = path.replace_all(old="\\", new="/")
  if s.length() > 1 && s.has_suffix("/") {
    s.substring(start=0, end=s.length() - 1)
  } else {
    s
  }
}

///|
/// `dir` 是否在 `root` 覆盖之下（含相等：根目录自身被自己覆盖）。
pub fn index_covers(root : String, dir : String) -> Bool {
  let r = norm_dir(root)
  let d = norm_dir(dir)
  if r == d {
    return true
  }
  let prefixed = d.has_prefix(r + "/")
  prefixed
}

///|
/// 父子复用决策（纯函数，BACKLOG P2 的核心）：
/// 在 `existing_roots` 里找**覆盖 project_dir 的最深根**——
///   · 命中 → reuse=true（零重复索引，子项目直接挂父索引）
///   · 无命中 → reuse=false（需新建索引，root 回填归一后的 project_dir）
/// 深者优先：同为祖先时取路径最长者（覆盖最贴近本目录）。
pub fn reuse_or_create(
  project_dir : String,
  existing_roots : Array[String],
) -> (Bool, String, String) {
  let d = norm_dir(project_dir)
  let mut best = ""
  for r in existing_roots {
    let rn = norm_dir(r)
    if index_covers(rn, d) && rn.length() > best.length() {
      best = rn
    }
  }
  if best == "" {
    (false, d, "no_covering_root")
  } else {
    (true, best, "deepest_ancestor")
  }
}

///|
/// 索引模式开关（`FIST_INDEX_MODE` 唯一读取点，判例-29 单源）：
///   · `auto`：默认开——探测/复用/新建索引（owner 指令口径）
///   · `off`：直接走现行遍历路径，零回归
/// 非法值回退 `auto`（同 `FIST_AUTH_MODE` 口径：配置写错 ≠ 环境不安全）。
pub fn index_mode() -> String {
  match @env.get_env_var("FIST_INDEX_MODE") {
    Some("off") => "off"
    _ => "auto"
  }
}
