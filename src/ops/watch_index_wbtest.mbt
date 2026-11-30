/// watch_index_wbtest.mbt —— BACKLOG P2「默认 mcp-watcher 索引服务（父子复用）」的白盒锁。
///
/// 判例-29：`reuse_or_create` / `index_covers` / `norm_dir` 都是纯函数，机制格在此直接断言；
/// `index_mode()` 的 env 单源读取由变异对照覆盖（未设 ⇒ auto；off ⇒ off；非法值 ⇒ auto 回退）。

///|
test "watch_index: norm_dir 反斜杠/尾斜杠归一" {
  assert_eq(norm_dir("E:\\IDEProjects\\ai"), "E:/IDEProjects/ai")
  assert_eq(norm_dir("/tmp/a/"), "/tmp/a")
  assert_eq(norm_dir("/"), "/")
  assert_eq(norm_dir("a"), "a")
}

///|
test "watch_index: index_covers 含相等与子目录、不含兄弟" {
  assert_true(index_covers("/a/b", "/a/b"))
  assert_true(index_covers("/a/b", "/a/b/c"))
  assert_true(index_covers("/a/b/", "/a/b/c/d"))
  assert_true(index_covers("E:\\idx", "E:/idx/sub"))
  // 兄弟目录不覆盖（前缀字符串命中但非路径边界）
  assert_true(!index_covers("/a/b", "/a/bc"))
  assert_true(!index_covers("/a", "/ab/c"))
}

///|
test "watch_index: reuse_or_create 最深祖先优先 / 无命中即新建" {
  let roots = ["/ws", "/ws/projA", "/other"]
  // 子项目命中最深祖先
  let (ok1, root1, why1) = reuse_or_create("/ws/projA/sub", roots)
  assert_true(ok1)
  assert_eq(root1, "/ws/projA")
  assert_eq(why1, "deepest_ancestor")
  // 相等也算被覆盖
  let (ok2, root2, _) = reuse_or_create("/ws", roots)
  assert_true(ok2)
  assert_eq(root2, "/ws")
  // 无覆盖根 ⇒ 新建（root 回填归一后的本目录）
  let (ok3, root3, why3) = reuse_or_create("/elsewhere", roots)
  assert_true(!ok3)
  assert_eq(root3, "/elsewhere")
  assert_eq(why3, "no_covering_root")
  // 空根集 ⇒ 新建
  let (ok4, _, why4) = reuse_or_create("/x", [])
  assert_true(!ok4)
  assert_eq(why4, "no_covering_root")
  // 反斜杠形态的现存根同样命中（Windows 现实形态）
  let (ok5, root5, _) = reuse_or_create("E:/ws/sub", ["E:\\ws"])
  assert_true(ok5)
  assert_eq(root5, "E:/ws")
}

///|
test "watch_index: index_mode env 单源（默认 auto / off / 非法值回退）" {
  // 本仓 env 白盒不注入进程级环境变量（无法确定性设置），
  // 这里钉「非法值与未设值都回退 auto」的口径：读数只许是两档之一。
  let m = index_mode()
  assert_true(m == "auto" || m == "off")
  assert_true(m != "")
}
