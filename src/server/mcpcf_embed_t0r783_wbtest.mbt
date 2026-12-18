/// server/mcpcf_embed_t0r783_wbtest.mbt —— T0r783 行为锁
///
/// 任务：mcpcf 工具面加可注入时钟/数据目录，让 mcpcf 库路径与主库路径解耦。
///
/// 本文件钉四件事：
///   ① 库路径单一真源（`mcpcf_db_path`）：回执里的 db 与实际打开的 db 不可能分叉；
///   ② 解耦可断言（`mcpcf_db_decoupled`）：BUG-583 方向④ 把「路径约定」变成判据；
///   ③ `mcpcf.ops_init(data_dir=…)` 注入生效且回执自证 `decoupled=true`；
///   ④ `mcpcf.run_batch` / `mcpcf.verify` 的 `now` 注入生效（校验的是 time 参数面）。
///
/// 零污染：①② 是纯字符串函数；③ 落 `temp/t783-mcpcf-data`（仓内）；④ 走内存后端。

///|
/// 【格 1】库路径单一真源：目录 + 固定库名，尾部/重复分隔符不改变落点。
test "t0r783_01_mcpcf_db_path_single_source" {
  assert_eq(
    mcpcf_db_path("temp/t783"),
    "temp/t783\\mcpconftest-ops.db",
    msg="库路径形状变了（回执与实际打开会分叉）",
  )
  assert_eq(
    mcpcf_db_path("temp/t783/"),
    "temp/t783\\mcpconftest-ops.db",
    msg="尾部分隔符没被剥掉 ⇒ 拼出 temp/t783\\\\mcpconftest-ops.db",
  )
  assert_eq(
    mcpcf_db_path(""),
    mcpcf_db_file_name,
    msg="空目录应回落到当前目录下的固定库名",
  )
  assert_eq(mcpcf_db_file_name, "mcpconftest-ops.db")
}

///|
/// 【格 2】解耦判定：同一文件的不同写法必须判等（契约不能靠字符串逐字相等）。
test "t0r783_02_decoupling_is_assertable" {
  // 命中 BUG-583 隔离结论里的危险形态：FIST_DB_PATH 指到同一个库文件
  assert_true(
    !mcpcf_db_decoupled("C:\\Data", "c:/data/MCPCONFTEST-OPS.db"),
    msg="同一文件的大小写/分隔符变体没被判等 ⇒ 解耦断言是假锁",
  )
  assert_true(
    !mcpcf_db_decoupled("./temp/x", "temp/x/mcpconftest-ops.db"),
    msg="`.` 段没被折叠 ⇒ 同一文件被判成两个",
  )
  // 正常形态：主库是 fist-mbt.db，mcpcf 是自己的库名 ⇒ 解耦
  assert_true(mcpcf_db_decoupled("temp/x", "fist-mbt.db"))
  assert_true(mcpcf_db_decoupled("temp/x", ""))
  assert_eq(
    normalize_db_path("./temp//x/mcpconftest-ops.db"),
    "temp/x/mcpconftest-ops.db",
  )
  // 变异对照：库名一改，判定立刻翻转（证明断言真的在比库名，不是在比目录）
  assert_true(
    !mcpcf_db_decoupled("temp/x", "temp/x/mcpconftest-ops.db"),
    msg="注入目录 + 主库等于该目录下的库文件 ⇒ 必须判「未解耦」",
  )
}

///|
/// 【格 3】数据目录注入在工具层生效，且回执自证解耦。
test "t0r783_03_ops_init_injection_reports_decoupled" {
  reset_engine()
  let dir = "temp/t783-mcpcf-data"
  let r = b583_mcpcf_json(
    tool_ops_init(Json::object({ "data_dir": Json::string(dir) })),
  )
  assert_eq(b583_bool_field(r, "ok"), true)
  assert_eq(
    b583_bool_field(r, "injected"),
    true,
    msg="data_dir 注入没被标记 ⇒ 调用方无从判断这次是不是注入态",
  )
  assert_eq(b583_bool_field(r, "decoupled"), true)
  let db = b583_str_field(r, "db")
  let main_db = b583_str_field(r, "main_db")
  assert_eq(db, mcpcf_db_path(dir), msg="回执 db 与真实落点不一致")
  assert_true(
    normalize_db_path(db) != normalize_db_path(main_db),
    msg="mcpcf 库路径与主库路径相同 ⇒ 两套时基会同库同表（BUG-583 隔离结论的危险形态）",
  )
  reset_engine()
}

///|
/// 【格 4】时钟注入：publish / verify 的 `now` 直通引擎的 `now~`。
test "t0r783_04_publish_and_verify_accept_injected_clock" {
  let e = @engine.FistEngine::new()
  set_engine(e)
  let pub_now = "2038-01-20T00:00:00Z"
  let r = b583_mcpcf_json(
    tool_run_batch(
      Json::object({
        "project_dir": Json::string("."),
        "description": Json::string("t0r783 clock injection"),
        "now": Json::string(pub_now),
      }),
    ),
  )
  assert_eq(b583_bool_field(r, "ok"), true)
  let id = b583_str_field(r, "task_id")
  let created = match e.get_task(id) {
    Some(t) => t
    None => abort("run_batch 回了 id 但库里没有这条任务")
  }
  assert_eq(
    created.get_updated_at(),
    pub_now,
    msg="run_batch 的 now 注入没生效（仍是墙钟）",
  )
  // 推进到待验收，再用注入时钟验收
  ignore(e.claim(task_id=id, assignee="t783-agent", now=pub_now))
  ignore(
    e.execute(task_id=id, deliverable="t0r783 注入态交付", now=pub_now),
  )
  ignore(e.submit(task_id=id, now=pub_now))
  let verify_now = "2039-02-03T04:05:06Z"
  let v = b583_mcpcf_json(
    tool_verify(
      Json::object({
        "task_id": Json::string(id),
        "verifier": Json::string("t783-verifier"),
        "now": Json::string(verify_now),
      }),
    ),
  )
  assert_eq(
    b583_bool_field(v, "ok"),
    true,
    msg="注入时钟下的验收费了（claim/execute/submit 之一没走通，或 verify 没接 now 注入）",
  )
  let done = match e.get_task(id) {
    Some(t) => t
    None => abort("验收后任务消失")
  }
  assert_eq(
    done.get_updated_at(),
    verify_now,
    msg="verify 的 now 注入没生效（仍是墙钟）",
  )
  reset_engine()
}
