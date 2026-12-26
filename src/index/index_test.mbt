/// index 包冒烟测试：open → 幂等建表 → close 幂等。
/// 库落 temp/（gitignore 兜底），token 跨进程唯一，与 store 夹具同口径。
/// FTS 触发器同步的真验证在白盒测试 index_wbtest.mbt（需触达私有句柄）。

///|
fn idx_unique_db(tag : String) -> String {
  let rand_part = match @env.rand(8) {
    Some(bs) => {
      let mut s = ""
      for i = 0; i < bs.length(); i = i + 1 {
        if i > 0 {
          s = s + "-"
        }
        s = s + bs[i].to_int().to_string()
      }
      s
    }
    None => "noentropy"
  }
  "temp/idx_" + tag + "_" + rand_part + ".db"
}

///|
/// 冒烟：open 成功、schema 幂等（同路径重开成功）、close 幂等。
test "index/open+schema+close" {
  let path = idx_unique_db("smoke")
  let s = match @index.IndexDb::open(path) {
    Some(s) => s
    None => abort("index open failed: " + path)
  }
  // 幂等重开同一路径：schema 全 IF NOT EXISTS，必须成功
  let s2 = match @index.IndexDb::open(path) {
    Some(s2) => s2
    None => abort("index reopen (idempotent schema) failed: " + path)
  }
  s2.close()
  s.close()
  // 二次 close 幂等
  s.close()
}
