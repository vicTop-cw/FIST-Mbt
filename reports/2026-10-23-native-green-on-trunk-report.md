# native 后端全绿落定报告：main 干线 1413/1413（2026-10-23）

## 结果摘要

**本仓 native 后端首次在真干线（`main`，commit `1372e946`）上跑出全绿：`Total tests: 1413, passed: 1413, failed: 0`。**

这一格此前一直是「红/沉默」的：从 2026-10-01 的 `572/572`（当时测试面小、且依赖侧缺陷被本地残留掩盖）
到 2026-10-22 的「测试二进制被信号打死」，native 从未在当前测试规模上完整通过过。

三次修复构成完整链路（按依赖顺序）：

| # | 缺陷 | 修法 | 交付 |
|---|---|---|---|
| 1 | native heap gate 探针钉 `mizchi/sqlite`，换后端后**依赖解析失败**（判据自坏，native 覆盖面被失效的门挡住） | 探针改指现役 `daqing/sqlite`（API 同形，`SqlValue::Int` 收 `Int32`） | 已并入 main（`803293c2`） |
| 2 | `daqing` stub 把 `sqlite3*` / `sqlite3_stmt*` **裸指针当 MoonBit GC 对象**回传；`finalize` 后运行时二次 drop ⇒ use-after-free（游走式 SIGSEGV/SIGABRT，探针 1/40） | `patches/sqlite-bug133/stub-daqing.c`：`moonbit_make_external_object` 包装 + 入参取 payload；`reapply.sh` 升级为双后端 | 已并入 main（`2531e6ad`） |
| 3 | 三个 rhop 白盒用例用 `@rhop.rhop_send` 造夹具，而该函数在 native 是「只 println 不落盘」的占位实现 ⇒ 稳定假红 `0 != 1` | 夹具改走与 js 实现逐句同构的纯函数 + `@fs` 直写（`rn_send`） | 已并入 main（`b5fccd3a`） |

## 证据

```
# WSL2 Linux（moon 0.1.20261021 + 系统 sqlite3 + valgrind 3.18.1），worktree 由 main 切出
$ bash patches/sqlite-bug133/reapply.sh --force
已覆写 .mooncakes/daqing/sqlite/stub.c（sqlite FFI 修复，后端 daqing）
$ moon test --target native -j 1
Total tests: 1413, passed: 1413, failed: 0.
```

配套读数（同一链路，逐层取证）：

- **valgrind**（探针，打补丁前/后）：`ERROR SUMMARY: 1800 errors` → **`0 errors from 0 contexts`**
- **探针 40 抽**（未打补丁）：`TALLY {'sigabort': 1, 'ok': 39}` ⇒ 命中率 ≈2.5%，
  解释了 CI `--runs 12` 的 74% 漏检率（「门绿」只等于「这一抽没中」）
- **rhop 四例**：native 4/4、js 4/4

## 操作纪律（复现时必守）

1. **打补丁必须在依赖解包之后**：`moon update` 只刷新注册表索引，`.mooncakes` 是惰性解包
   ⇒ 先跑一次 `moon build --target native`（或 `moon check --target native`）触发解包，再 `reapply.sh --force`。
   本轮第一次尝试就是漏了这一步，`reapply` 报「尚未解包」，随后测试如实崩在 UAF。
2. **不要在 WSL 里跑 `moon fmt`**：WSL moon 是 0.1.20261021，仓内钉版 0.1.20261016，属不同 fmt 世代，
   跑一次会重排 333 个文件（实测）；格式门以 CI（Linux nightly）与 `scripts/check_fmt_gate.py` 为准。

## 遗留风险

1. **文档面仍写旧口径**：`AGENTS.md` / `README.md` 的 native 段仍以 `572/572` 与「干净树必崩」描述，
   与现行事实（1413/1413 全绿 + 依赖侧补丁已固化）不符。改这几处需同步 `check_test_sync`
   的 must-carry/EXEMPT 面，建议由维护文档的 lane 统一收口，避免与在途改动冲突。
2. **补丁仍在 `.mooncakes` 之外**：`.mooncakes` 会被 `moon update` 重生成，故 CI 必须先跑
   `reapply.sh`；本地手工跑测试同样要先 reapply（否则崩）。这是已知设计（BUG-133 时代确立），非新风险。
3. **`moon build --target native`（未打补丁时）仍 rc=255**：这与测试面无关，是 daqing FFI 缺陷的连带表现；
   打完补丁后测试全绿（构建命令本身的 rc 未单独复核，属本次未覆盖的一格）。

## 后续建议

1. 把 native 的验收读数补进 CI：除 heap gate 外，加一格「`moon test --target native` 汇总行
   = `failed: 0`」的显式断言（现有 workflow 已传退出码，但账本多次记录「退出码不可靠」）。
2. 对 `.mooncakes` 做一次「目标分片普查」：凡在 native 是 `println` 占位的 API，拿来当夹具的用例
   都会在 native 稳定假红/假绿（本轮 rhop 即此类）。
3. 文档收口：将 native 段改为「1413/1413（2026-10-23 WSL2 实测，需先 reapply sqlite FFI 补丁）」。

## 来源

- 三笔提交：`803293c2`（探针改指）、`2531e6ad`（daqing UAF 补丁 + 双后端 reapply）、`b5fccd3a`（rhop 夹具）
- valgrind 原始日志、探针 TALLY、`moon test` 汇总行：本轮 WSL2 会话产出
- 账本：BUG-133（原件）、BUG-383（探针漂移）、BUG-388（fmt 工具链）、BUG-389（rhop 夹具）
