///|
/// T0r2：store_open 的路径说明必须区分 default 主库与普通命名空间库。
/// 纯字符串断言：不起 server、不读/写真实数据库，也不修改 FIST_DB_PATH。
test "t0r2_store_open_default_data_dir_uses_injected_main_db_path" {
  let db_path = "E:/probe/main.db"
  let receipt = store_open_default_data_dir(db_path)
  assert_true(receipt.contains(db_path))
  assert_true(receipt.contains("default 主库"))
  assert_true(receipt.contains("FIST_DB_PATH"))
  assert_true(receipt.contains("不是 .fist-mbt/data 下的命名空间库"))
  assert_true(!receipt.contains("./fist-mbt.db（主库；"))
}

///|
test "t0r2_store_open_data_dir_help_distinguishes_ns_and_default" {
  assert_true(
    store_open_data_dir_help.contains("非 default 命名空间库的根目录"),
  )
  assert_true(store_open_data_dir_help.contains("默认 .fist-mbt/data"))
  assert_true(store_open_data_dir_help.contains("default/空 ns 例外"))
  assert_true(
    store_open_data_dir_help.contains("SqliteStore::default_db_path()"),
  )
  assert_true(store_open_data_dir_help.contains("FIST_DB_PATH"))
  assert_true(
    store_open_data_dir_help.contains(
      "非 default 的 data_dir 只接受相对 server 进程 cwd 的相对路径",
    ),
  )
}
