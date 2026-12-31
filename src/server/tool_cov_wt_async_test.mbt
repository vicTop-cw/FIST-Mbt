/// tool_cov_wt_async_test.mbt —— BUG-455「外壳零覆盖」清零轮 · worktree 异步实现行为锁。
///
/// 覆盖工具：`wt_dispatch` / `wt_collect`
/// （`scripts/check_tool_coverage.py` 实跑点名的 2 个，均为 `impl=unmapped`。）
///
/// ## 为什么这两个要单独一个 async 测试文件
///
/// 两个工具的 handler 都是 `async fn`，调的实现是 `wt_dispatch_impl` /
/// `wt_collect_impl`（同为 `pub async fn`）；同步 test 无法 await future
/// （沿用本仓既有做法：laya_auto / model_router_ops 等 async 面另起 `async test`）。
/// 纯判定面已由 `wt_tools_wbtest.mbt` W1-W8 锁过（状态机/账/porcelain），
/// 本文件**不重复**那一层，只补「async 实现的可触达分支」。
///
/// ## 平台诚实边界（本格为何允许读不到 git）
///
/// `wt_git` 底层是 `run_check_external`：js 目标走 node spawn 真起 git，
/// **native 目标直接返回 `Err`**（`run_check_native.mbt` 空壳）⇒ 同一格在
/// native 下必然读不到、拿不到合并结论。故本文件**不依赖真实 git 成功路径**，
/// 三格各自只断言「不依赖 git 也能成立」的那部分：
/// - V1/V2 前置校验（非法 task/executor、拼后超长）—— 不碰 IO；
/// - V3 无账 ⇒ `Err` 且文案点名「先 wt_dispatch」—— 在 git 之前就返回。
/// 真起 git 的合并/回收主路径由 MCP 冒烟面覆盖（见报告缺口）。
///
/// 本文件**刻意不含** `check_two_faces.py` F1 的等价声称词配 `X::f` 参照名。

///|
/// 造一份派发账（写 `project_dir/.fist-mbt/data/wt-<task>.json`）。
///
/// 复用 `wt_entry_json`（仓内「写盘前的唯一构造点」，字段名与 Python 面一致）
/// 而不是手搓 JSON —— 手搓就是第二份实现，将来字段漂移两处对不上。
/// `created_at` 收 Int32 秒（同 `wt_entry_json` 契约）。
fn tw_manifest(
  project_dir : String,
  wt_task : String,
  path : String,
  branch : String,
) -> Bool {
  let j = @server.wt_entry_json(
    wt_task, path, branch, "HEAD", "sha_base", "sha_created", 1763596800, 120,
  )
  let dir = project_dir + "/.fist-mbt/data"
  @fs.create_dir(dir) catch {
    _ => ()
  }
  let ok : Unit? = Some(
    @fs.write_string_to_file(dir + "/wt-" + wt_task + ".json", j.stringify()),
  ) catch {
    _ => None
  }
  ok is Some(_)
}
