///|
/// core_task_execute_hint_wbtest.mbt —— `execute` 失败时的**出路文案**白盒锁（R145）。
///
/// 为什么补：`Task::execute_exit_hint` 是 `engine.execute` 拒绝时拼进用户回执的**唯一指引**
/// （`engine.mbt`：「非法执行: 任务处于 [...]。出路：{execute_exit_hint(...)}」）。
/// 它此前**零直接引用**（差集扫出来的），也就是没人钉过：
///   · 每个状态都返回**非空**文案（空串 = 用户只看到"非法执行"却不知道怎么办）；
///   · 不可执行的状态必须给出**具体动作**（claim / retry / reject / resume / reopen_task），
///     而不是一句无用的"当前状态不支持"。
///
/// 穷尽性由编译器保证（`match` 无 `_` 分支、9 态全列），本文件钉的是**内容质量**。

///|
/// **本文件的活口径 = 锁 4**（R145 原三格只钉「动词名存在 + 非空」，没人钉过
/// 「提示里的**目标状态串**与实际落态是否一致」——2026-11-25 计划
/// `fist-mbt/plan/active/2026-11-25-dispatch-and-stale-gaps.md` 工作项 2 补的正是这格；
/// 该计划的背景第 3 条就是这个缺口的实测记录：`Completed` 行曾写「→待领取」，
/// 而 `engine.reopen_task` 实际落「已领取」）。

///|
/// 造一个状态（用 `from_db` 走存储字面量，避免直接构造枚举变体——与真实反序列化同路）。
fn st_of(s : String) -> TaskStatus {
  Task::from_db(
    "hint-" + s,
    None,
    ".",
    "default",
    "中",
    "中",
    1,
    3,
    6,
    s,
    None,
    "描述",
    "",
    "2026-01-01T00:00:00Z",
    "2026-01-01T00:00:01Z",
    None,
    "deferred",
    [],
    false,
  ).get_status()
}

///|
/// 造一个**任务实体**（同样走 `from_db`，与真实反序列化同路）。
/// 锁 4 要用它调域迁移方法（`reopen` / `reject` / `retry` / `resume_task` 都挂在 `Task` 上）。
fn task_of(s : String) -> Task {
  Task::from_db(
    "hint-" + s,
    None,
    ".",
    "default",
    "中",
    "中",
    1,
    3,
    6,
    s,
    Some("exec-1"),
    "描述",
    "",
    "2026-01-01T00:00:00Z",
    "2026-01-01T00:00:01Z",
    None,
    "deferred",
    [],
    false,
  )
}

///|
/// 锁 1：**9 个状态全部返回非空文案**（空串等于没有指引）。
test "execute_exit_hint_all_nine_non_empty" {
  let keys : Array[String] = [
    "待领取", "已领取", "拆分中", "执行中", "待验收", "已完成",
    "已归档", "已打回", "已暂停",
  ]
  for k in keys {
    let hint = Task::execute_exit_hint(st_of(k))
    assert_true(!hint.is_empty())
  }
}

///|
/// 锁 2：**不可执行的状态必须给出具体动作**，且动作名是真实存在的工具/方法名。
///
/// 这些是用户唯一的自救线索：写错动词（比如让已归档的去 `retry`）比不写更糟——
/// 用户会照着做然后再次失败。
test "execute_exit_hint_actions_are_real_and_correct" {
  // 待领取 ⇒ claim
  assert_true(Task::execute_exit_hint(st_of("待领取")).contains("claim"))
  // 已打回 ⇒ retry
  assert_true(Task::execute_exit_hint(st_of("已打回")).contains("retry"))
  // 待验收 ⇒ reject（改交付物前必须先打回）
  assert_true(Task::execute_exit_hint(st_of("待验收")).contains("reject"))
  // 已暂停 ⇒ resume
  assert_true(Task::execute_exit_hint(st_of("已暂停")).contains("resume"))
  // 已完成 / 已归档 ⇒ reopen_task（不是 retry —— 终态没有 retry 出路）
  assert_true(
    Task::execute_exit_hint(st_of("已完成")).contains("reopen_task"),
  )
  assert_true(
    Task::execute_exit_hint(st_of("已归档")).contains("reopen_task"),
  )
  assert_true(!Task::execute_exit_hint(st_of("已归档")).contains("retry"))
}

///|
/// 锁 3：**可执行三态共享同一句**「已是可执行状态，直接 execute」——
/// 它们本来就该 execute 成功，走到这里只可能是调用方多余地先问了文案；
/// 若有人把这句改成"先做点什么"，说明可执行集合被动过了，必须重新审视。
test "execute_exit_hint_executable_trio_is_uniform" {
  let a = Task::execute_exit_hint(st_of("已领取"))
  let b = Task::execute_exit_hint(st_of("拆分中"))
  let c = Task::execute_exit_hint(st_of("执行中"))
  assert_eq(a, b)
  assert_eq(b, c)
  assert_true(a.contains("直接 execute"))
}

///|
/// 锁 4（**文案自证 · 计划工作项 2**）：提示里的**目标状态串**必须等于实际落态。
///
/// 这一格与锁 2 的分工：锁 2 只验「动词名出现过」（`contains("retry")`），
/// 写错目标态（"retry（→已领取）"）它照样绿 —— 动词在、方向错，用户照做仍然失败。
/// 本格把每个提示里出现的 `（→X态）` 抽出来，与该动作在**域对象上的真实落态**
/// （`Task::reopen` / `reject` / `retry` / `resume_task`）逐条对表。
///
/// ⚠️ **为什么不用 `engine.reopen_task` / `retry_task` / `resume_task` 当基准**：
/// 它们是 `pub fn`，但签名都要 `FistEngine` + 已落库的 task_id + `store.get_task`，
/// 而**状态迁移本身全部委托给域对象**（`engine.mbt:1350` `t.reopen()` /
/// `:1386` `t.reject(...)` / `:1412` `t.retry()` / `:1462` `t.resume_task()`，四处各一处，
/// 无第二份实现）。⇒ 域对象就是引擎层的唯一真源，拿它对表等价且不引依赖。
/// （判例-29 同族：机制格要对准**机制所在的那一层**，不是对准最外层包装。）
test "execute_exit_hint_target_status_matches_real_landing" {
  // (当前态, 提示文案, 该文案承诺的目标态)
  let cases : Array[(String, String, String)] = [
    // 「待领取」行的文案不带 `（→…）`，只有动词 claim；而「已完成」行有**两个**目标态串
    // （reopen_task→已领取、execute→执行中），只断言第一个会漏掉第二个漂移。
    ("已打回", Task::execute_exit_hint(st_of("已打回")), "执行中"),
    ("待验收", Task::execute_exit_hint(st_of("待验收")), "已打回"),
    ("已暂停", Task::execute_exit_hint(st_of("已暂停")), "已领取"),
    ("已完成", Task::execute_exit_hint(st_of("已完成")), "已领取"),
    ("已完成", Task::execute_exit_hint(st_of("已完成")), "执行中"),
  ]
  for (from, hint, promised) in cases {
    if !hint.contains("（→" + promised + "）") {
      abort(
        "[" +
        from +
        "] 的出路文案没有承诺目标态 [" +
        promised +
        "]，实得：" +
        hint,
      )
    }
  }

  // —— 对表：承诺的目标态 == 域方法的真实落态 ——
  // claim：待领取 -> 已领取
  match task_of("待领取").claim(assignee="probe") {
    Err(e) => abort("claim 前置被拒，对表无法自证：\{e}")
    Ok(t) =>
      if t.status_to_string() != "已领取" {
        abort("claim 实际落态不是 已领取：\{t.status_to_string()}")
      }
  }
  // reopen：已完成 -> 已领取（★计划背景第 3 条的病灶行；写成 待领取 本格必红）
  match task_of("已完成").reopen() {
    Err(e) => abort("reopen 前置被拒，对表无法自证：\{e}")
    Ok(t) =>
      if t.status_to_string() != "已领取" {
        abort(
          "reopen 实际落态漂移：\{t.status_to_string()}（文案承诺 已领取）",
        )
      }
  }
  // reject：待验收 -> 已打回
  match task_of("待验收").reject(reason="probe") {
    Err(e) => abort("reject 前置被拒，对表无法自证：\{e}")
    Ok(t) =>
      if t.status_to_string() != "已打回" {
        abort("reject 实际落态漂移：\{t.status_to_string()}")
      }
  }
  // retry：已打回 -> 执行中
  match task_of("已打回").retry() {
    Err(e) => abort("retry 前置被拒，对表无法自证：\{e}")
    Ok(t) =>
      if t.status_to_string() != "执行中" {
        abort("retry 实际落态漂移：\{t.status_to_string()}")
      }
  }
  // resume_task：已暂停 -> 已领取
  match task_of("已暂停").resume_task() {
    Err(e) => abort("resume_task 前置被拒，对表无法自证：\{e}")
    Ok(t) =>
      if t.status_to_string() != "已领取" {
        abort("resume_task 实际落态漂移：\{t.status_to_string()}")
      }
  }
}

///|
/// 锁 5（**变异对照**，判例-29/判例-30）：直接断言 `execute_exit_hint` 源码块里的
/// 目标态串真的还在代码里，而不是只在注释里。
///
/// 手法要点（判例-30 踩过）：锚定**行首真实分支行**并 trim 后要求以
/// `"已完成→…reopen_task（→已领取）"` 起头 —— 注释行 trim 后以 `///` 起头，天然排除；
/// 于是「把 `Completed` 分支改回 →待领取」会让本格红，而不会被自家文档喂绿。
test "mutation_control: exit hint target status strings present in code" {
  let src = @fs.read_file_to_string("src/core/core_task.mbt", encoding="utf8") catch {
    _ => abort("变异对照读不到被测源码：src/core/core_task.mbt")
  }
  let mut seen_completed = false
  let mut seen_paused = false
  let mut seen_rejected = false
  for line in src.split("\n") {
    let l = line.trim()
    if l.has_prefix(
        "\"已完成→原地更正交付物请 reopen_task（→已领取）",
      ) {
      seen_completed = true
    }
    if l == "Paused => \"已暂停→先 resume（→已领取）再 execute\"" {
      seen_paused = true
    }
    if l.has_prefix(
        "\"已打回→先 retry（→执行中）再 execute 覆盖交付物\"",
      ) {
      seen_rejected = true
    }
  }
  if !seen_completed {
    abort(
      "变异对照失效：`Completed` 分支的目标态串不见了（若改成 →待领取，本格即红）",
    )
  }
  if !seen_paused {
    abort("变异对照失效：`Paused` 分支的目标态串不见了")
  }
  if !seen_rejected {
    abort("变异对照失效：`Rejected` 分支的目标态串不见了")
  }
}
