// tool_cov_agent_service_test.mbt —— Agent 服务工具族（P0 定案 §1.2/§3.2/§3.3）覆盖
//
// 覆盖工具：agent_service_register / agent_service_start / agent_service_stop /
//           agent_service_status / agent_service_list / agent_service_revoke
// 验收判据：scripts/check_tool_coverage.py 的 A 外壳面（工具名出现在测试里）。
//
// ## 接线面（诚实声明，判例-29/30）
//
// 这 6 个工具的 handler 是 `src/server/server.mbt` 里 `instrumented_tool(...)` 的
// **匿名闭包**，包外取不到句柄（`build_server` 非 pub），所以本文件锁两层：
//
//   ① 注册面（源码文本断言）：工具名必须真的注册在 `instrumented_tool(` 里，
//      且 stop/status/revoke 的 schema `required` 真列了 `service_id`（不是只在
//      描述里写「必填」——那正是 check_tool_required_sync 抓的漏写形状）。
//   ② 行为面（引擎层）：handler 体内联的状态机守卫全部落到
//      @engine.FistEngine 的 agent_service_* 上（upsert / patch_session /
//      session_active / touch_heartbeat / get / list / delete），逐格断言迁移与回执字段。
//
// ⇒ 变异对照的有效面：删掉任一 `instrumented_tool(..., "agent_service_x", ...)` 注册、
// 或把 required 里的 service_id 摘掉、或改坏引擎状态机，本文件必红；
// **闭包体内漏传一个具名实参**抓不到 —— 匿名闭包不可注入的结构性残差，按 lane C 的先例
// 如实上报，不用「工具名只出现在注释里」的假绿掩盖（判例-30）。

///|
/// 独立 SQLite 引擎（内存后端对 agent_service_* 一律返回 Err，必须落临时库）。
fn asvc_engine(tag : String) -> @engine.FistEngine {
  let db = "temp/asvc_tool_cov_" + tag + ".db"
  match @engine.FistEngine::open_sqlite(db) {
    None => abort("open_sqlite 失败：" + db)
    Some(e) => e
  }
}

///|
/// 注册一行静态登记（register 工具的落库形状；status 恒为 registered）。
fn asvc_register(e : @engine.FistEngine, sid : String) -> Unit {
  match
    e.agent_service_upsert(
      service_id=sid,
      owner_agent="marvis",
      capabilities="\"编排\"",
      transport="mcp",
      exposure="local",
      status="registered",
      created_at="2026-12-17T10:00:00Z",
      updated_at="2026-12-17T10:00:00Z",
    ) {
    Ok(_) => ()
    Err(msg) => abort("register 落库失败：" + msg)
  }
}

///|
/// ① 注册面：6 个工具名真注册 + stop/status/revoke 的 required 真列 service_id。
/// 变异点全在 server.mbt 的**代码行**（`instrumented_tool(` 的 name 行与 schema 行），
/// 不在注释里 —— 本文件与 server.mbt 注释都不含这些完整调用串。
test "agent_service 工具面：6 个注册在册 + required 硬门真有 service_id" {
  let src = @fs.read_file_to_string("src/server/server.mbt", encoding="utf8") catch {
    _ => abort("读 src/server/server.mbt 失败：注册面没跑到被测面")
  }
  for
    name in [
      "agent_service_register", "agent_service_start", "agent_service_stop", "agent_service_status",
      "agent_service_list", "agent_service_revoke",
    ] {
    if !src.contains("\"" + name + "\",") {
      fail(
        "工具未注册（instrumented_tool 的 name 行缺失）：" + name,
      )
    }
  }
  // register 的 name 校验与 ns 同口径（[A-Za-z0-9_-]），接线必须是 safe_ns 真调用
  assert_true(src.contains("@store.MultiStore::safe_ns(name)"))
  // stop / status / revoke 的 required 数组必须真列 service_id（>=3 处）
  let required_hits = src.split("[\"service_id\"],").to_array().length()
  if required_hits < 3 {
    fail(
      "required 里的 service_id 少列（实际 \{required_hits} 处，期望 >=3）：客户端拦不住空参",
    )
  }
}

///|
/// ② 行为面 register → start → stop → revoke 全生命周期 + status/list 回执形状。
/// 说明：register 落库后 status 只能是 registered（静态登记，不拉起进程）；
/// running 只由 start（patch_session）进入、只由 stop 终止（§3.3 唯一中断途径）。
test "agent_service 行为面：register→start→stop→revoke 状态机与回执字段" {
  let e = asvc_engine("lifecycle")
  asvc_register(e, "svc-asvc-cov")
  // status：registered（register 不是拉起）
  let reg = match e.agent_service_get("svc-asvc-cov") {
    Some(r) => r
    None =>
      abort("register 后读不到注册行（status 面没东西可查）")
  }
  assert_eq(reg.status, "registered")
  assert_eq(reg.owner_agent, "marvis")
  assert_eq(reg.transport, "mcp")
  assert_eq(reg.exposure, "local")
  assert_eq(reg.capabilities, "\"编排\"")
  // list：全量注册表里能查到这一行
  let all = e.agent_service_list()
  let mut seen = false
  for rec in all {
    if rec.service_id == "svc-asvc-cov" {
      seen = true
    }
  }
  assert_true(seen)
  // start：running + 会话三件套（listen_addr / token / pid）
  assert_true(
    e.agent_service_patch_session(
      service_id="svc-asvc-cov",
      status="running",
      listen_addr="127.0.0.1:18641",
      token="sess-asvc-token",
      pid=5150,
      last_heartbeat="2026-12-17T10:01:00Z",
      updated_at="2026-12-17T10:01:00Z",
    )
    is Ok(_),
  )
  let run = match e.agent_service_get("svc-asvc-cov") {
    Some(r) => r
    None => abort("start 后读不到注册行")
  }
  assert_eq(run.status, "running")
  assert_eq(run.session_listen_addr, "127.0.0.1:18641")
  assert_eq(run.session_token, "sess-asvc-token")
  assert_eq(run.session_pid, 5150)
  // stop：stopped 保留注册行（可再 start），会话态清空（token 失效）
  assert_true(
    e.agent_service_patch_session(
      service_id="svc-asvc-cov",
      status="stopped",
      listen_addr="",
      token="",
      pid=0,
      last_heartbeat="",
      updated_at="2026-12-17T10:02:00Z",
    )
    is Ok(_),
  )
  let stopped = match e.agent_service_get("svc-asvc-cov") {
    Some(r) => r
    None => abort("stop 后注册行不该被删（revoke 才干这事）")
  }
  assert_eq(stopped.status, "stopped")
  assert_eq(stopped.session_token, "")
  assert_eq(stopped.session_pid, 0)
  // revoke：删注册行
  assert_true(e.agent_service_delete("svc-asvc-cov") is Ok(_))
  assert_true(e.agent_service_get("svc-asvc-cov") is None)
}

///|
/// ② 守卫面 BUG-658：register 的静态覆盖（全列 REPLACE upsert）会擦掉运行会话，
/// 所以 handler 覆盖前先查 `agent_service_session_active`。本格锁判定语义：
/// 只认 running/draining，registered/stopped 必须放行（否则合法重新登记被误拒）。
test "agent_service 行为面：BUG-658 会话活跃判定只认 running/draining" {
  let e = asvc_engine("bug658")
  asvc_register(e, "svc-guard")
  // 静态登记态：必须放行（register 幂等面）
  assert_true(!e.agent_service_session_active("svc-guard"))
  // running：拦
  assert_true(
    e.agent_service_patch_session(
      service_id="svc-guard",
      status="running",
      listen_addr="127.0.0.1:18642",
      token="t1",
      pid=1,
      last_heartbeat="h1",
      updated_at="2026-12-17T10:03:00Z",
    )
    is Ok(_),
  )
  assert_true(e.agent_service_session_active("svc-guard"))
  // draining（stop 第一跳）：仍算活跃，覆盖必须继续被拦
  assert_true(
    e.agent_service_patch_session(
      service_id="svc-guard",
      status="draining",
      listen_addr="127.0.0.1:18642",
      token="t1",
      pid=1,
      last_heartbeat="h1",
      updated_at="2026-12-17T10:03:30Z",
    )
    is Ok(_),
  )
  assert_true(e.agent_service_session_active("svc-guard"))
  // stopped：放行（可重新登记/重新 start）
  assert_true(
    e.agent_service_patch_session(
      service_id="svc-guard",
      status="stopped",
      listen_addr="",
      token="",
      pid=0,
      last_heartbeat="",
      updated_at="2026-12-17T10:04:00Z",
    )
    is Ok(_),
  )
  assert_true(!e.agent_service_session_active("svc-guard"))
}
