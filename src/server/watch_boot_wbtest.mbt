/// watch_boot_wbtest.mbt —— serve 启动索引探测的白盒锁（BACKLOG P2 接线）。
///
/// 判例-29：`ancestor_dirs` 是纯函数（祖先序列含自身含根、空段过滤），
/// 机制格在此直接断言；`index_boot_note` 的 env/FS 依赖面走运行时观测（e2e）。

///|
test "watch_boot: ancestor_dirs 含自身含根、空段过滤" {
  let a = ancestor_dirs("/a/b/c")
  assert_eq(a.length(), 4)
  assert_eq(a[0], "/a/b/c")
  assert_eq(a[1], "/a/b")
  assert_eq(a[2], "/a")
  assert_eq(a[3], "/")
}

///|
test "watch_boot: ancestor_dirs 反斜杠与尾斜杠形态" {
  let a = ancestor_dirs("E:/ws/proj/")
  // 尾斜杠归一后不应产生空尾段；3 段 + 通用根 "/" = 4 格（Windows 盘根后追加 "/" 无害）
  for s in a {
    if s.length() > 1 {
      assert_true(!s.has_suffix("/"))
    }
  }
  assert_eq(a.length(), 4)
  assert_eq(a[0], "E:/ws/proj")
  assert_eq(a[1], "E:/ws")
  assert_eq(a[2], "E:")
  assert_eq(a[3], "/")
}

///|
test "watch_boot: 根路径自身只产出根一格" {
  let a = ancestor_dirs("/")
  assert_eq(a.length(), 1)
  assert_eq(a[0], "/")
}
