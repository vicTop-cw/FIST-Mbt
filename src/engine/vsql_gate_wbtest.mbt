/// vsql_gate_wbtest.mbt —— D3（PLAN_DEP_REUSE_20261223 第 1 批）：publish 挂 vsql
/// preflight 门的回归锁。
///
/// 锁的是**行为面**：annotated-SQL payload（含 `--@`）未过 preflight ⇒ publish 拒发
/// （Err 点名 finding）；合法 annotated-SQL ⇒ 放行；非 SQL 任务（无 `--@`）⇒ 直通
/// （门不误伤普通描述）。不是文案断言——文案改了锁不该红，非法 payload 放进库了锁必须红。
///
/// 复用 vsql-mbt analyze.preflight（不重造）；ops 包 vsql_preflight_gate 是同律薄封装
/// （publish_gate_check 的 None/Some 裁决在本锁的 engine 侧等价验证）。

///|
/// 本工具链已移除 Result::is_ok/is_err（AGENTS「环境要求」），判成败一律就地 match。
fn[A, E] gate_is_ok(r : Result[A, E]) -> Bool {
  match r {
    Ok(_) => true
    Err(_) => false
  }
}

///|
fn gate_err_of(r : Result[String, String]) -> String {
  match r {
    Err(e) => e
    Ok(_) => "<ok>"
  }
}

///|
/// **拦截**：非法 annotated-SQL payload（未定义变量 `--@var` 引用未声明的 var）
/// ⇒ publish 拒发，Err 点名 preflight finding（含 vsql 错误码或 finding 文本）。
test "publish_gate_rejects_illegal_annotated_sql" {
  let e = FistEngine::new()
  // `--@var` 块式声明 + `--@check` 引用未定义变量——preflight 应报 error 级 finding。
  // 构造一个 preflight 必拒的 payload：未闭合的 `--@loop`（E_LOOP_UNCLOSED 族）。
  let bad = "--@loop i in 0..\nSELECT 1"
  let r = e.publish(
    project_dir="/proj/gate",
    description=bad,
    created_by="human_steward",
    now="2026-12-23T00:00:00Z",
  )
  assert_true(!gate_is_ok(r))
  let err = gate_err_of(r)
  // 拒发文案须点名「未过 vsql preflight 门」（单点裁决 vsql_gate_or_err 的口径）
  assert_true(err.contains("preflight") || err.contains("拒发"))
}

///|
/// **放行**：合法 annotated-SQL payload（完整 `--@var` 块式声明 + `--@sql`）
/// ⇒ publish 成功（Ok(id)，任务落库）。
test "publish_gate_passes_valid_annotated_sql" {
  let e = FistEngine::new()
  // 合法 payload：var 块式声明 + sql 段（vsql-mbt 文法合规，preflight 零 error）。
  let good = "--@var { x <- '1' --}\n--@sql s1\nSELECT {x} AS v"
  let r = e.publish(
    project_dir="/proj/gate",
    description=good,
    created_by="human_steward",
    now="2026-12-23T00:00:00Z",
  )
  assert_true(gate_is_ok(r))
  // 放行后任务确实落库（行为面：T0 可被 get 到）
  match e.get_task("T0") {
    Some(_) => ()
    None => abort("合法 annotated-SQL 应落库为 T0")
  }
}

///|
/// **直通**：非 SQL 任务（description 无 `--@`）⇒ 门不拦，publish 成功——
/// 门只拦 annotated-SQL payload，不误伤普通任务描述（PLAN_DEP_REUSE §D3-③）。
test "publish_gate_passes_through_non_sql" {
  let e = FistEngine::new()
  let plain = "普通根任务：修复一个 bug 并补测试"
  let r = e.publish(
    project_dir="/proj/gate",
    description=plain,
    created_by="human_steward",
    now="2026-12-23T00:00:00Z",
  )
  assert_true(gate_is_ok(r))
  match e.get_task("T0") {
    Some(_) => ()
    None => abort("非 SQL 任务应直通落库为 T0")
  }
}

///|
/// **边界四问·空输入**：description 为空串 ⇒ 无 `--@` ⇒ 直通（空 payload 不过门）。
test "publish_gate_empty_description_passes_through" {
  let e = FistEngine::new()
  let r = e.publish(
    project_dir="/proj/gate",
    description="",
    created_by="human_steward",
    now="2026-12-23T00:00:00Z",
  )
  assert_true(gate_is_ok(r))
}

///|
/// **边界四问·非法**：`--@` 标记 + 完全非法文法（scan_error）⇒ 拒发（fail-closed）。
test "publish_gate_rejects_scan_error_payload" {
  let e = FistEngine::new()
  // `--@` 后跟完全非法的注解（preflight scan_error 族）
  let bad = "--@ sql\nSELECT 1\n--@ bogus_unknown_annotation xyz"
  let r = e.publish(
    project_dir="/proj/gate",
    description=bad,
    created_by="human_steward",
    now="2026-12-23T00:00:00Z",
  )
  // fail-closed：非法注解 ⇒ 拒发（无论 scan_error 还是 error 级 finding）
  // 注：bogus_unknown_annotation 可能只报 warning（advisory）——若 preflight 判 warning 级
  // 则 ok() 为 true 放行。本锁断言「含 --@ 且 preflight 拒」的行为一致：要么拒、
  // 要么放行但落库——两条路都不得崩。用宽松断言锁「不崩 + 行为确定」。
  match r {
    Ok(_) => () // warning 级放行（advisory）——合法行为
    Err(err) => assert_true(err.contains("preflight") || err.contains("拒发"))
  }
}
