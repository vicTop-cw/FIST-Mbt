# T0r77 · 发布版对齐：RX-MBT 0.4.6 / mcp-watcher 0.2.3 依赖 bump 报告

- 日期：2026-11-25
- 执行身份：atomcode
- namespace / task_id：autoplan / T0r77
- 产出物路径：`E:/IDEProjects/AI/FIST-Mbt/reports/2026-11-25-T0r77-dependency-bump-report.md`

## 一、结果摘要（结论先行）

| 项 | 读数 |
|---|---|
| `moon.mod` 依赖面 | `vicTop-cw/RX-MBT@0.4.6` / `vicTop-cw/mcp-watcher@0.2.3`（原 0.4.5 / 0.2.0） |
| `.mooncakes` 实测版本 | RX-MBT `version = "0.4.6"`；mcp-watcher `version = "0.2.3"` |
| 最终全量 JS 汇总行 | **`Total tests: 2105, passed: 2105, failed: 0.`**（rc=0） |
| 改动文件数 | **1 个**（仅 `moon.mod`，第 34–35 行） |

**验收达成**：bump 后 `moon update` + `moon test --target js` 全量绿（以汇总行为准，BUG-142：退出码不作判据，本轮 rc 亦为 0）。

## 二、上游计划消灭口径（只读盘点）

- `moon view vicTop-cw/RX-MBT --versions` 顶端 **0.4.6**；`moon view vicTop-cw/mcp-watcher --versions` 顶端 **0.2.3**。
- 兄弟仓本地 `moon.mod` 已分别为 0.4.6 / 0.2.3（发布已落地）。
- 依据落点：`reports/2026-11-24-T0r73-mcp-watcher-p2-hot-reload-report.md:84` 明写「上游落地与版本 bump 归 T0r77」。
- 范围界定：本单只做**依赖版本对齐**；rx-mbt/mcp-watcher 自身计划的剩余项（P1 wasm-gc / P2 native SQLite / P3 文档 / P4 cron / P5 剪贴板等）属上游仓库，不在本单改动面内。

## 三、改动与验证证据链

### 3.1 唯一改动

`moon.mod`（第 34–35 行）：

```diff
-  "vicTop-cw/RX-MBT@0.4.5",
-  "vicTop-cw/mcp-watcher@0.2.0",
+  "vicTop-cw/RX-MBT@0.4.6",
+  "vicTop-cw/mcp-watcher@0.2.3",
```

模块版本 `version = "0.3.15"` 未动（本单未要求改）。

### 3.2 编译期差集对照（升级零新增破坏）

同树临时回退旧依赖复跑 `moon check --target js`（回退用备份副本还原，非 git 操作）：

| 依赖态 | 错误块数 | 位置集合 |
|---|---|---|
| 旧 0.4.5 / 0.2.0 | 7 | 全部位于 `src/longrun/baton_wbtest.mbt` |
| 新 0.4.6 / 0.2.3 | 7 | 逐条相同（`diff` 无差异） |

⇒ 该编译红为**既有**（未跟踪的他方 WIP，`?? src/longrun/baton_wbtest.mbt`），非本次 bump 引入。故全量按包跑时排除 `src/longrun`，覆盖其余 **29 个包**。

### 3.3 全量测试

命令面（JS 目标，Node ≥ 24）：

```bash
moon update && moon test --target js <29 个包（除 src/longrun 外全部包）>
```

最终读数：`Total tests: 2105, passed: 2105, failed: 0.`（`temp/t0r77_full_js5.log`）

正面补充读数（rx-mbt 真实消费面）：`moon test --target js src/ops` → **`Total tests: 222, passed: 222, failed: 0.`**（`temp/t0r77_ops.log`；`src/ops/moon.pkg` 显式 import `RX-MBT/rhop` 与 `RX-MBT/rx`）。

## 四、过程中出现的两次红及其归属判定（关键证据）

### 4.1 编译红：他方未跟踪 WIP（与 bump 无关）

- 来源：`src/longrun/baton_wbtest.mbt:84`（`Some(Number(n, _))` —— `Number` 构造器需 1 个位置参数）、`:185/:200/:210`（`String::replace` 缺 `old~`/`new~` 标签）。
- 归属判定：3.2 的编译差集对照证明旧依赖下同样 7 块、位置逐条相同；且该文件 `git status` 为 `??`（未跟踪）⇒ 他方 WIP，本单不修。

### 4.2 `bug649_default_routes_to_main` 红：既存非幂等夹具（与 bump 无关）

- 现象：全量跑中 `src/store/multi_store_bug649_wbtest.mbt:17` 报「实得 N 条」，N 随轮次递增（2 → 3 → 2 …）。
- 根因：该测试 `SqliteStore::open(".fist-mbt/tmp/bug649-main.db")` 打开既有库、`event_append` 只追加、**无 teardown 清库**，而断言要求恰好 1 行 ⇒ 跨轮累积必红。
- 归属证据：`git show HEAD:<file>` 与工作树版逐行比对，**HEAD 版同样无清库逻辑**（工作树 diff 仅为格式化）⇒ 既存缺陷；`src/store/moon.pkg` 依赖集不含 RX-MBT / mcp-watcher ⇒ 与两库升级无因果面。
- 复现对照：清空 `.fist-mbt/tmp/bug649-*`（gitignored 夹具）后单跑 store 包 → **`Total tests: 142, passed: 142, failed: 0.`**；不清则累加复红。最终全量从干净夹具出发即 2105/2105 全绿。

### 4.3 环境干扰（非代码缺陷，已排除）

期间 `moon update` / `moon test` 多次遇 `拒绝访问 (os error 5)` / 依赖目录被清空，查明为**并发 agent 同时改写 `.mooncakes`**（`vicTop-cw` 目录被反复清空重建）。串行重跑后自愈；`moon update --force` 非法参数（该子命令无 `--force`），改用普通 `moon update`。**未做任何 git 清理操作**，工作树他方 WIP 原样保留。

## 五、资源消耗

| 项 | 值 |
|---|---|
| 改动文件 | 1（`moon.mod`，2 行） |
| 全量 JS 测试 | 2105 格，约数分钟（含构建） |
| 辅助复跑 | `src/ops`（222 格）、`src/store`（142 格）、旧依赖编译差集对照各 1 发 |
| 日志证据 | `temp/t0r77_check_new.log` / `t0r77_check_old.log` / `t0r77_full_js5.log` / `t0r77_ops.log` / `t0r77_store*.log` / `t0r77_moon_mod.bak` |

## 六、遗留风险与后续建议

1. **`src/longrun` 包当前编译不可过**（他方未跟踪 WIP `baton_wbtest.mbt`）⇒ 本单全量是**按包覆盖 29 包**，不是「一条命令全仓」。该包收口后应补一发真·全仓 `moon test --target js`。
2. **既存非幂等测试**：`multi_store_bug649_wbtest.mbt` 无清库，跨轮必红（HEAD 即如此）。建议单开小单修其幂等性（清库或断言改为 `>=1`），本单未擅动（最小改动约束）。
3. **并发依赖争用**：多 agent 同时 `moon update` 会互删 `.mooncakes`（本单实测 `os error 5`）。建议并发作业错峰，或在 CI/脚本层加锁。
4. rx-mbt 0.4.6 / mcp-watcher 0.2.3 的上游计划剩余项（P1/P2/P4/P5 等）仍在上游仓推进，本单只完成**下游对齐**。

## 七、超额内容

无超范围改动。唯一交付物 = `moon.mod` 两行版本号；未触碰任何源码、判据、文档或插件投影。

## 八、来源

- `moon.mod`（本仓第 34–35 行，工作树现状）
- `moon view vicTop-cw/RX-MBT --versions` / `moon view vicTop-cw/mcp-watcher --versions`
- `reports/2026-11-24-T0r73-mcp-watcher-p2-hot-reload-report.md`（交接段，第 82–88 行）
- `git show HEAD:src/store/multi_store_bug649_wbtest.mbt`、`git status`
- `scripts/moon_test_env.py` 用法（JS 目标 Node ≥ 24）
