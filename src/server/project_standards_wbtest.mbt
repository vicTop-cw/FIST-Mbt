/// project_standards_wbtest.mbt —— R116 四态规范的白盒回归锁。
///
/// 为什么必须有：`project_standards` 是对外承诺"本项目怎么算合规"的工具，此前
/// **零测试覆盖**——它自己写成什么，守卫就信什么（BUG-22/30 那一类"主张宽于判据"）。
/// 本轮把三形态升级为「一源四态」，顺手把这份承诺钉死：
///   ① 计数稳定（通用 5 + 专项 5，checklist 7 项）；
///   ② cl7-plugin-forms-sync 存在且 gate=hard（插件态漂移必须能打回）；
///   ③ 文案不得残留"三形态/一源三态"（升级只改一处、别处仍说三态=文档假升级）；
///   ④ include_checklist=false 的调用面形状不变（零回归）。

///|
/// 带诊断的断言（本仓库 assert 的 msg 参数跨版本不稳，沿用 run_check_guard_test 的 abort 传话）。
fn ps_must(cond : Bool, msg : String) -> Unit {
  if cond {
    ()
  } else {
    abort(msg)
  }
}

///|
fn ps_str(j : Json, key : String) -> String {
  match jget(j, key) {
    Some(Json::String(s)) => s
    _ => "<缺 String 字段 " + key + ">"
  }
}

///|
fn ps_arr_len(j : Json, key : String) -> Int32 {
  match jget(j, key) {
    Some(Json::Array(arr)) => arr.length()
    _ => -1
  }
}

///|
fn ps_num(j : Json, key : String) -> Double {
  match jget(j, key) {
    Some(Json::Number(n, ..)) => n
    _ => -1.0
  }
}

///|
test "R116：一源四态——规范文案不再自称三形态，且版本号已升档" {
  let j = project_standards("moonbit-mcp", true)
  let v = ps_str(j, "version")
  ps_must(v == "R116", "version 应为 R116，实际 " + v)
  ps_must(
    ps_str(j, "canonical_doc") == "AI-DEVELOPMENT-STANDARD.md",
    "规范必须指向单真源正文 AI-DEVELOPMENT-STANDARD.md（缺指针=机器投影与正文各说一套）",
  )
  let text = j.stringify()
  ps_must(
    !text.contains("三形态"),
    "规范里仍自称「三形态」：升级没改到这一处",
  )
  ps_must(
    !text.contains("一源三态"),
    "通用规则 r2 仍写「一源三态」",
  )
  ps_must(text.contains("一源四态"), "r2 应主张「一源四态」")
  ps_must(text.contains("四态必须对齐"), "f2 应主张四态对齐")
  ps_must(
    text.contains("gen_plugins.py"),
    "f2/r2 的查法必须指向真实生成器",
  )
}

///|
test "R116：checklist 7 项，cl7-plugin-forms-sync 为 hard 门" {
  let j = project_standards("moonbit-mcp", true)
  ps_must(ps_arr_len(j, "general_rules") == 5, "通用规则应恰 5 条")
  ps_must(ps_arr_len(j, "fist_specific_rules") == 5, "FIST 专项应恰 5 条")
  let cl = ps_arr_len(j, "checklist")
  ps_must(cl == 7, "checklist 应升为 7 项，实际 " + cl.to_string())
  let total = ps_num(j, "count_total")
  ps_must(
    total == 10.0,
    "count_total 应为 10（5+5，checklist 不计入），实际 " +
    total.to_string(),
  )
  let mut gate7 = "<无 cl7>"
  let mut ids = ""
  match jget(j, "checklist") {
    Some(Json::Array(arr)) =>
      for item in arr {
        let id = ps_str(item, "id")
        ids = ids + " " + id
        if id == "cl7-plugin-forms-sync" {
          gate7 = ps_str(item, "gate")
        }
      }
    _ => ()
  }
  ps_must(gate7 == "hard", "cl7 必须是 hard 门，实际 " + gate7)
  ps_must(
    ids.contains("cl6-doc-sync"),
    "cl6 不能被删掉（既有验收面）",
  )
  ps_must(ids.contains("cl1-mcp-exists"), "cl1 不能被删掉")
}

///|
test "R116：include_checklist=false 时不多发字段（零回归：既有调用面形状不变）" {
  let j = project_standards("moonbit-mcp", false)
  ps_must(ps_arr_len(j, "general_rules") == 5, "通用规则应仍 5 条")
  let text = j.stringify()
  ps_must(
    !text.contains("cl7-plugin-forms-sync"),
    "关 checklist 却仍下发 cl7：调用面形状变了",
  )
  ps_must(
    !text.contains("\"checklist\""),
    "关 checklist 却仍下发 checklist 字段",
  )
}

///|
fn ps_unwrap_ok(r : Result[Json, String]) -> Json {
  match r {
    Ok(j) => j
    Err(e) => abort("project_standards_result 应成功，实际 Err：" + e)
  }
}

///|
fn ps_unwrap_err(r : Result[Json, String]) -> String {
  match r {
    Ok(j) =>
      abort("project_standards_result 应拒绝，实际 Ok：" + j.stringify())
    Err(e) => e
  }
}

///|
fn ps_key_count(j : Json) -> Int32 {
  match j {
    Object(m) => m.length()
    _ => -1
  }
}

///|
fn ps_rule_at(j : Json, key : String, index : Int32) -> Json {
  match jget(j, key) {
    Some(Json::Array(arr)) =>
      if index >= 0 && index < arr.length() {
        arr[index]
      } else {
        abort("数组下标越界：" + key + "[" + index.to_string() + "]")
      }
    _ => abort("缺少数组字段 " + key)
  }
}

///|
test "T0r5：未传、null、空数组均与旧函数逐字段一致，不出现自定义字段" {
  let old_true = project_standards("moonbit-mcp", true)
  let old_false = project_standards("moonbit-mcp", false)
  let none_true = ps_unwrap_ok(
    project_standards_result("moonbit-mcp", true, None),
  )
  let null_true = ps_unwrap_ok(
    project_standards_result("moonbit-mcp", true, Some(Json::null())),
  )
  let empty_true = ps_unwrap_ok(
    project_standards_result("moonbit-mcp", true, Some(Json::array([]))),
  )
  ps_must(
    none_true.stringify() == old_true.stringify(),
    "未传 extra_rules 时 JSON 必须与旧函数完全一致",
  )
  ps_must(
    null_true.stringify() == old_true.stringify(),
    "extra_rules=null 时 JSON 必须与旧函数完全一致",
  )
  ps_must(
    empty_true.stringify() == old_true.stringify(),
    "extra_rules=[] 时 JSON 必须与旧函数完全一致",
  )
  ps_must(
    ps_key_count(old_true) == 10,
    "checklist=true 旧返回应恰 10 个字段",
  )
  ps_must(
    ps_num(old_true, "count_general") == 5.0 &&
    ps_num(old_true, "count_fist") == 5.0 &&
    ps_num(old_true, "count_total") == 10.0,
    "旧计数必须保持 5/5/10",
  )
  let none_false = ps_unwrap_ok(
    project_standards_result("moonbit-mcp", false, None),
  )
  let empty_false = ps_unwrap_ok(
    project_standards_result("moonbit-mcp", false, Some(Json::array([]))),
  )
  ps_must(
    none_false.stringify() == old_false.stringify() &&
    empty_false.stringify() == old_false.stringify(),
    "include_checklist=false 的旧返回也必须逐字段不变",
  )
  ps_must(
    ps_key_count(old_false) == 9,
    "checklist=false 旧返回应恰 9 个字段",
  )
  ps_must(
    ps_arr_len(old_true, "project_specific_rules") == -1 &&
    ps_num(old_true, "count_custom") == -1.0 &&
    jget(old_true, "custom_rules_note") is None,
    "无自定义规则时不得新增 custom 字段",
  )
}

///|
test "T0r5：字符串与对象规则按缺省值投影，计数为 10+N 且带不执行声明" {
  let extra = Json::array([
    Json::string("提交前运行模块级测试"),
    Json::object({ "body": Json::string("禁止绕过写入门") }),
    Json::object({
      "id": Json::string("owner-release-check"),
      "title": Json::string("发布检查"),
      "body": Json::string("核对发布包校验和"),
      "severity": Json::string("hard"),
      "how_to_check": Json::string("所有者签字 + 校验和一致"),
    }),
    Json::object({
      "body": Json::string("低优先级提醒"),
      "severity": Json::string("low"),
    }),
  ])
  let j = ps_unwrap_ok(
    project_standards_result("moonbit-mcp", true, Some(extra)),
  )
  ps_must(
    ps_arr_len(j, "project_specific_rules") == 4,
    "应返回 4 条自定义规则",
  )
  ps_must(ps_num(j, "count_custom") == 4.0, "count_custom 应为 4")
  ps_must(ps_num(j, "count_total") == 14.0, "count_total 应为 10+4=14")
  ps_must(
    ps_num(j, "count_general") == 5.0 && ps_num(j, "count_fist") == 5.0,
    "自定义规则不得改变内置 general/fist 计数",
  )
  let r1 = ps_rule_at(j, "project_specific_rules", 0)
  ps_must(ps_str(r1, "id") == "custom-1", "字符串规则 id 应为 custom-1")
  ps_must(
    ps_str(r1, "title") == "项目自定义规则",
    "字符串规则 title 缺省值不符",
  )
  ps_must(
    ps_str(r1, "body") == "提交前运行模块级测试",
    "字符串应投影到 body",
  )
  ps_must(ps_str(r1, "severity") == "medium", "severity 缺省应为 medium")
  ps_must(
    ps_str(r1, "how_to_check") == "由项目所有者定义验收方式",
    "how_to_check 缺省值不符",
  )
  let r2 = ps_rule_at(j, "project_specific_rules", 1)
  ps_must(
    ps_str(r2, "id") == "custom-2",
    "仅 body 的对象应使用位置缺省 id",
  )
  ps_must(
    ps_str(r2, "title") == "项目自定义规则",
    "对象 title 缺省值不符",
  )
  ps_must(
    ps_str(r2, "body") == "禁止绕过写入门",
    "对象 body 应原样保留",
  )
  let r3 = ps_rule_at(j, "project_specific_rules", 2)
  ps_must(ps_str(r3, "id") == "owner-release-check", "显式 id 应保留")
  ps_must(ps_str(r3, "title") == "发布检查", "显式 title 应保留")
  ps_must(
    ps_str(r3, "body") == "核对发布包校验和",
    "显式 body 应保留",
  )
  ps_must(ps_str(r3, "severity") == "hard", "显式 severity 应保留")
  ps_must(
    ps_str(r3, "how_to_check") == "所有者签字 + 校验和一致",
    "显式 how_to_check 应保留",
  )
  let r4 = ps_rule_at(j, "project_specific_rules", 3)
  ps_must(
    ps_str(r4, "id") == "custom-4",
    "low 规则应使用位置 id custom-4",
  )
  ps_must(
    ps_str(r4, "severity") == "low",
    "severity=low 应合法并原样保留",
  )
  let note = ps_str(j, "custom_rules_note")
  ps_must(
    note.contains("不自动执行"),
    "custom_rules_note 必须说明不自动执行",
  )
  ps_must(
    note.contains("不修改 AI-DEVELOPMENT-STANDARD.md 真源"),
    "custom_rules_note 必须说明不修改规范真源",
  )
}

///|
test "T0r5：非法 extra_rules 逐项显式 Err，不得静默忽略" {
  let duplicate = Json::array([
    Json::object({ "id": Json::string("same-id"), "body": Json::string("甲") }),
    Json::object({ "id": Json::string("same-id"), "body": Json::string("乙") }),
  ])
  let generated_collision = Json::array([
    Json::object({
      "id": Json::string("custom-2"),
      "body": Json::string("先占位置"),
    }),
    Json::string("再由位置生成 custom-2"),
  ])
  let cases : Array[(String, Json)] = [
    ("空字符串元素", Json::array([Json::string("")])),
    (
      "空白 body",
      Json::array([Json::object({ "body": Json::string("  \n") })]),
    ),
    (
      "缺 body",
      Json::array([Json::object({ "title": Json::string("无正文") })]),
    ),
    (
      "body 非字符串",
      Json::array([Json::object({ "body": Json::number(1.0) })]),
    ),
    (
      "severity 非法",
      Json::array([
        Json::object({
          "body": Json::string("x"),
          "severity": Json::string("critical"),
        }),
      ]),
    ),
    (
      "severity 非字符串",
      Json::array([
        Json::object({
          "body": Json::string("x"),
          "severity": Json::boolean(true),
        }),
      ]),
    ),
    ("重复显式 id", duplicate),
    ("自动 id 与显式 id 冲突", generated_collision),
    (
      "与内置规则 id 冲突",
      Json::array([
        Json::object({
          "id": Json::string("r1-doc-as-impl"),
          "body": Json::string("冒充内置"),
        }),
      ]),
    ),
    (
      "与内置 checklist id 冲突",
      Json::array([
        Json::object({
          "id": Json::string("cl7-plugin-forms-sync"),
          "body": Json::string("冒充 checklist"),
        }),
      ]),
    ),
    (
      "非法 id 字符",
      Json::array([
        Json::object({ "id": Json::string("Bad_ID"), "body": Json::string("x") }),
      ]),
    ),
    (
      "空 id",
      Json::array([
        Json::object({ "id": Json::string(""), "body": Json::string("x") }),
      ]),
    ),
    (
      "title 类型错误",
      Json::array([
        Json::object({ "body": Json::string("x"), "title": Json::array([]) }),
      ]),
    ),
    (
      "how_to_check 类型错误",
      Json::array([
        Json::object({ "body": Json::string("x"), "how_to_check": Json::null() }),
      ]),
    ),
    (
      "未知对象字段",
      Json::array([
        Json::object({
          "body": Json::string("x"),
          "enforced": Json::boolean(true),
        }),
      ]),
    ),
    ("元素为数字", Json::array([Json::number(1.0)])),
    ("元素为 null", Json::array([Json::null()])),
    ("元素为数组", Json::array([Json::array([])])),
    ("extra_rules 顶层非数组", Json::string("not-an-array")),
  ]
  for (name, raw) in cases {
    let err = ps_unwrap_err(
      project_standards_result("moonbit-mcp", true, Some(raw)),
    )
    ps_must(!err.is_empty(), name + "：Err 必须带原因")
  }
}
