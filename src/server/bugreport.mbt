/// bugreport.mbt —— bug 上报 + 清单（"上报 → 修复"闭环）工具实现
///
/// 提供两个 MCP 工具背后的纯逻辑：
///   - report_bug：把一次运行时失败追加写入 {project_dir}/memory/bugs.md
///     （OPEN 状态账本）；publish_task=true 时同时把"修复 bug: <summary>"
///     并行发布为命名空间 bugs 下的独立根任务，供系统自驱认领修复。
///   - bug_list：解析 memory/bugs.md 为 {id, ts, severity, status, summary}。
///
/// 关闭与改判由本模块的 bug_fix / bug_mark_status 完成（BUG-9 之前只能人肉编辑），
/// 状态只存在于抬头一行，正文与叙述面保持追加。路径一律相对拼接（mem_join），跨平台可移植。

///|
/// 允许的 severity 取值（缺省 medium；BUG-88：本集合与账本抬头文法逐字相等，由生成器把关）。
fn bug_severities() -> Array[String] {
  // BUG-88：这套集合必须与账本抬头文法（memory/bugs.md 的 `## BUG-n [时间] [严重度] 状态`）
  // **逐字相等**——gen_plugins 生成前会比对两侧，漂移即 FATAL。
  // 旧集里的 `open` 是个状态词冒充严重度：省略 severity 时默认落 [open]，
  // 而判据只认 high|medium|low ⇒ 一条不传 severity 的正常上报就能把账本写成读不到的抬头。
  ["critical", "high", "medium", "low"]
}

///|
/// severity 是否合法（防枚举外值注入）。
fn bug_severity_ok(sev : String) -> Bool {
  bug_severities().any(fn(s : String) { s == sev })
}

///|
/// 校验项目目录：拒绝空串 / 路径穿越（".."）。
/// BUG-664：绝对路径（盘符 `E:/proj` 或 `/`-rooted）**放行**——落点仍是
/// `{project_dir}/memory/bugs.md`，写面不因绝对/相对而变化；跨项目调用方
/// （如 vq 仓的 agent）因此可以把缺陷落到自己项目的台账。
/// 盘符相对形态（`C:rel`，盘符后无斜杠）仍拒：解析基准不明确。
fn bug_project_dir_ok(dir : String) -> Bool {
  if dir.is_empty() {
    return false
  }
  if dir.contains("..") {
    return false
  }
  // 盘符形态（`X:` 开头）若非绝对（`E:/x`）则拒——盘符相对形态（`C:rel`）解析基准不明确
  if dir.length() >= 2 && dir[1] == ':' && !bug_project_dir_is_abs(dir) {
    return false
  }
  true
}

///|
/// project_dir 的**生效目录**：绝对路径直接生效（BUG-664，不与 caller cwd 拼接）；
/// 相对路径在调用方 cwd 有效时拼成绝对路径，否则逐字原样返回。
/// ⚠️ 只用于派生落点（bug_file_path 等）；**绝不能**把它喂回 `bug_project_dir_ok`
/// —— 那是对原始输入的校验，派生出来的绝对路径在 Windows 上带盘符、必被它拒。
/// env 不存在时本函数与旧行为逐字一致（返回 project_dir 本身）。
fn bug_eff_dir(project_dir : String) -> String {
  if bug_project_dir_is_abs(project_dir) {
    return bug_resolve_path(project_dir)
  }
  let caller = bug_caller_cwd()
  if caller.is_empty() {
    project_dir
  } else {
    bug_abs_path(caller, project_dir)
  }
}

///|
/// bugs.md 路径。所有 bug 工具（report_bug / bug_list / bug_list_with_links /
/// bug_mark_status / bug_fix / bug_read_text）统一走这一条 ⇒ 落点口径一致。
fn bug_file_path(project_dir : String) -> String {
  mem_join(mem_dir(bug_eff_dir(project_dir)), "bugs.md")
}

///|
/// 在字符串中自 `from` 起找字符，返回下标或 -1。
fn bug_char_index(s : String, ch : Char, from : Int32) -> Int32 {
  let mut i = from
  while i < s.length() {
    if s[i].to_int() == ch.to_int() {
      return i
    }
    i = i + 1
  }
  -1
}

///|
/// 是否 bug 条目头行（`## BUG-<n> [日期] [严重度] 状态`）。
fn bug_is_header(line : String) -> Bool {
  if !line.has_prefix("## BUG-") {
    return false
  }
  // BUG-434：抬头必须是「日期 + 严重度 + 状态」**三段式**，且后两段在闭集内。
  //
  // 为什么必须收紧：`bug_fix` / `report_bug` 把 evidence/detail **原样追加**进账本
  // （叙述面只追加，这个方向是对的），而调用方完全可能在里面写小节标题
  // （实测：我写了 `## BUG-421：…`），**甚至只是在围栏代码块里引用一行既有抬头** ——
  // 那些行以前会被当成条目抬头 ⇒ 「同编号两条 ⇒ 后一条覆盖前一条 ⇒ 真实状态不进任何计数」。
  //
  // 口径与 `scripts/gen_plugins.py` 的 `RE_BUG_STATUS` 一致（同一条抬头文法）。
  //
  // ⚠️ 关键坑（实测抓出来的）：**不能用 `bug_parse_header` 的 status** ——
  // 它对「status 段为空」会**默认补 `"OPEN"`**（见 `sure_status`，那是给解析容错用的），
  // 拿它做「是不是条目」的判据 ⇒ `## BUG-NNN [x] [medium]`（缺状态）会被判成条目。
  // 注：示例编号写成 `NNN` 而非真数字 —— `check_bug_reference_integrity.py` 的 J1 把注释面
  //     `BUG-<数字>` 一律当引用（这是对的：翻旧账时数字会被当成账本条目去查），
  //     示例若要可点就必须先入账，不值得为一个举例在账本里造一条假 BUG。
  // ⇒ 这里自己解析原始三段，**空就是空**。
  let raw = line.trim().to_owned()
  let body = if raw.has_prefix("## ") {
    raw[3:raw.length()].to_owned()
  } else {
    raw
  }
  let sp = bug_char_index(body, ' ', 0)
  if sp < 0 {
    return false
  }
  let id = body[0:sp].to_owned()
  if !id.has_prefix("BUG-") {
    return false
  }
  let tail = body[sp + 1:body.length()].to_owned()
  // BUG-569：id 之后必须**紧跟 `[`**（三段式第一段的起点）。
  //
  // 为什么必须卡住这一格：只验「尾部存在 `[时间] [严重度] 状态`」是不够的 ——
  // `bug_next_bracket` 会**跨过 id 后的任意散文**去找第一个 `[`，于是
  // `## BUG-206 锁：<evidence 散文>…[2026-10-15T10:53:48Z] [high] FIXED`
  // （memory/bugs.md:3839，BUG-481 病灶本身，append-only 保留）被判成条目抬头
  // ⇒ `bug_list` 回 554 条而投影头 553 条，差 1 条幻影条目。
  // 口径对齐 `scripts/gen_plugins.py` 的 `RE_BUG_HEAD`（`BUG-n \[` 紧跟）。
  if !tail.has_prefix("[") {
    return false
  }
  let ts = bug_next_bracket(tail)
  let after_ts = bug_after_bracket(tail)
  let sev = bug_next_bracket(after_ts)
  let status_raw = bug_after_bracket(after_ts).trim().to_owned()
  if ts.is_empty() || sev.is_empty() || status_raw.is_empty() {
    return false
  }
  // 状态段可能带后缀（`DUPLICATE →BUG-1` / `FALSE_POSITIVE (evidence)`）⇒ 只取**首个词**
  // 再进闭集比对（否则合法抬头会被误判成非条目）。
  let status_word = bug_first_status_word(status_raw)
  bug_severities().contains(sev) && !status_word.is_empty()
}

///|
/// 取首个 `[...]` 括号内容；无则返回空串。
fn bug_next_bracket(rest : String) -> String {
  let li = bug_char_index(rest, '[', 0)
  if li < 0 {
    return ""
  }
  let ri = bug_char_index(rest, ']', li)
  if ri < 0 {
    return ""
  }
  rest[li + 1:ri].to_owned()
}

///|
/// 返回首个 `[...]` 之后的内容（不含括号本身）。
fn bug_after_bracket(rest : String) -> String {
  let li = bug_char_index(rest, '[', 0)
  if li < 0 {
    return rest
  }
  let ri = bug_char_index(rest, ']', li)
  if ri < 0 {
    return rest
  }
  rest[ri + 1:rest.length()].to_owned()
}

///|
/// 状态段的空白分词（空格 / tab / CR；不按 Unicode 空白扩展，抬头文法只接受这些）。
fn bug_status_space(c : Int32) -> Bool {
  c == ' '.to_int() ||
  c == '\t'.to_int() ||
  c == '\r'.to_int() ||
  c == '\n'.to_int()
}

///|
/// BUG-500 残余：取 `]` 后**第一个空白分隔 token**，且它必须属于闭集。
/// 旧实现把整段当 status，导致 `FIXED ← 注释` 污染聚合；这里不扫描后续注释，
/// 因而注释里即使出现另一个状态词也不会被误选。没有合法词时回空串。
fn bug_first_status_word(raw : String) -> String {
  let mut i = 0
  while i < raw.length() && bug_status_space(raw[i].to_int()) {
    i = i + 1
  }
  let start = i
  while i < raw.length() && !bug_status_space(raw[i].to_int()) {
    i = i + 1
  }
  if start == i {
    return ""
  }
  let word = raw[start:i].to_owned()
  if bug_status_closed().contains(word) {
    word
  } else {
    ""
  }
}

///|
/// 从状态段提取 DUPLICATE 的 `→BUG-m` 主编号。箭头后只取到下一个空白，
/// 因而 `→BUG-1 ← 注释` 不会把注释一起吞进 duplicate_of。
fn bug_duplicate_target(raw : String) -> String {
  let arrow = raw.split("→").to_array()
  if arrow.length() < 2 {
    return ""
  }
  let tail = arrow[1].trim().to_owned()
  let mut end = 0
  while end < tail.length() && !bug_status_space(tail[end].to_int()) {
    end = end + 1
  }
  if end == 0 {
    ""
  } else {
    tail[0:end].to_owned()
  }
}

///|
/// 抬头解析的完整内部形态：(id, ts, severity, status, duplicate_of)。
fn bug_parse_header_parts(
  line : String,
) -> (String, String, String, String, String) {
  let raw = line.trim().to_owned()
  // 去掉 "## " 前缀后再定位 id
  let body = if raw.has_prefix("## ") {
    raw[3:raw.length()].to_owned()
  } else {
    raw
  }
  let sp = bug_char_index(body, ' ', 0)
  let id = if sp < 0 { body } else { body[0:sp].to_owned() }
  let tail = if sp < 0 { "" } else { body[sp + 1:body.length()].to_owned() }
  let ts = bug_next_bracket(tail)
  let after_ts = bug_after_bracket(tail)
  let sev = bug_next_bracket(after_ts)
  let status_raw = bug_after_bracket(after_ts).trim().to_owned()
  let status_word = bug_first_status_word(status_raw)
  let status = if status_word.is_empty() && status_raw.is_empty() {
    "OPEN"
  } else {
    status_word
  }
  let dup_of = if status == "DUPLICATE" {
    bug_duplicate_target(status_raw)
  } else {
    ""
  }
  (id, ts, sev, status, dup_of)
}

///|
/// 从头部行解析出 (id, ts, severity, status)。
fn bug_parse_header(line : String) -> (String, String, String, String) {
  let (id, ts, sev, status, _) = bug_parse_header_parts(line)
  (id, ts, sev, status)
}

///|
/// 提取 `- key: value` 行的值（key 名匹配则回 Some(value)）。
fn bug_field_value(line : String, key : String) -> String? {
  let t = line.trim().to_owned()
  if !t.has_prefix("- ") {
    return None
  }
  let body = t[2:t.length()].to_owned()
  let colon = bug_char_index(body, ':', 0)
  if colon < 0 {
    return None
  }
  let k = body[0:colon].trim().to_owned()
  if k != key {
    return None
  }
  Some(body[colon + 1:body.length()].trim().to_owned())
}

///|
/// 把 bugs.md 全文解析为条目 Json 数组。
fn bug_parse(text : String) -> Array[Json] {
  let out : Array[Json] = []
  let mut cur : Map[String, Json] = Map([])
  let mut active : Bool = false
  for raw in text.split("\n") {
    let t = raw.trim().to_owned()
    if bug_is_header(t) {
      // 收拢上一条
      if active {
        out.push(Json::object(cur))
      }
      let (id, ts, sev, status, dup_of) = bug_parse_header_parts(t)
      cur = Map([
        ("id", Json::string(id)),
        // BUG-11：与写侧 report_bug 的 `bug_id` 同名对齐，两个键都给 ⇒ 任一读法都对得上账
        ("bug_id", Json::string(id)),
        ("ts", Json::string(ts)),
        ("severity", Json::string(sev)),
        ("status", Json::string(status)),
        ("summary", Json::string("")),
      ])
      if !dup_of.is_empty() {
        cur.set("duplicate_of", Json::string(dup_of))
      }
      active = true
    } else if active {
      let fields = [
        ("summary", "summary"),
        ("detail", "detail"),
        ("ref_call", "ref_call"),
        ("reported_by", "reported_by"),
        ("task_id", "task_id"),
      ]
      for (jkey, mkey) in fields {
        match bug_field_value(t, mkey) {
          Some(v) => if v != "" { cur.set(jkey, Json::string(v)) }
          None => ()
        }
      }
    }
  }
  if active {
    out.push(Json::object(cur))
  }
  out
}

///|
/// 解析非负整数（bug 序号用；解析失败返回 0）。
/// R12-R2（BUG-215）：加 Int 溢出哨兵——MoonBit Int 为 32 位，异常长数字串
/// 会在 `acc * 10 + d` 处溢出并静默绕回。阈值 2e8（*10 后 2e9 < 2^31），
/// 超过即 break（返回已累积部分，不产出乱数）。
fn bug_parse_int(s : String) -> Int32 {
  let int_safe : Int32 = 200_000_000
  let mut acc : Int32 = 0
  for c in s {
    let ci = c.to_int()
    if ci >= 48 && ci <= 57 {
      if acc >= int_safe {
        break
      }
      acc = acc * 10 + ci - 48
    } else {
      break
    }
  }
  acc
}

///|
/// 计算下一个 bug 序号（解析既有条目的最大 BUG-n，+1；无则从 1 起）。
fn bug_next_seq(text : String) -> Int32 {
  let mut max_n : Int32 = 0
  for raw in text.split("\n") {
    let t = raw.trim().to_owned()
    if bug_is_header(t) {
      let body = t[3:t.length()].to_owned()
      let sp = bug_char_index(body, ' ', 0)
      let id = if sp < 0 { body } else { body[0:sp].to_owned() }
      // id = "BUG-n"
      if id.has_prefix("BUG-") {
        let n = bug_parse_int(id[4:id.length()].to_owned())
        if n > max_n {
          max_n = n
        }
      }
    }
  }
  max_n + 1
}

///|
/// 上报一个 bug：追加到 memory/bugs.md（OPEN 状态）；publish_task=true 时
/// 把"修复 bug: <summary>"并行发布为 bugs 命名空间下的独立根任务。
pub fn report_bug(
  project_dir : String,
  summary : String,
  detail~ : String,
  severity~ : String,
  ref_call_id~ : String,
  reported_by~ : String,
  publish_task~ : Bool,
  // BUG-8：修复单落哪个 ns 由调用方决定（缺省 "bugs" ⇒ 既有调用零回归）
  task_ns~ : String = "bugs",
  // BUG-354 收口（R53）：这里曾声明 `github_sync~` / `github_repo~` 两个**从不被消费**的参数
  // （全仓零调用点；真正的外发走 handler 的 auto_push / github_flush_* 通道）。留着就是
  // 「调用方以为传了就同步」的契约谎言，故删除；外发能力一字未动。
  eng : @engine.FistEngine,
  now~ : String,
) -> Result[Json, String] {
  if !bug_project_dir_ok(project_dir) {
    return Err(
      "report_bug: 非法 project_dir（拒绝绝对路径/穿越/盘符）",
    )
  }
  if summary.is_empty() {
    return Err("report_bug: summary 不能为空")
  }
  let sev = if severity.is_empty() { "medium" } else { severity }
  if !bug_severity_ok(sev) {
    return Err(
      "report_bug: 非法 severity=" +
      sev +
      "（合法值：critical/high/medium/low；缺省 medium。BUG-88：闭集必须等于抬头文法）",
    )
  }
  // T0r3 写入门禁：越界 fail-closed，绝不落笔
  match write_gate_ok(project_dir, "memory/bugs.md") {
    Ok(_) => ()
    Err(e) => return Err(e)
  }
  // 目录也要按生效基准创建；env 不存在时与旧行为逐字一致（仍是相对 server cwd）。
  mem_ensure_dir(mem_dir(bug_eff_dir(project_dir)))
  let path = bug_file_path(project_dir)
  let old = match mem_read(path) {
    None => ""
    Some(s) => s
  }
  let seq = bug_next_seq(old)
  // ⚠️ **BUG-489（R89 修）：编号分配的「读-算-写」之间有窗口，并发 lane 会撞号。**
  //
  // 失效形态（实测）：A 读账本得 max=487 ⇒ 算出 BUG-488 ⇒ 构造正文；
  // 同一时刻 B 也读同一份 max=487 ⇒ 也算出 BUG-488 ⇒ 两边不同事同号。
  // 实测代价：外部 `4d3833acd` 说「修 BUG-488（release reapply）」，
  // 而本服务端把 BUG-488 分配给了另一条缺陷 ⇒ 同一编号指两件事，
  // 而「孤儿引用」判据因「号确实存在」而**假绿**（BUG-489 正文）。
  //
  // **为什么不加锁**：本函数是 MoonBit 跑在 MCP 服务端进程里，账本是普通文件；
  // 真正的文件锁（`lock_acquire`）是**另一个工具面**且需要调用方参与，
  // 在这里加锁会把「记账」变成「要人配合的协议」。
  //
  // **改用的收法（乐观复核）**：算完 seq 之后**再读一次账本**，
  // 若最大号已变大（别的 lane 刚写进新条目）⇒ **顺延到新最大号 + 1**，然后再落笔。
  // 这只缩小窗口、不是消除（图灵意义上的原子追加仍需文件锁），
  // 但**把「必然撞」压到「极窄窗口内才撞」**，且**零调用方改动**。
  //
  // ⚠️ 诚实边界：**它不是 CAS**（两次读之间仍可能有人插入）。
  //    真正的消除需要「拿到文件锁 → 读 → 算 → 写 → 放锁」，属账本格式/协议改动（BUG-489 方案 A）。
  let seq2 = bug_next_seq(
    match mem_read(path) {
      None => ""
      Some(s) => s
    },
  )
  let final_seq = if seq2 > seq { seq2 } else { seq }
  let bug_id = "BUG-" + final_seq.to_string()

  // 可选：发布修复根任务（best-effort；失败不阻断落账，仅在返回里体现）
  let mut task_id : String = ""
  // BUG-204：发布失败此前被 `Err(_) => ()` 静默吞掉——上面注释承诺"仅在返回里体现"，
  // 返回里却既无 task_id 也无错误位，且 task_namespace 照旧回显 ⇒ 调用方以为单已发。
  let mut publish_error : String = ""
  // BUG-8：修复单落到哪个 ns 由调用方决定（缺省仍 "bugs"，零回归）。
  // 过去这里写死 ns="bugs"，与发起轮的 ns 断裂：按批次 ns 查不到修复单，
  // 「子单全部 verify 后父任务自动上卷」这条生命周期对 issue_up 通道永不触发。
  // 无论有没有发单都把生效 ns 回显出去（空 publish_task 时回空串，不是 "bugs"）。
  let eff_task_ns = if task_ns.is_empty() { "bugs" } else { task_ns }
  if publish_task {
    match
      eng.publish_parallel(
        ns=eff_task_ns,
        description="修复 bug: " + summary,
        created_by=if reported_by.is_empty() {
          "bug_reporter"
        } else {
          reported_by
        },
        project_dir~,
        now~,
      ) {
      Ok(id) => task_id = id
      Err(e) => publish_error = e
    }
  }

  let lines : Array[String] = []
  lines.push("## " + bug_id + " [" + now + "] [" + sev + "] OPEN\n")
  lines.push("- summary: " + summary + "\n")
  if !detail.is_empty() {
    lines.push("- detail: " + detail + "\n")
  }
  if !ref_call_id.is_empty() {
    lines.push("- ref_call: " + ref_call_id + "\n")
  }
  if !reported_by.is_empty() {
    lines.push("- reported_by: " + reported_by + "\n")
  }
  if !task_id.is_empty() {
    lines.push("- task_id: " + task_id + "\n")
  }
  lines.push("\n")
  let entry = lines.fold(init="", fn(acc, l) { acc + l })
  // 末尾空行归一（2026-10-26 Lane D 实测：`09c0867c` 只修了 `bug_lines_to_text`
  // 那条路——`bug_fix` / `bug_mark_status` 走它；而**本函数**是自己 fold 出 entry 再
  // `old + entry` 直拼，根本不经过 `bug_lines_to_text` ⇒ 那笔修复对 report_bug 无效。
  // 叠加效应：`old` 以 `\n` 结尾（`split` 语义未参与），`entry` 又以 `lines.push("\n")`
  // 收尾 ⇒ 落盘 `…\n` + `\n` = **尾部两个换行**，pre-commit 的
  // `git diff --cached --check` 报 `new blank line at EOF` 挡住整笔提交。
  // 归一为「无尾部空行、恰好一个终止换行」，与 `bug_lines_to_text` 同口径（单一语义，两处实现）。
  let combined = old + entry
  let mut end = combined.length()
  while end > 0 && combined[end - 1] == '\n' {
    end = end - 1
  }
  let normalized = combined[0:end].to_owned() + "\n"
  if !mem_write(path, normalized) {
    return Err("report_bug: 写入 bugs.md 失败: " + path)
  }
  let m : Map[String, Json] = Map([])
  m.set("bug_id", Json::string(bug_id))
  // BUG-11：写侧叫 bug_id、读侧（bug_list 行）叫 id，按写侧字段名对账的读侧静默拿 null。
  // 两侧都发这两个键 ⇒ 任一字段名都对得上；不删旧键 ⇒ 既有调用零回归。
  m.set("id", Json::string(bug_id))
  m.set("status", Json::string("OPEN"))
  m.set("path", Json::string(path))
  // BUG-134：resolved_path 是**绝对**落点（BUG-5 的自述一直这么写，实现却回显相对路径）；
  // server_cwd 同批回显，调用方拿两者一比就知道账写进了哪本台账（插件连接器的 cwd 不是仓库根时尤其必要）。
  // resolved_path 以**生效基准**算：FIST_CALLER_CWD 有效时落调用方 cwd，否则落 server cwd。
  // BUG-664：绝对 project_dir 直接生效，不再与基准拼接（否则产出 `根/盘符/...` 畸形串）。
  // server_cwd 仍是真实 server cwd（不因 env 被顶替）；caller_cwd 是新增键，旧键一个不删。
  // env / cwd 属进程级稳定量，这几行紧邻读取不会互相漂移。
  let cwd = bug_server_cwd()
  let caller = bug_caller_cwd()
  m.set("resolved_path", Json::string(bug_resolved_path(project_dir)))
  m.set("server_cwd", Json::string(cwd))
  m.set("project_dir", Json::string(project_dir))
  m.set("caller_cwd", Json::string(caller))
  m.set(
    "task_namespace",
    Json::string(if publish_task { eff_task_ns } else { "" }),
  )
  if !task_id.is_empty() {
    m.set("task_id", Json::string(task_id))
  }
  if !publish_error.is_empty() {
    m.set("publish_error", Json::string(publish_error))
  }
  Ok(Json::object(m))
}

///|
/// 列出 {project_dir}/memory/bugs.md 里的 bug 条目（含 status 的均返回）。

///|
/// 带**关联修复单当前状态**的 bug 清单（BUG-9 的读侧出路）。
///
/// 写侧按声明的设计不做状态 API（本模块文件头：关闭由修复方直接编辑条目完成），
/// 但读侧此前只能看到抬头写的 OPEN——账本与任务库两份账于是可以互相矛盾而无人发现
/// （原始证据：Cypy 的 bugs.md 八条全 OPEN，同轮八张修复单 verify 回复全「已完成」）。
/// 这里给每条带 task_id 的条目挂 `linked_task_status`，并汇总 `open_with_linked_done`
/// ——"账本说没修、任务库说修完了"变成一次调用就能看见的数，而不是靠人对照。
/// 状态查询由调用方注入（纯函数不碰引擎，便于白盒锁）。
pub fn bug_list_with_links(
  project_dir : String,
  task_status_of : (String) -> String,
) -> Result[Json, String] {
  match bug_list(project_dir) {
    Err(e) => Err(e)
    Ok(j) => {
      let entries = match jget(j, "bugs") {
        Some(Array(a)) => a
        _ => []
      }
      let enriched : Array[Json] = []
      let mut open_with_linked_done = 0
      for e in entries {
        match e {
          Object(m) => {
            let status = match m.get("status") {
              Some(Json::String(s)) => s
              _ => ""
            }
            let tid = match m.get("task_id") {
              Some(Json::String(s)) => s
              _ => ""
            }
            let linked = if tid == "" { "" } else { task_status_of(tid) }
            if linked != "" {
              m.set("linked_task_id", Json::string(tid))
              m.set("linked_task_status", Json::string(linked))
            }
            // 只对"抬头仍 OPEN 但关联单已完成"这一类计账——那正是两份账矛盾的形状
            if status == "OPEN" && linked == "已完成" {
              open_with_linked_done = open_with_linked_done + 1
            }
            enriched.push(Json::object(m))
          }
          _ => enriched.push(e)
        }
      }
      let top = match j {
        Object(m) => m
        _ => Map([])
      }
      top.set("bugs", Json::array(enriched))
      top.set(
        "open_with_linked_done",
        Json::number(open_with_linked_done.to_double()),
      )
      top.set(
        "note",
        Json::string(
          "open_with_linked_done>0 ⇒ 账本抬头与任务库当前状态互相矛盾：要么该条已修完但抬头没改 FIXED（记账规则允许就地改抬头），要么修复单被误标完成。linked_task_status 取自任务库实时状态，空串=该条目没有关联修复单或任务已不存在。",
        ),
      )
      Ok(Json::object(top))
    }
  }
}

///|
pub fn bug_list(project_dir : String) -> Result[Json, String] {
  if !bug_project_dir_ok(project_dir) {
    return Err(
      "bug_list: 非法 project_dir（拒绝绝对路径/穿越/盘符）",
    )
  }
  let path = bug_file_path(project_dir)
  let text = match mem_read(path) {
    None => ""
    Some(s) => s
  }
  let entries = bug_parse(text)
  // 同 report_bug：resolved_path 以生效基准算（绝对 project_dir 直接生效，BUG-664）；
  // server_cwd 仍是真实 server cwd；caller_cwd 新增键不删旧键。env / cwd 进程级稳定，紧邻读取不会漂移。
  let cwd = bug_server_cwd()
  let caller = bug_caller_cwd()
  Ok(
    Json::object({
      "path": Json::string(path),
      "project_dir": Json::string(project_dir),
      "resolved_path": Json::string(bug_resolved_path(project_dir)),
      "server_cwd": Json::string(cwd),
      "caller_cwd": Json::string(caller),
      "count": Json::number(entries.length().to_double()),
      "bugs": Json::array(entries),
    }),
  )
}

///|
/// 抬头状态闭集（真源 = 本账本顶部「记账规则」段，2026-09-27 立）。
/// 写侧与判据共用这一份，避免"API 收 Fixed、抬头写 FIXED、投影数成第三种"三套话。
fn bug_status_closed() -> Array[String] {
  ["OPEN", "FIXED", "FALSE_POSITIVE", "DUPLICATE"]
}

///|
/// 按行切正文（与 bug_lines_to_text 互为逆运算：写回时统一补 \n）。
fn bug_lines_of(text : String) -> Array[String] {
  let out : Array[String] = []
  for v in text.split("\n") {
    out.push(v.to_owned())
  }
  out
}

///|
fn bug_lines_to_text(lines : Array[String]) -> String {
  // 末尾连续空行归一（2026-10-26 实测踩了 4 次的坑）：
  // `bug_read_text` 用 `split("\n")` 读，文件以 `\n` 结尾时会留一个末尾空串元素；
  // `bug_fix` / `bug_mark_status` / `report_bug` 又在 `insert_at` 后追加小记/条目，
  // 两者叠加写盘就成了「尾部空行」—— 而 pre-commit 的
  // `git diff --cached --check` 把 `new blank line at EOF` 判红，整笔提交被挡。
  // 归一为「无尾部空行、恰好一个终止换行」。
  let mut end = lines.length()
  while end > 0 && lines[end - 1].trim().is_empty() {
    end = end - 1
  }
  let mut acc = ""
  let mut i = 0
  while i < end {
    acc = acc + lines[i] + "\n"
    i = i + 1
  }
  acc
}

///|
/// 用 / 拼闭集，只为了把违例文案写得可复核（不依赖 Array::join 是否存在）。
fn bug_slash_join(items : Array[String]) -> String {
  let mut acc = ""
  for s in items {
    acc = if acc.is_empty() { s } else { acc + "/" + s }
  }
  acc
}

///|
/// 用逗号+空格拼编号列表：小记抬头 `### FIXED(ts / BUG-a, BUG-b)` 的分隔符口径
/// 必须与 gen_plugins 的 RE_FIXED_IDS 一致，别改成中文顿号（判据认半角逗号）。
fn bug_comma_join(items : Array[String]) -> String {
  let mut acc = ""
  for s in items {
    acc = if acc.is_empty() { s } else { acc + ", " + s }
  }
  acc
}

///|
/// 归一缺陷编号：接受 `9` 与 `BUG-9` 两种写法，一律输出后者。
fn bug_norm_id(bug_id : String) -> String {
  if bug_id.has_prefix("BUG-") {
    bug_id
  } else {
    "BUG-" + bug_id
  }
}

///|
/// 某编号抬头所在行（0-based），找不到回 -1。
/// BUG-241：仅取首个命中。BUG-217 等编号在账本里存在多条独立条目
/// （同号不同 ts/summary），只改首条会让真正待闭环的那条永久 OPEN。
/// 批量改判请用 `bug_header_lines`。
fn bug_header_line(lines : Array[String], bug_id : String) -> Int32 {
  let all = bug_header_lines(lines, bug_id)
  if all.is_empty() {
    -1
  } else {
    all[0]
  }
}

///|
/// 某编号抬头**全部**所在行（0-based），找不到回空数组。
/// BUG-241 修复：`bug_fix` / 依赖单行定位的路径改用它遍历所有命中，
/// 使重复编号的每条独立条目都能被真实改判，而不是只改首条。
fn bug_header_lines(lines : Array[String], bug_id : String) -> Array[Int32] {
  let want = bug_norm_id(bug_id)
  let n = lines.length()
  let out : Array[Int32] = []
  let mut i = 0
  while i < n {
    let t = lines[i].trim().to_owned()
    if bug_is_header(t) && bug_parse_header(t).0 == want {
      out.push(i)
    }
    i = i + 1
  }
  out
}

///|
/// 条目正文的结束行 = 下一条抬头（或文件尾）。
/// 小记只能插在这个界内，否则会把邻居条目的正文吞进本条目的证据里。
fn bug_entry_end(lines : Array[String], from : Int32) -> Int32 {
  let n = lines.length()
  let mut j = from + 1
  while j < n {
    if bug_is_header(lines[j].trim().to_owned()) {
      return j
    }
    j = j + 1
  }
  j
}

///|
/// 抬头那一行的三段（编号 / 时间戳 / 严重度）+ 裸状态串（可能带 `→BUG-m`）。
fn bug_split_header(line : String) -> (String, String, String, String, String) {
  bug_parse_header_parts(line.trim().to_owned())
}

///|
/// 读账本正文；文件不存在按空文处理（"编号不存在"由调用方判，这里不猜）。
fn bug_read_text(project_dir : String) -> String {
  match mem_read(bug_file_path(project_dir)) {
    None => ""
    Some(s) => s
  }
}

///|
fn bug_status_result(
  id : String,
  status : String,
  dup_of : String,
  from : String,
  changed : Bool,
  path : String,
) -> Json {
  let m : Map[String, Json] = Map([])
  m.set("bug_id", Json::string(id))
  m.set("id", Json::string(id))
  m.set("status", Json::string(status))
  m.set("from_status", Json::string(from))
  m.set("changed", Json::boolean(changed))
  if !dup_of.is_empty() {
    m.set("duplicate_of", Json::string(dup_of))
  }
  m.set("path", Json::string(path))
  Json::object(m)
}

///|
/// 把一条缺陷的抬头状态就地改掉（BUG-9 的控制面缺口：账本此前只写不销，OPEN 集合永远清不掉）。
///
/// 写盘面**只有一行**：`## BUG-n [时间] [严重度] 状态 [→BUG-m]` 的状态字段被替换，其余字节不动。
/// 叙述面（正文、`### FIXED(...)` 小记、reports/、memory/ 轮次段）按记账规则只追加——
/// 改掉旧状态不销毁历史，历史由那些面承载。同状态重复调用是幂等 no-op。
///
/// 刻意**不**允许直接标 FIXED：那条路会绕过「标 FIXED 必须有一条点名本编号的小记」这道硬门
/// （gen_plugins 生成前自检①），把账本写成生成器拒绝产出的红状态。标修好走 `bug_fix`。
pub fn bug_mark_status(
  project_dir : String,
  bug_id : String,
  new_status : String,
  dup_of? : String,
  evidence? : String,
  ts~ : String,
) -> Result[Json, String] {
  if !bug_project_dir_ok(project_dir) {
    return Err("bug_mark_status: 非法 project_dir")
  }
  if ts.trim().is_empty() {
    return Err(
      "bug_mark_status: 需要 ts（时间戳由调用层服务端盖章）",
    )
  }
  let want = bug_norm_id(bug_id)
  let closed = bug_status_closed()
  if !closed.any(fn(s : String) { s == new_status }) {
    return Err(
      "bug_mark_status: 状态 [" +
      new_status +
      "] 不在闭集 [" +
      bug_slash_join(closed) +
      "] 内",
    )
  }
  if new_status == "FIXED" {
    return Err(
      "bug_mark_status: 标 FIXED 必须走 bug_fix——它同一笔落 ### FIXED 小记；" +
      "只改抬头会撞上 gen_plugins 硬门①（标修好却无小记点名）",
    )
  }
  let path = bug_file_path(project_dir)
  let lines = bug_lines_of(bug_read_text(project_dir))
  let idx = bug_header_line(lines, want)
  if idx < 0 {
    return Err("bug_mark_status: 编号不存在 " + want)
  }
  let (id, h_ts, sev, cur_status, cur_main) = bug_split_header(lines[idx])
  let note_text = match evidence {
    None => ""
    Some(s) => s.trim().to_owned()
  }
  let add_note = new_status == "FALSE_POSITIVE" && !note_text.is_empty()

  let mut new_main = ""
  if new_status == "DUPLICATE" {
    let target = match dup_of {
      None => ""
      Some(s) => bug_norm_id(s)
    }
    if target.is_empty() {
      return Err("bug_mark_status: DUPLICATE 必须带 →BUG-m 主编号")
    }
    if target == want {
      return Err("bug_mark_status: 主编号不能指向自己 " + target)
    }
    let t_idx = bug_header_line(lines, target)
    if t_idx < 0 {
      return Err("bug_mark_status: 主编号 " + target + " 不存在")
    }
    let (_, _, _, t_status, _) = bug_split_header(lines[t_idx])
    if t_status == "DUPLICATE" {
      return Err(
        "bug_mark_status: 主编号 " +
        target +
        " 自身也是 DUPLICATE（链条不允许）",
      )
    }
    new_main = target
  }
  // 幂等：目标状态与主编号都没变、又不需要补误报立据 ⇒ 一个字节都不写。
  if cur_status == new_status && new_main == cur_main && !add_note {
    return Ok(
      bug_status_result(id, new_status, new_main, cur_status, false, path),
    )
  }
  let tail = if new_main.is_empty() { "" } else { " →" + new_main }
  lines[idx] = "## " + id + " [" + h_ts + "] [" + sev + "] " + new_status + tail
  if add_note {
    let end = bug_entry_end(lines, idx)
    lines.insert(end, "- false_positive(" + ts + "): " + note_text)
  }
  let wrote = mem_write(path, bug_lines_to_text(lines))
  if !wrote {
    return Err("bug_mark_status: 写入失败 " + path)
  }
  Ok(bug_status_result(id, new_status, new_main, cur_status, true, path))
}

///|
/// 批量标修好（BUG-9 的控制面正身）：一次调用 = 一批编号的抬头改 FIXED，
/// 外加**一条**点名整批的 `### FIXED(<ts> / BUG-a, BUG-b)` 小记（evidence 写清改了哪个真源、
/// 哪条锁钉住）。
///
/// 为什么必须同一笔写两面：记账规则把「标 FIXED」与「有小记点名」做成互锁（生成器硬门①②），
/// 分两次调用的中间态就是一本生成器拒绝产出的红账本。
/// 幂等：已 FIXED 的条目只补小记、不重改抬头；小记抬头已存在则整笔 no-op。
pub fn bug_fix(
  project_dir : String,
  bug_ids : Array[String],
  evidence~ : String,
  ts~ : String,
) -> Result[Json, String] {
  if !bug_project_dir_ok(project_dir) {
    return Err("bug_fix: 非法 project_dir")
  }
  if ts.trim().is_empty() {
    return Err("bug_fix: 需要 ts（时间戳由调用层服务端盖章）")
  }
  let ev = evidence.trim().to_owned()
  if ev.is_empty() {
    return Err(
      "bug_fix: 需要 evidence——空口标修好正是历史上假 GREEN 的来源（记账规则硬门①）",
    )
  }
  // ── R105 · 「回归锁」要求（owner 连续 4 轮未表态 ⇒ 按默认 A 执行）─────────────
  //
  // **规则**：标 FIXED 的 evidence 必须二选一 ——
  //   ① **点名一条测试文件**（`_test.mbt` / `_wbtest.mbt`），说明这次修复**留下了锁**；
  //   ② 或**写明「本修复不需锁」的理由**（纯文案 / 纯配置 / 依赖侧修不了）。
  //
  // **为什么要有出口 ②**：不是所有修复都该补锁。**无出口的硬规则会被绕过** ——
  //   本仓已多次实证（`check_scripts_naming` 的 R4「豁免条目已失效」就是为此存在）。
  //
  // **为什么只对新修复生效**（存量不追溯）：实测（R104）本仓能补锁的上限只有 **11 条**，
  //   其中 **5 条是身份/授权面**（S1/S3 家族）——它们的锁该是**行为面判据**而非单测
  //   ⇒ 逐条判「该补什么」的成本高于「把新债堵住」的收益。
  //
  // **为什么是「要求写明」而不是「硬拒」**：`bug_fix` 是高频道具（本会话已用 6 次）。
  //   硬拒会让一次修复在最后一步失败、而失败原因与修复本身无关 —— 那是可用性缺陷。
  //   ⇒ 它给出**明确出路**，但不把「没写」当成「修错了」。
  let looks_locked = ev.contains("_test.mbt") ||
    ev.contains("_wbtest.mbt") ||
    ev.contains("回归锁") ||
    ev.contains("不需锁") ||
    ev.contains("不适用锁")
  if !looks_locked {
    return Err(
      "bug_fix: evidence 必须写明「回归锁」——二选一：\n" +
      "  ① 点名一条测试文件（`_test.mbt` / `_wbtest.mbt`）或写「回归锁」；\n" +
      "  ② 写明「本修复不需锁」的理由（纯文案 / 纯配置 / 依赖侧修不了 等）。\n" +
      "  为什么：`moon test` 跑一遍绿 ≠ 留下锁 —— 前者修完那一刻绿，\n" +
      "  后者能让下一个人改回去时**当场红**。\n" +
      "  详见 reports/2026-10-30-fixed-needs-regression-lock-decision.md（R102 决策单，默认 A）。",
    )
  }
  if bug_ids.is_empty() {
    return Err("bug_fix: bug_ids 不能为空")
  }
  let path = bug_file_path(project_dir)
  let lines = bug_lines_of(bug_read_text(project_dir))
  let named : Array[String] = []
  let mut changed = 0
  let mut already = 0
  let mut insert_at = 0
  // BUG-241：同号可能有多条独立条目（BUG-217 有两条不同 ts/summary）。
  // 逐条遍历全部命中并各自改判，避免只改首条让真正待闭环的那条永久 OPEN。
  for raw_id in bug_ids {
    let want = bug_norm_id(raw_id)
    let idxs = bug_header_lines(lines, want)
    if idxs.is_empty() {
      return Err("bug_fix: 编号不存在 " + want)
    }
    if !named.contains(want) {
      named.push(want)
    }
    for idx in idxs {
      let (id, h_ts, sev, cur, cur_main) = bug_split_header(lines[idx])
      if cur == "DUPLICATE" || cur == "FALSE_POSITIVE" {
        return Err(
          "bug_fix: " +
          want +
          " 当前是 " +
          cur +
          "，终态之间不互跳（要改判先回 OPEN）",
        )
      }
      if cur != "FIXED" {
        let tail = if cur_main.is_empty() { "" } else { " →" + cur_main }
        lines[idx] = "## " + id + " [" + h_ts + "] [" + sev + "] FIXED" + tail
        changed = changed + 1
      } else {
        already = already + 1
      }
      let e = bug_entry_end(lines, idx)
      if e > insert_at {
        insert_at = e
      }
    }
  }
  let header = "### FIXED(" + ts + " / " + bug_comma_join(named) + ")"
  let exists = lines.any(fn(l : String) { l.trim().to_owned() == header })
  if !exists {
    lines.insert(insert_at, "- evidence: " + ev)
    lines.insert(insert_at, header)
    lines.insert(insert_at, "")
  }
  let wrote = mem_write(path, bug_lines_to_text(lines))
  if !wrote {
    return Err("bug_fix: 写入失败 " + path)
  }
  let m : Map[String, Json] = Map([])
  m.set("bug_ids", Json::array(named.map(fn(s : String) { Json::string(s) })))
  m.set("heading_changed", Json::number(changed.to_double()))
  m.set("already_fixed", Json::number(already.to_double()))
  m.set("note_written", Json::boolean(!exists))
  m.set("note_header", Json::string(header))
  m.set("path", Json::string(path))
  // ⚠️ **下一步必须有**：账本计数是插件态投影的真源之一（`gen_plugins.py` 读
  //    `memory/bugs.md` 的四态计数写进 `plugins/` 与 README）。改了抬头 ⇒ 投影必然漂移
  //    ⇒ `check_plugin_sync` 会红。实测这条连带已出现 4 次（R50/R70/R73/R74）。
  //
  //    **为什么本工具不自己做**：本工具是 MoonBit（MCP 服务端），**不能 spawn Python**；
  //    而 `gen_plugins.py` 是 Python。跨语言那一步只能由调用来做。
  //    ⇒ 能做的只有一件事：**把「下一步」写进回执**，让调用方不用靠记忆。
  m.set(
    "next_step",
    Json::string(
      "python scripts/gen_plugins.py —— 账本四态计数变了 ⇒ 插件态投影必然漂移，" +
      "否则 check_plugin_sync.py 会红（MoonBit 侧无法代跑 Python）",
    ),
  )
  Ok(Json::object(m))
}
