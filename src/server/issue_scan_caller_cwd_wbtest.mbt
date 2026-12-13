/// issue_scan_caller_cwd_wbtest.mbt —— BUG-2 修复的白盒锁：
/// issue_scan 的 dir 解析基准必须跟随 FIST_CALLER_CWD（调用方项目 cwd），
/// 不得落在 server 进程 cwd（否则相对 dir 扫描到的是 fist-mbt 自身目录——cwd 错位）。

///|
/// server cwd 下的绝对临时目录（唯一 tag）。
fn iscan_abs_temp(tag : String) -> String {
  bug_abs_path(bug_server_cwd(), "temp/iscan_" + tag)
}

///|
test "iscan_01_caller_cwd_basis" {
  let old = @env.get_env_var("FIST_CALLER_CWD")
  let caller = iscan_abs_temp("01")
  let proj = caller + "/proj/src"
  @fs.create_dir(proj) catch { _ => () }
  let src_file = proj + "/victim.mbt"
  @fs.remove_file(src_file) catch { _ => () }
  // 高危规则命中样本（无保护整除）
  @fs.write_file(
    src_file,
    b"pub fn f(a : Int, b : Int) -> Int {\n  a / b\n}\n",
  ) catch { _ => () }

  // 模拟 MCP 宿主注入 caller cwd
  @env.set_env_var("FIST_CALLER_CWD", caller)
  let r = issue_scan("proj/src", "", 50)
  match old {
    None => @env.unset_env_var("FIST_CALLER_CWD")
    Some(v) => @env.set_env_var("FIST_CALLER_CWD", v)
  }

  match r {
    Ok(j) => {
      let s = j.stringify()
      // cwd 基准锁定：victim.mbt 只存在于 caller cwd 下，
      // scanned_files=1 即证明 dir 相对 caller cwd 解析（server cwd 下无此文件）。
      // 规则命中与否属 issue_scan 规则面，不属本锁。
      if !s.contains("\"scanned_files\":1") {
        abort("BUG-2 caller cwd basis broken: " + s)
      }
    }
    Err(e) => {
      abort("issue_scan failed: " + e)
    }
  }
  // 清理
  @fs.remove_file(src_file) catch { _ => () }
}
