///|
/// omega/gate.mbt — Ω-gate 跑批验证：对 spec 的测试对批量执行断言。
///（移植自 FIST(Python) omega/gate.py。MoonBit 无内置正则，“regex”断言降级为
///  contains/前后缀 匹配，其余 7 种断言原样支持。）
///
/// evaluator 约定：evaluator(input) -> Result[Json, String]
///   Ok(value)  表示执行成功，value 为结果；
///   Err(msg)   表示执行失败，msg 为错误信息（用于 error 路径匹配）。
///
/// expected 断言对象（normal 用例）支持：
///   {"$assert":"approx",  "value":3.14, "epsilon":0.01}  数值容差
///   {"$assert":"regex",   "pattern":"^OK"}               正则降级：contains/前后缀
///   {"$assert":"subset",  "value":[...]}                 实际包含给定集合
///   {"$assert":"superset","value":[...]}                 实际被给定集合包含
///   {"$assert":"type",    "value":"int"}                 类型检查
///   {"$assert":"exists",  "key":"..."}                   key/成员/子串 存在
///   {"$assert":"range",   "min":0, "max":10}             范围检查
///   {"$assert":"eq",      "value":X}                     精确相等
///   {"$assert":"custom",  "rules":[{op,field?,value},..]} 用户自定义不变量集（合取）
/// 另支持 "field" 键：先提取 actual[field] 再断言。
/// 未含 "$assert" 的 expected 保持精确相等语义（向后兼容）。
fn json_or(v : Json?, default : Json) -> Json {
  match v {
    Some(j) => j
    None => default
  }
}

///|
fn text_of(v : Json) -> String {
  match v {
    String(s) => s
    _ => v.stringify()
  }
}

///|
/// 正则降级匹配：pattern 语义采用简化规则
/// - 以 ^ 开头、$ 结尾（长度>2）→ 精确相等（剥掉锚点）
/// - 以 ^ 开头（长度>1）→ 前缀匹配
/// - 以 $ 结尾（长度>1）→ 后缀匹配
/// - 否则 → 包含匹配（对应 Python re.search 的“存在即匹配”）
pub fn regex_lite(actual : String, pattern : String) -> Bool {
  if pattern.has_prefix("^") && pattern.has_suffix("$") && pattern.length() > 2 {
    return actual == pattern[1:pattern.length() - 1].to_owned()
  }
  if pattern.has_prefix("^") && pattern.length() > 1 {
    return actual.has_prefix(pattern[1:pattern.length()].to_owned())
  }
  if pattern.has_suffix("$") && pattern.length() > 1 {
    return actual.has_suffix(pattern[0:pattern.length() - 1].to_owned())
  }
  actual.contains(pattern)
}

///|
fn as_number(v : Json) -> Double? {
  match v {
    Number(n, ..) => Some(n)
    _ => None
  }
}

///|
/// 类型名映射（兼容 Python 版命名）
fn type_names(v : Json) -> Array[String] {
  match v {
    True => ["bool"]
    False => ["bool"]
    Number(_, ..) => ["number", "int", "float"]
    String(_) => ["string", "str"]
    Array(_) => ["array", "list"]
    Object(_) => ["object", "dict"]
    Null => ["null", "none"]
  }
}

///|
fn to_elem_set(v : Json) -> Set[String] {
  let s : Set[String] = Set([])
  match v {
    Array(a) =>
      for x in a {
        s.insert(canonical_json(x))
      }
    String(str) =>
      for ch in str {
        s.add(ch.to_string())
      }
    _ => ()
  }
  s
}

///|
/// 按断言类型检查，返回 (passed, detail)。
fn check_assert(actual : Json, expected : Json) -> (Bool, String) {
  let kind = match jget(expected, "$assert") {
    Some(String(s)) => s
    _ => return (false, "未知断言类型")
  }
  match kind {
    "approx" => {
      let target_n = as_number(json_or(jget(expected, "value"), Json::null()))
      let actual_n = as_number(actual)
      let eps = match jget(expected, "epsilon") {
        Some(v) =>
          match as_number(v) {
            Some(e) => e
            None => 0.000000001
          }
        None => 0.000000001
      }
      match (target_n, actual_n) {
        (Some(t), Some(a)) => {
          let diff = if a >= t { a - t } else { t - a }
          let ok = diff <= eps
          (ok, "approx: |\{a} - \{t}| = \{diff} <= \{eps} -> \{ok}")
        }
        _ => (false, "approx: 实际或目标无法转数值")
      }
    }
    "regex" => {
      let pattern = match jget(expected, "pattern") {
        Some(String(s)) => s
        _ => ""
      }
      let ok = regex_lite(actual.stringify(), pattern)
      (ok, "regex_lite: '\{actual.stringify()}' 匹配 '\{pattern}' -> \{ok}")
    }
    "subset" => {
      // expected ⊆ actual
      let exp = to_elem_set(json_or(jget(expected, "value"), Json::null()))
      let act = to_elem_set(actual)
      let missing : Array[String] = []
      exp.each(fn(e) { if !act.contains(e) { missing.push(e) } })
      let ok = missing.length() == 0
      (ok, "subset: 缺少 [\{missing.join(", ")}] -> \{ok}")
    }
    "superset" => {
      // actual ⊆ expected
      let exp = to_elem_set(json_or(jget(expected, "value"), Json::null()))
      let act = to_elem_set(actual)
      let extra : Array[String] = []
      act.each(fn(a) { if !exp.contains(a) { extra.push(a) } })
      let ok = extra.length() == 0
      (ok, "superset: 多余 [\{extra.join(", ")}] -> \{ok}")
    }
    "type" => {
      let want = match jget(expected, "value") {
        Some(String(s)) => s
        _ =>
          match jget(expected, "name") {
            Some(String(s)) => s
            _ => ""
          }
      }
      let names = type_names(actual)
      let ok = names.contains(want.to_lower())
      (
        ok,
        "type: 实际 '\{actual.stringify()}' 是 [\{names.join(", ")}], 期望 \{want} -> \{ok}",
      )
    }
    "exists" => {
      let key = match jget(expected, "key") {
        Some(v) => text_of(v)
        None =>
          match jget(expected, "value") {
            Some(v) => text_of(v)
            None => ""
          }
      }
      let ok = exists_check(actual, key)
      (ok, "exists: key '\{key}' 存在于 '\{actual.stringify()}' -> \{ok}")
    }
    "range" => {
      let actual_n = as_number(actual)
      let lo = match jget(expected, "min") {
        Some(v) => as_number(v)
        None => None
      }
      let hi = match jget(expected, "max") {
        Some(v) => as_number(v)
        None => None
      }
      match actual_n {
        Some(v) => {
          let mut ok = true
          let detail : Array[String] = []
          match lo {
            Some(l) => {
              ok = ok && v >= l
              detail.push("\{v} >= \{l}")
            }
            None => ()
          }
          match hi {
            Some(h) => {
              ok = ok && v <= h
              detail.push("\{v} <= \{h}")
            }
            None => ()
          }
          (ok, "range: \{detail.join(" 且 ")} -> \{ok}")
        }
        _ => (false, "range: 实际无法转数值")
      }
    }
    "eq" => {
      let target = json_or(jget(expected, "value"), Json::null())
      let ok = canonical_json(actual) == canonical_json(target)
      (ok, "eq: '\{actual.stringify()}' == '\{target.stringify()}' -> \{ok}")
    }
    "custom" => {
      // 用户自定义不变量集：rules 数组，每条 {op, field?, value} 声明式约束。
      // 全部规则通过才算通过（合取语义），逐条短路返回第一条失败详情。
      let rules = match jget(expected, "rules") {
        Some(Array(a)) => a
        _ => return (false, "custom: rules 字段缺失或非数组")
      }
      if rules.length() == 0 {
        return (false, "custom: rules 为空数组")
      }
      let details : Array[String] = []
      let mut all_ok = true
      for rule in rules {
        if !all_ok {
          break
        }
        let (ok, detail) = check_custom_rule(actual, rule)
        if !ok {
          all_ok = false
        }
        details.push(detail)
      }
      (all_ok, "custom: \{details.join("; ")} -> \{all_ok}")
    }
    _ => (false, "未知断言类型 \{kind}")
  }
}

///|
/// 单条自定义不变量规则检查。规则形如：
///   {"op":"eq","field":"score","value":90}
///   {"op":"gte","field":"score","value":0}
///   {"op":"contains","field":"msg","value":"OK"}
///   {"op":"regex","field":"name","value":"^test"}
///   {"op":"type","field":"x","value":"int"}
///   {"op":"exists","field":"key"}
/// 不传 field 则对 actual 整体应用 op。
fn check_custom_rule(actual : Json, rule : Json) -> (Bool, String) {
  let op = match jget(rule, "op") {
    Some(String(s)) => s
    _ => return (false, "规则缺 op 字段")
  }
  // 可选 field 提取
  let target = match jget(rule, "field") {
    Some(String(f)) =>
      match jget(actual, f) {
        Some(v) => v
        None => return (false, "字段缺失: '\{f}'")
      }
    _ => actual
  }
  let value = json_or(jget(rule, "value"), Json::null())
  match op {
    "eq" => {
      let ok = canonical_json(target) == canonical_json(value)
      (ok, "eq '\{target.stringify()}' == '\{value.stringify()}' -> \{ok}")
    }
    "neq" => {
      let ok = canonical_json(target) != canonical_json(value)
      (ok, "neq '\{target.stringify()}' != '\{value.stringify()}' -> \{ok}")
    }
    "gt" | "gte" | "lt" | "lte" =>
      match (as_number(target), as_number(value)) {
        (Some(t), Some(v)) => {
          let ok = match op {
            "gt" => t > v
            "gte" => t >= v
            "lt" => t < v
            _ => t <= v
          }
          (ok, "\{op} \{t} vs \{v} -> \{ok}")
        }
        _ => (false, "\{op}: 无法转数值")
      }
    "contains" => {
      let sub = text_of(value)
      let ok = text_of(target).contains(sub)
      (ok, "contains '\{sub}' in '\{text_of(target)}' -> \{ok}")
    }
    "regex" => {
      let pat = text_of(value)
      let ok = regex_lite(text_of(target), pat)
      (ok, "regex '\{pat}' on '\{text_of(target)}' -> \{ok}")
    }
    "type" => {
      let want = text_of(value).to_lower()
      let ok = type_names(target).contains(want)
      (ok, "type '\{text_of(target)}' is \{want} -> \{ok}")
    }
    "exists" => {
      let key = text_of(value)
      let ok = exists_check(target, key)
      (ok, "exists '\{key}' -> \{ok}")
    }
    _ => (false, "未知自定义 op: \{op}")
  }
}

///|
fn exists_check(actual : Json, key : String) -> Bool {
  match actual {
    Object(m) => m.contains(key)
    Array(a) =>
      a.any(fn(x) { canonical_json(x) == canonical_json(Json::string(key)) })
    String(s) => s.contains(key)
    _ =>
      match actual {
        Null => false
        _ => true
      }
  }
}

///|
/// 检查实际结果是否符合期望（支持 $assert 断言对象，否则精确相等）。
pub fn check_expected(actual : Json, expected : Json) -> (Bool, String) {
  match expected {
    Object(m) if m.contains("$assert") => {
      let field = jget(expected, "field")
      match field {
        Some(String(f)) => {
          let sub = jget(actual, f)
          match sub {
            Some(v) => {
              let (ok, detail) = check_assert(v, expected)
              (ok, "[field=\{f}] \{detail}")
            }
            None =>
              (
                false,
                "断言字段缺失: '\{f}'（实际 \{actual.stringify()}）",
              )
          }
        }
        _ => check_assert(actual, expected)
      }
    }
    _ => {
      let ok = canonical_json(actual) == canonical_json(expected)
      (
        ok,
        "精确相等: '\{actual.stringify()}' == '\{expected.stringify()}' -> \{ok}",
      )
    }
  }
}

///|
/// 对 spec 的每个测试对跑批，返回结果 JSON 数组。
/// 每个结果: {"index", "type": "normal"/"error", "passed", "detail"}
pub fn run_tests(
  spec : Json,
  evaluator : (Json) -> Result[Json, String],
) -> Array[Json] {
  let expanded = expand_parameters(spec)
  let tests = match jget(expanded, "tests") {
    Some(Array(a)) => a
    _ => return []
  }
  let results : Array[Json] = []
  for i in 0..<tests.length() {
    let t = tests[i]
    let input = json_or(jget(t, "input"), Json::null())
    let (ok, value) = match evaluator(input) {
      Ok(v) => (true, v)
      Err(e) => (false, Json::string(e))
    }
    match jget(t, "error") {
      Some(String(expected_err)) => {
        let value_str = text_of(value)
        let passed = !ok && value_str.contains(expected_err)
        results.push(
          Json::object({
            "index": Json::number(i.to_double()),
            "type": Json::string("error"),
            "passed": jbool(passed),
            "detail": Json::string(
              "期望错误 '\{expected_err}'，实际: \{value_str}",
            ),
          }),
        )
      }
      _ => {
        let exp = json_or(jget(t, "expected"), Json::null())
        if !ok {
          // evaluator 出错（无匹配 error 字段）→ 直接失败，不把错误字符串当正常值走 check_expected
          results.push(
            Json::object({
              "index": Json::number(i.to_double()),
              "type": Json::string("error_unexpected"),
              "passed": jbool(false),
              "detail": Json::string(
                "求值器异常（未匹配期望错误标记）: \{value.stringify()}",
              ),
            }),
          )
        } else {
          let (passed, detail) = check_expected(value, exp)
          results.push(
            Json::object({
              "index": Json::number(i.to_double()),
              "type": Json::string("normal"),
              "passed": jbool(passed),
              "detail": Json::string(
                "期望 \{exp.stringify()}，实际: \{value.stringify()}；\{detail}",
              ),
            }),
          )
        }
      }
    }
  }
  results
}

///|
/// 汇总跑批结果：{"total", "passed", "accuracy"}
pub fn summarize(results : Array[Json]) -> Json {
  let mut passed : Int32 = 0
  for r in results {
    match jget(r, "passed") {
      Some(True) => passed = passed + 1
      _ => ()
    }
  }
  let total = results.length()
  let acc = if total > 0 {
    passed.to_double() / total.to_double() * 100.0
  } else {
    0.0
  }
  Json::object({
    "total": Json::number(total.to_double()),
    "passed": Json::number(passed.to_double()),
    "accuracy": Json::number(acc),
  })
}
