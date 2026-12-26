# T0r75 · mcp-watcher P4 双进程集成测试（贯穿）报告

- 任务：T0r75（ns `autoplan`，priority/importance=高，depth=3，created_by=`human_steward`）
- 执行身份：marvis
- 日期：2026-11-25
- 验收口径：native harness 双进程物料验证覆盖 P0–P3 全部场景；三目标测试全绿（wasm-gc 占位）
- 约束：只读盘点 / 最小改动；上游仓零改动

## 一、结果摘要（结论先行）

**P0–P3 七场景全部实跑通过（双进程 native harness）**，但**「三目标全绿」不成立**：
`test_all.sh` 总览 `RESULT: FAIL`，其中 `check` FAIL、`test-js` FAIL(18)；且 `test-native`
臂的 `PASS 235/235` 是**假绿**——该臂 3 个包（rule/watch/scheduler）编译即死（3×[4139]）、
零汇总行，判据只按 `failed` 计数、看不见「包没跑起来」。

关键发现：本轮新立对照副本 `temp/mcp-watcher-base`（未改动）逐格复现同一批红
⇒ **check 3 errors 与 js 18 failed 全部属基线既有，非本轮引入**；本轮引入的只有
harness 侧修复与新场景物料（零源码改动，`cmd/main/main.mbt` 已回归与基线逐字一致）。

| 面 | 读数 | 判定 |
|---|---|---|
| e2e basic（双进程 + 字段断言） | PASS (8729ms) | 绿 |
| e2e deny（ExecPolicy 拒绝可观测） | PASS (6251ms) | 绿 |
| test-wasm | PASS 235/235 failed:0 | 绿 |
| test-native | PASS 235/235 failed:0 | **假绿**（rule/watch/scheduler 三格 run:0、无汇总行） |
| test-js | FAIL failed:18（cron 6 + watch 6 + action 6） | 红（基线既有） |
| check | FAIL rc=1（38 warnings, 3 errors） | 红（基线既有） |
| wasm-gc | 依赖缺口：`fs_read_text/fs_remove/fs_exists unbound` + `FsError undefined` | 占位门，符合预期 |

## 二、双进程 harness 实跑矩阵（本轮全部真实读数）

产物：`temp/mcp-watcher-p4/_build/native/debug/build/cmd/main/main.exe`（moon 0.1.20261104）

| 场景 | 语义 | 结果条数 | 判定 |
|---|---|---|---|
| p0-smoke | 独立规则（debounce=0） | 1 | PASS |
| basic | create/modify + 路径粘连回归 | 2 | PASS |
| delete | `rm-delete` → delete 事件 | 1 | PASS |
| deny | ExecPolicy 白名单拒绝 | 1（exit=-1，stderr 含「策略拒绝」） | PASS |
| exclude | exclude 优先于 patterns（`*.tmp` vs `keep.tmp`） | 恰好 1 | PASS |
| once | `Rule.stop_after:true`：3 次 `*.once` 创建只命中 1 条 | 1 | PASS |
| logevent | internal `op:log_event` 占位符渲染 | 1（`action_type=internal`，stdout 含 `hit note.logme`） | PASS |

时钟臂（`--clock <arm>`，独立分支直出真实条数）：

| arm | 语义 | 读数 | 判定 |
|---|---|---|---|
| 0 | debounce=0 | lines=7 | 正常 |
| 250 | debounce=250ms 窗口臂 | lines=0 | **缺陷可判红**（去抖窗口永不触发） |

## 三、P4 产品缺陷清单（本轮实测新增/坐实，均为**上游 mcp-watcher**）

### D1 · 补监控分支的阻塞 `spawn` 饿死主监控（根因①）
- 现象：`rules` 在被监控目录**内** ⇒ 事件链全通（七场景）；在**外** ⇒ 仅 `SUB(rules_dir)`、
  主监控从未启动、结果恒 0B（`.probe/cx_outside.log` 留证：`RESULTS (size=0)`，
  只有 `START`+`SUB` 两行）。
- 断点：`cmd/main/main.mbt` `run_daemon` 的 `@async.with_task_group` 内，
  「rules 不在 watch_dir 时补监控」分支的 `group.spawn` 里是**同步阻塞**的
  `subscribe_watch`（rx native `moonbit_sleep_ms(poll_interval_ms)`，50ms 无限轮询），
  它占据单线程事件循环 ⇒ 其后 L381 的主监控 spawn 永不执行。
- 现网含义：默认部署把 `--rules` 指到 watch_dir 之外（本 harness 修复前正是如此）⇒ 守护面**零效果**。
- 修复方向：补监控改为**非阻塞订阅**（与主监控同形，进 TaskGroup 后异步挂起），或统一走
  一个后台 watcher 池；不能让任一 `subscribe_watch` 独占事件循环。

### D2 · 阻塞式订阅独占事件循环 ⇒ 时钟泵与 async 定时器同族饿死（根因②）
- 写盘探针（`T0R75_DIAG_PATH`，插桩已摘除并回归基线）：
  `CLOCK_START → BEFORE_MAIN_WATCH → MAIN_WATCH_START → ASYNC_BEFORE_SLEEP`，
  **`ASYNC_AFTER_SLEEP_1S` 永不出现** ⇒ 纯 async `@async.sleep(1000)` 都回不来。
- 机制：`drive_real_clock` = `@async.sleep(tick_ms)` 循环 → `default_clock.advance(delta)`；
  rx 的 `timer`/`interval`/`debounce_real`/`rate_limit` 全落全局 `default_clock`
  （RX-MBT `rx/ops_time.mbt`）。
- 实测后果：`--clock 250` lines=0（对比 arm 0 → 7）；`interval:1000` 规则在真实时钟走 8s 零行。
- 牵连面：**热重载防抖窗口**（`attach_rules_file_reload` 用 `@rx.timer(reload_window)`）同族。
- 热重载 A/B 探针（隔离两臂，`emit_rules` 生成规则）：
  `ARM=A preset=yes lines=1` / `ARM=B preset=no lines=0` ⇒ 匹配路径通、**运行中追加规则的重载通道断链**。

### D3 · rename 面无投递分支（内核层不可构造）
- RX-MBT native C 桩 `monitor/watch_native_stubs.c`：`FILE_ACTION_RENAMED_OLD_NAME → kind=3`、
  `RENAMED_NEW_NAME → kind=1`（注释却写 `4=renamed`，**注释与代码不符**）。
- `watcher_native.mbt` 只映射 1/2/3 为 Created/Modified/Removed，其余落 `Other`；
  `watch/backend.mbt::from_rx_event` 把 `Other` 一律映射 `Modify`。
- ⇒ `config/model.mbt` 的 `EventType::Rename`（L62）与 `from_string("rename")`（L144-154）
  是**永不产生**的死码。
- 运行时实证（`tests/harness/.probe/rename_probe.sh`）：一次真 rename 只产生
  `create(a.ren)` / `delete(a.ren)` / `create(b.ren)` 三条，**无 rename 事件**。
- 修复方向：内核 C 桩补 renamed 事件码（或 rx 层用 old/new 双事件合成 `WatchKind::Renamed`）
  + `from_rx_event` 加分支；修桩需同步改注释（注释谎称的 `4`）。

### D4 · `validate` 子命令的非零退出码被吞 ⇒ 预检门失效
- `cmd_validate` 校验失败时 `return EXIT_FAILURE`（main.mbt L561/L567），
  但分派处 `if code == EXIT_SUCCESS { () } else { () }` **两个分支都不做任何事**（L479-486），
  主入口也从不调用 `exit_process` ⇒ 进程退出码恒 0。
- 实测：非法事件类型 `renam` 打印「✗ 规则校验失败：规则 r1: 无效的事件类型 'renam'」**rc=0**；
  `harness/run.sh` 的预检 `"${BIN}" validate --rules ... || exit 1` 因此**形同虚设**。
- 附带：非法动作 `kind:"nope"` 直接「✓ 规则校验通过」（validator 不校验 action kind，第二处边界）。
- 修复方向：`main` 结尾把 `code` 传给 `exit_process`（参照 L355 已有用法）。

### D5 · `scripts/test_all.sh` 逐包判定漏掉「包没跑起来」（判据假绿）
- `run_tests` 只看解析出的 `Total tests/passed/failed` 三个数字：无汇总行时 `t=p=f=0`，
  `failed=0` ⇒ 计入 PASS。实测 native 臂 `rule/watch/scheduler` 三格 `run:0 passed:0 failed:0`
  （对应 `moon test --target native -p <pkg>` 实跑 rc=1、`summary_lines=0`、3×[4139]），
  该臂仍报 `--> PASS 本项目测试用例 235 个，failed: 0`。
- 根因：包编译失败 ≠ 有 failed 计数；判据缺「无汇总行即红」这一格。
- 与仓内既有告警同族（J10「判据范围自述==实现」）；建议补：`summary_lines==0 && own>0 ⇒ FATAL`。

## 四、已实现但未接线的面（如实标注缺口，不伪造绿）

| 面 | 真源 | 状态 |
|---|---|---|
| TTL 物理回收 | `action/action.mbt::ProductTracker::cleanup_expired`（L531-561，只做逻辑过期 + `println("[lifecycle] Expired …物理回收待 rx fs API")`） | **零生产调用点**；`run_daemon` 内 `tracker/cleanup/register` grep 为空；实测 `ttl:1s` 规则真实时钟走 6s 结果仅 1 行、`.trash` 目录不存在 |
| trash 回收 | `action/trash_native.mbt`（`TRASH_DIR_NAME=".trash"`，native 真做回收；`trash_stub.mbt` 对 js/wasm 返回可诊断 Err） | 实现存在、**未接进 TTL 链**（`moon test --target native -p action` 中 `trash_native_test` 89/89 绿 = 单测层可用） |
| cron 定时 | `scheduler/scheduler.mbt:13` 注释「cron 源（P2 接入）」 | 仅注释，无触发源接线 |
| interval 触发源 | `scheduler.mbt:199-207`（`@rx.interval` 注册回调） | **已接线但被 D2 饿死**（时钟泵不转 ⇒ 8s 零行） |

## 五、基线归属裁决（对照副本实证）

对照副本 `temp/mcp-watcher-base`（从 `.mooncakes/vicTop-cw/mcp-watcher` 原始复制，**未改动**）：

| 检查 | 工作树快照 | 基线副本 | 裁决 |
|---|---|---|---|
| `moon test --target native`（裸） | rc=1，3×[4139] | rc=1，3×[4139] | 基线既有 |
| `-p scheduler` native | rc=1，无汇总行 | rc=1，3×[4139] | 基线既有 |
| `-p util` native | 9/9 | 9/9 | 一致 |
| `-p action` js | 6 failed（76/70） | 6 failed（76/70） | 基线既有 |
| `cmd/main/main.mbt` | 与基线逐字一致（`diff -q` IDENTICAL） | — | 本轮源码零净改动 |

失败集合明细（js）：`action/webhook_js_test.mbt:57,97`、
`action/mcp_stdio_js_test.mbt:85,130,154,178`、`cron` 臂 6 条、`watch` 臂 6 条。

## 六、插桩摘除自证（约束：不改上游）

- 摘除对象：`cmd/main/main.mbt` 的 `diag_probe` 定义 + 4 处调用（`CLOCK_START` /
  `BEFORE_MAIN_WATCH` / `MAIN_WATCH_START` / `ASYNC_*`）。
- 残留 grep（排除 `_build`/`.mooncakes`）：`diag_probe/CLOCK_START/MAIN_WATCH_START/
  ASYNC_BEFORE_SLEEP/ASYNC_AFTER_SLEEP/T0R75_DIAG_PATH/BEFORE_MAIN_WATCH` **各 0 命中**。
- `diff -q temp/mcp-watcher-base/cmd/main/main.mbt cmd/main/main.mbt` ⇒ **IDENTICAL**。
- 重建 `moon build --target native cmd/main` rc=0，产物 `main.exe` 819200 B。
- 排障留档：本轮曾遇 `LNK1104 无法打开 main.exe`，根因为**此前探针起的 server 进程
  （PID 55004）仍持有产物**，清场后 rc=0（非代码缺陷）。

## 七、资源消耗

- 实跑：7 场景 × 双进程 harness（约 9–60s/场景）+ 时钟臂 2 发 + 探针 6 支（clock/reload/
  diag_basic/diag_covers/diag_once/rename/ttl）+ 三目标全量 + `test_all.sh` 全量一轮。
- 构建：`moon build --target native cmd/main` 多次（含清场后重建）。
- 无破坏性操作；无上游写入；无 git 提交（按约束）。

## 八、遗留风险

1. **D1/D2 同源**：都是「阻塞式订阅独占单线程事件循环」。任何新增后台任务若走同步订阅，
   都会重演饿死；建议在上游把「订阅必须进独立 TaskGroup 且不阻塞同组后续 spawn」写成显式约束。
2. **wasm-gc 占位门**依赖侧缺口未闭合（rx 的 fs API 在 wasm-gc 未导出），占位门只能停在
   「期望红」状态，不能作为长期门禁。
3. **D4 影响所有调用 `validate` 的自动流程**（不止本 harness）：任何按退出码判定的脚本都读到假绿。
4. 本报告所有计数值均为**随测随取**；不在此固化版本号/工具数（漂移雷）。

## 九、后续建议（按优先级）

1. D4（一行 `exit_process(code)`）：影响面最大、修复成本最低 ⇒ 建议先出 patch。
2. D1（补监控非阻塞化）：恢复 rules 外置时的守护能力。
3. D2（时钟泵/订阅并发模型）：解锁 interval/debounce/热重载三条面。
4. D5（test_all 判据补「无汇总行即红」）：否则 native 臂的假绿会长期掩盖 D1–D3 的回归。
5. D3（rename 事件码）：需动 rx-mbt C 桩 + mcp-watcher 映射，跨仓协同。

## 十、产出物路径

| 产出 | 路径 |
|---|---|
| 本报告 | `reports/2026-11-25-T0r75-mcp-watcher-p4-harness-report.md` |
| harness 修复 + 新场景物料 | `temp/mcp-watcher-p4/tests/harness/`（`run.sh`、`scenarios/*.json`） |
| 探针族 | `temp/mcp-watcher-p4/tests/harness/.probe/`（clock/reload/rename/ttl/diag_*） |
| 基线对照副本 | `temp/mcp-watcher-base/`（未改动） |
| 工作树快照 | `temp/mcp-watcher-p4/`（源码零净改动，与 `.mooncakes` 原件一致） |

## 来源

- `temp/mcp-watcher-p4`（从 `.mooncakes/vicTop-cw/mcp-watcher` 重建的快照）
- `temp/mcp-watcher-base`（基线对照副本）
- `.fist-mbt/data/autoplan.db` tasks/specs/task_events 表 T0r75 行
- RX-MBT `monitor/watch_native_stubs.c`、`monitor/watcher_native.mbt`、`rx/ops_time.mbt`（快照内 `.mooncakes`）
