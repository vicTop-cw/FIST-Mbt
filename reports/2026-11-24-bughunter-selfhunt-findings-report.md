# BugHunter 自驱狩猎 · 待修复清单（2026-11-24）

> **任务**：将 Claude-BugHunter 的狩猎方法（bb-methodology + triage-validation 7-Q 门 + redteam-mindset + evidence-hygiene）
> 交给 fist-agent 拉起的各服务，对 moonbit 语言相关项目找**具体、可复现**的 bugs，供后续修复。
> **模式**：FIST 指挥官模式——子代理狩猎，指挥官只分发 + 终审，不亲自下场。
> **技能分发面**：已为 Trae（`~/.trae-cn/skills/`）、AtomCode（`~/.atomcode/skills/`）各安装 84 个 BugHunter 技能，
> 运行中的 `svc-atomcode` 服务随 AtomCode 技能目录生效。Claude-BugHunter 库已迁至 `E:\IDEProjects\AI\Claude-BugHunter`。

---

## 总览

| 维度 | 数量 |
|---|---|
| 通过 7-Q 门的可复现缺陷 | **7** |
| HIGH | 1 |
| MEDIUM | 6 |
| LOW | 0 |
| 分布项目 | rx-mbt（1）/ FIST-Mbt（6：store/engine 3 + server 3） |
| 已丢弃假阳性 | 5（见各代理「缺口与风险」段） |

**指挥官终审**：HIGH 级（Bug-C，`fb_txn` ROLLBACK）已由指挥官直接读源码确认代码形态与子代理描述一致
（`store_sqlite.mbt:285` / `:327` 两处 `ignore(db.prepare("ROLLBACK"))` 只 prepare 不 execute 不 finalize，
而同函数 BEGIN/COMMIT 都正确 execute+finalize）。其余 MEDIUM 级采信子代理的 `moon test` 失败证据与对照实验。

---

## 待修复清单（按优先级排序）

### 🔴 P0 · HIGH

#### BUG-652（建议编号）：`fb_txn` 的 ROLLBACK 只 prepare 不 execute → 失败路径不回滚 + 连接中毒

| 项 | 内容 |
|---|---|
| **项目** | FIST-Mbt |
| **文件:行** | [src/store/store_sqlite.mbt:285](file:///e:/IDEProjects/AI/FIST-Mbt/src/store/store_sqlite.mbt#L285)（DELETE 失败分支）、[src/store/store_sqlite.mbt:327](file:///e:/IDEProjects/AI/FIST-Mbt/src/store/store_sqlite.mbt#L327)（INSERT 失败分支） |
| **缺陷类** | 事务原子性缺口 + 资源泄漏（未 finalize）+ 连接中毒（错误锁存） |
| **严重度** | **HIGH** |
| **根因** | 两处失败分支用 `ignore(db.prepare("ROLLBACK"))`：prepare 只编译不执行，`ignore` 丢弃返回值导致未 finalize；moonbit sqlite 绑定在 execute 遇约束错误时返回 false 但把错误锁存在连接上，未 ROLLBACK/reset 则错误不清零。与同函数 BEGIN（L255-256）/ COMMIT（L334-335）明显不对称。 |
| **最小复现** | 同连接 seed 一条 file_bind → mutate 返回同 path 的 dup1/dup2 → 第 2 条 INSERT 撞 `UNIQUE(ns, project_dir, path)` → `all_ok=false` → 走 L327 返回 false → 随后同连接 `fb_list_rows`（SELECT）直接抛 `UNIQUE constraint failed`。探针 `Total tests: 1, passed: 0, failed: 1`。 |
| **期望 vs 实际** | 期望：失败路径 ROLLBACK 回滚 DELETE+部分 INSERT、错误清零、连接恢复可用。实际：ROLLBACK 从未执行，事务保持打开、错误锁存，后续读/写全失败，且留下「DELETE 已做、首条 INSERT 已做、其余未做」的半完成中间态。 |
| **影响面** | `fb_txn` 是 file_binds 原子替换的唯一事务入口，生产 `server.mbt` 直连。一旦 mutate 产生约束冲突（或未来任何 INSERT/DELETE 错误），该连接 file_binds 读+写全部瘫痪直到进程重启，并留下半完成中间态。正确性 + 可用性 + 数据一致性三重破坏。 |
| **7-Q 门** | 全通过（Q1 可复现 ✓ Q2 真实影响 ✓ Q3 目标仓内 ✓ Q4 无需特权 ✓ Q5 未入档（bugs.md 中 `fb_txn` 出现 0 次）✓ Q6 已实证 ✓ Q7 非已知无效类 ✓） |
| **修复方向** | 把两处 `ignore(db.prepare("ROLLBACK"))` 改成与 BEGIN/COMMIT 同形（execute + finalize，并处理 prepare 失败）；在 `store_fb_test.mbt` 增加失败/回滚路径格（dup path 触发），修复后探针转绿且后续读正常；加变异对照（删 ROLLBACK execute 必红）。 |
| **建议入档** | `memory/bugs.md`，关联「事务原子性/资源泄漏」族；建议 P0 优先修。 |

---

### 🟡 P1 · MEDIUM（FIST-Mbt server/evolve 闭环数据可信度，三缺陷同根族）

> 三者共同指向 **evolve 学习闭环的数据可信度**：score 失真（653+654 之半）+ 去重失效（655），
> 让"失败回流 → 排名 → 采样再用"这条主链路的输入被静默污染。

#### BUG-653（建议编号）：`get_double` / `get_i64` 不接受字符串形态数字——BUG-590 的半修复缺口

| 项 | 内容 |
|---|---|
| **项目** | FIST-Mbt |
| **文件:行** | [src/server/server.mbt:1515-1524](file:///e:/IDEProjects/AI/FIST-Mbt/src/server/server.mbt#L1515-L1524)（`get_double`）、[src/server/server.mbt:1483-1499](file:///e:/IDEProjects/AI/FIST-Mbt/src/server/server.mbt#L1483-L1499)（`get_i64`） |
| **缺陷类** | 参数解析/校验缺口（类型混淆 → 静默回落默认值） |
| **严重度** | MEDIUM |
| **根因** | BUG-590 修复时只给 `get_int`/`get_bool` 加了 `String`→数字解析分支，遗漏同族的 `get_double`/`get_i64`——两者只匹配 `Some(Number(n,..))`，`String` 形态一律走 `_ => default`。 |
| **最小复现** | `get_double({"k":"0.9"}, "k", default=0.5)` → 期望 `0.9`，实际 `0.5`；`get_i64({"k":"1234567890123"}, "k", default=0L)` → 期望 `1234567890123`，实际 `0`。对照：原生 Number 形态正常。 |
| **影响面** | 客户端 `--raw` 等把所有参数序列化成字符串的调用模式下，`evolve_lesson`/`evolve_critic`/`evolve_sample`/`evolve_asset_register` 的 `score`/`threshold`/`rand`，以及 `task_plan_deep` 的 `decide_difficulty`/`cost` 等全部静默用默认值 → evolve 排名、critic 准入、采样行为、难度评估全部偏离用户意图。blast radius 高：`get_double` 11 处调用。 |
| **修复方向** | 给 `get_double`/`get_i64` 加 String→数字解析分支（与 BUG-590 同形态）；在 `src/server/get_*_wbtest.mbt` 增加字符串形态断言回归锁。 |
| **建议入档** | `memory/bugs.md`，关联 BUG-590 同族。 |

#### BUG-654（建议编号）：`evolve_lesson` handler 丢弃用户传入的 `score`

| 项 | 内容 |
|---|---|
| **项目** | FIST-Mbt |
| **文件:行** | [src/server/server.mbt:5625](file:///e:/IDEProjects/AI/FIST-Mbt/src/server/server.mbt#L5625)（解析 `let _score = ...`）、[L5630](file:///e:/IDEProjects/AI/FIST-Mbt/src/server/server.mbt#L5630)（调用未传 `score=`） |
| **缺陷类** | 契约违反 / 参数被接受但静默丢弃（解析-转发断裂） |
| **严重度** | MEDIUM |
| **根因** | handler 解析了 `_score`（schema 在 L5617 向客户端广告了 `score`），但调 `do_evolve_lesson(...)` 时未把 `score` 作为命名参数转发（后者有 `score~` 默认 0.5）；下划线前缀正是为抑制 unused 警告而把丢弃行为藏起来。 |
| **最小复现** | 模拟 handler：从 args 解析 `score=0.9`，但调用 `do_evolve_lesson` 不传 score → `Archive::best(arc).score == 0.5`（默认），期望 `0.9`。对照：显式 `do_evolve_lesson(..., score=0.9)` → `best.score == 0.9` ✓。 |
| **影响面** | 任何客户端给 lesson 打的分都不生效，落档分恒为 0.5（经 `score_of_lesson` 归一后 0.5），扭曲档案库的采样与 best 选择。 |
| **修复方向** | 转发 `score=`；加白盒锁：传 score 后 best.score 必须等于传入值。 |
| **建议入档** | `memory/bugs.md`。 |

#### BUG-655（建议编号）：`evolve_lesson` 的 `duplicate` 判重失效——非空 reason 时永远 false，且 DB 累积重复行

| 项 | 内容 |
|---|---|
| **项目** | FIST-Mbt |
| **文件:行** | [src/server/evolve_lesson.mbt:24-26](file:///e:/IDEProjects/AI/FIST-Mbt/src/server/evolve_lesson.mbt#L24-L26)（`dup_key = goal_l + " " + reason`）、[src/evolve/evolve.mbt:340-358](file:///e:/IDEProjects/AI/FIST-Mbt/src/evolve/evolve.mbt#L340-L358)（`is_duplicate` 只比 `a.goal`） |
| **缺陷类** | 工具间契约违反 + 持久化去重缺失 |
| **严重度** | MEDIUM |
| **根因** | `do_evolve_lesson` 把 `goal + " " + reason` 传给只比较 `goal` 字段的 `is_duplicate` → 比较 `"[lesson]<cat> <reason>"` vs `"[lesson]<cat>"` → Jaccard ≈ 0.4 < 0.88 → **只要 reason 非空，`duplicate` 恒为 false**。次要：`evolve_lesson` handler 调 `do_evolve_lesson` 前未先 `sync_db_lessons`（而 `evolve_snapshot`/`evolve_critic` 都会先 sync），跨进程亦漏判。 |
| **最小复现** | REPRO-C：连续 add 两次 `lesson(cat="c", reason="原因 xyz")`，第二次返回 `duplicate=false`，期望 `true`；REPRO-B：跨进程同 DB 重复 add → `evolve_list()` 中 `[lesson]` 行数 = 2，期望 1；CONTROL：先 sync 再 add → `duplicate` 仍 false（证主因是字段错配）。 |
| **影响面** | `evolve_lesson` 返回的 `duplicate` 字段对真实 lesson 恒为 false（调用方无法依赖去重），`evolve_artifacts` 表持续累积同 goal 不同 id 的重复行，污染下游 `dead_ends`/`inject`/`best` 排名。 |
| **修复方向** | 让 `do_evolve_lesson` 的判重 key 与 `a.goal` 存储对齐（不传 reason 进 dup_key，或 `is_duplicate` 同时比 note），并在 add 前 sync DB；加白盒回归锁（同 reason 重复 add → duplicate=true；变异删对齐必红）。 |
| **建议入档** | `memory/bugs.md`。 |

---

### 🟡 P2 · MEDIUM（FIST-Mbt store/engine 双后端一致性 + 测试可靠性）

#### BUG-656（建议编号）：`MemoryStore::clear()` 未清空 `circuit_breakers` / `saga_log`（双后端语义分裂，BUG-151 同族复发）

| 项 | 内容 |
|---|---|
| **项目** | FIST-Mbt |
| **文件:行** | [src/store/store.mbt:456-468](file:///e:/IDEProjects/AI/FIST-Mbt/src/store/store.mbt#L456-L468)（`MemoryStore::clear`）vs [src/store/store_sqlite.mbt:1600-1601](file:///e:/IDEProjects/AI/FIST-Mbt/src/store/store_sqlite.mbt#L1600-L1601)（`SqliteStore::clear` 的 `DELETE FROM saga_log/circuit_breakers`） |
| **缺陷类** | 两后端语义不一致 / `clear()` 重置不全 |
| **严重度** | MEDIUM |
| **根因** | `MemoryStore::clear()` 是早期实现（只清 8 个字段）；后续 BUG-439 加 `circuit_breakers`、BUG-441 加 `saga_log`/`saga_next_id` 时，`SqliteStore::clear()` 同步补了 DELETE，但 `MemoryStore::clear()` 漏补；等价性测试未覆盖 `clear()` 的这些 map。 |
| **最小复现** | Memory/Sqlite 两后端各 seed 一条 circuit_breaker 与一条 saga step → 调 `clear()` → 断言两端均读不到。Memory 后端 `cb_get` 仍返回旧值、`list_saga_actions` 仍返回旧步；Sqlite 两端均空。探针 `Total tests: 2, passed: 0, failed: 2`。 |
| **影响面** | 所有用 MemoryStore + `clear()` 重置的测试/演示带状态污染（断路卡死、补偿序列重放）；生产 SQLite 后端不受此条影响，但两后端契约不一致是隐患。 |
| **修复方向** | `MemoryStore::clear` 补 `circuit_breakers.clear()` / `saga_log.clear()` / `saga_next_id` 复位（challenges 按设计决策）；在 `store_backend_semantics_test.mbt` 加 `clear()` 对这些 map 的等价格。 |
| **建议入档** | `memory/bugs.md`，关联 BUG-151（同族反向复发）。 |

#### BUG-657（建议编号）：`multi_store_bug649_wbtest.mbt` 非密封（固定 db 路径 + 不清理 → 残留行累积 → 基线红）

| 项 | 内容 |
|---|---|
| **项目** | FIST-Mbt |
| **文件:行** | [src/store/multi_store_bug649_wbtest.mbt:18](file:///e:/IDEProjects/AI/FIST-Mbt/src/store/multi_store_bug649_wbtest.mbt#L18)（固定 `open(".fist-mbt/tmp/bug649-main.db")`）、L23（固定 `data_dir`）、L27（每次写一行 T-BUG649）、L33-37（断言 `ev.length()==1`） |
| **缺陷类** | 测试非隔离 / 残留状态累积（BUG-461/462 同族在本文件漏补） |
| **严重度** | MEDIUM |
| **根因** | bug649 白盒锁用固定磁盘路径且无前置/后置清理，与 BUG-461/462 修过的固定路径 fixture 同族，但该文件漏迁移到 `bug462_unique_db()`。 |
| **最小复现** | ① 清理固定路径；② 第 1 次 `moon test --target js src/store/multi_store_bug649_wbtest.mbt` → 2/2 pass EXIT 0；③ 不清理，第 2 次同命令 → 1/2 fail「实得 2 条」EXIT 2。直接查库看到两条完全相同的 T-BUG649 行。 |
| **影响面** | `moon test --target js` 在任何跑过一次的工作树恒红，CI/本地验证门被持续污染，会掩盖其它真实失败。 |
| **修复方向** | 改用 `bug462_unique_db("bug649")` 或首尾清理固定路径；加变异对照（固定路径跑两次仍须绿）。 |
| **建议入档** | `memory/bugs.md`，关联 BUG-461/462 同族。 |

---

### 🟢 P3 · MEDIUM（rx-mbt 原生密码原语健壮性）

#### BUG-5（建议编号，rx-mbt）：native `cipher_gcm` 公开原语短 key / 短 iv 下标越界 panic

| 项 | 内容 |
|---|---|
| **项目** | rx-mbt |
| **文件:行** | `rhop/cipher_gcm.mbt`：`aes256_key_expand` L91-93、`make_j0` L234-236、`gcm_seal` L440-446、`gcm_open` L450-462（漏校 key） |
| **缺陷类** | 缺失输入长度校验 → native 下标越界 panic（进程崩溃 / DoS）；违反 `gcm_open` 文档契约「参数畸形 → `None`」 |
| **严重度** | MEDIUM（维护者可据可达性下调为 low） |
| **根因** | `aes256_key_expand`（`for i in 0..<32 { w[i] = byte_of(key[i]) }`）与 `make_j0`（`for i in 0..<12 { j0.push(byte_of(iv12[i])) }`）用固定上限循环直接索引入参，无前置长度守卫；`gcm_open` 只补了 iv/tag 校验、漏了 key；`gcm_seal` 完全没校验。MoonBit native 下标越界 fast-fail abort（`0xc0000409`）。 |
| **范围限定** | **仅 native**（`rhop/moon.pkg` 把 `cipher_gcm.mbt` 门控为 `targets: ["native"]`）；js 目标不编译此文件（走 node:crypto，node 侧校验长度），js 不受影响。 |
| **最小复现** | 沙箱内 `moon test --target native -p test-suit/rhop_native_gcm`，短 key（16B）/短 iv（11B）调 `aes256_key_expand`/`gcm_seal`/`gcm_open` → 测试可执行文件 abort，退出码 `0xc0000409`。对照：移走短输入探针后同包原生测试 7/7 全绿（32B key / 12B iv 正常）→ 因果精确锁定长度校验缺失。 |
| **可达性** | 库自身 `RhopCipherAesGcmNative::encrypt/decrypt` 经 `derived_key32()` 恒产 32B 密钥、`random_iv()` 产 12B iv → **正常信封加解密流不会触发**；只有外部调用方直接调用公开原语并传入过短 key/iv 时才崩溃。故为 API 健壮性/纵深防御缺陷。 |
| **修复方向** | 在 `gcm_seal` 入口补 key/iv 长度守卫（`gcm_seal` 返回 `(Bytes,Bytes)` 无错误通道，可考虑改 `Result`；最小改动是 `gcm_open` 补 key 校验返 `None`，并让 `aes256_key_expand`/`make_j0` 入口断言/早返回）；在 `test-suit/rhop_native_gcm` 加常驻回归锁（短 key/短 iv 不得 panic，变异对照删守卫必红）。 |
| **建议入档** | rx-mbt `memory/bugs.md`（只追加一条，该仓 max BUG = 4）。 |

---

## 已丢弃的假阳性（透明度）

| 候选 | 丢弃原因 |
|---|---|
| FIST-Mbt `selfdrive_publish_next` 的 `mode` 文档写"默认 advance"但 handler 传 `""` | ops 侧 `""` 与 `"advance"` 都映射为 `effective_mode=""`，行为等价，零回归，非真 bug |
| FIST-Mbt `run_check` workdir 双方均相对路径时 `effective_workdir` 原样返回 | 依赖 server cwd==project root 的推测，未能证实为用户可见破坏 |
| FIST-Mbt T0r53 未提交的 longrun 四列 schema 变更 | round-trip 探针 INSERT/UPDATE/SELECT 全链路 PASSED，bind 索引无漂移 |
| FIST-Mbt `update_task_if_status` 两后端 | 对比后一致，无 bug |
| FIST-Mbt `challenges` 两后端 `clear` 都不清 | 可能是设计（鉴权 nonce 留审计），两端一致无分裂，不作为分裂缺陷上报 |

---

## 指挥官终审结论

- **HIGH（BUG-652）已指挥官直读源码确认**：两处 `ignore(db.prepare("ROLLBACK"))` 属实，与 BEGIN/COMMIT 不对称明确。**建议立即修复**——它是生产可达的事务原子性 + 连接中毒缺陷。
- 其余 6 个 MEDIUM 采信子代理的 `moon test` 失败证据与对照实验（失败信息具体、有 CONTROL 对照、有变异或隔离证明）。
- 全部 7 个发现均通过子代理自报的 7-Q 门，并确认未与 `memory/bugs.md` 已有条目重复（bugs.md 中 `fb_txn` 出现 0 次、`get_double`/`get_i64`/`do_evolve_lesson` 均无条目；rx-mbt BUG-4 是测试侧事项，与本缺陷无关）。

---

## 覆盖缺口（留给下一轮狩猎）

| 缺口 | 说明 |
|---|---|
| FIST-Mbt `engine_rsv.mbt` 后段（321-1194） | challenge/nonce 消费、密钥轮换/吊销 verdict 未逐行审查 |
| FIST-Mbt `engine.mbt` 全量状态机转移 | 仅抽样 execute/verify + longrun 新增；非法转移/ACL 缺口未穷举 |
| 两后端除 `clear()`/`update_task_if_status` 外的方法级等价性 | 未穷举，可能还有其它分裂 |
| store 操作并发 race（≥10x） | 受预算限制未做并发竞态复测 |
| FIST-Mbt router `pick_inner` 选择逻辑 | 仅表层读了 `pool_pick`/`quota_admitted` |
| native 目标（两仓） | Windows native 已知坏（BUG-527），全部验证仅在 `--target js` 完成；rx-mbt 的 BUG-5 恰是 native-only，已在沙箱原生复现 |
| 其它 moonbit 项目（sigma-lang / mcp-watcher / mcpconftest / QRFlux） | 本轮未狩猎，留给后续轮次扩面 |

---

## 建议的下一步行动（指挥官提议，待用户确认）

1. **入档**：将 6 条 FIST-Mbt 发现（BUG-652~657）追加到 `memory/bugs.md`，1 条 rx-mbt 发现（BUG-5）追加到 rx-mbt 账本。入档后按本仓纪律同批重投影插件态（`python scripts/gen_plugins.py`）。
2. **优先修复 P0**：BUG-652（`fb_txn` ROLLBACK）——分发修复任务，修复后 `moon test --target js` 全绿 + 加回归锁。
3. **批次修复 P1/P2**：BUG-653/654/655（evolve 闭环数据可信度）+ BUG-656/657（store 一致性 + 测试可靠性），可并行分发。
4. **rx-mbt 修复**：BUG-5 走兄弟仓流程（单独提交/发布），本仓拿到新版后 `moon update` + 全量测试。
5. **扩面狩猎**：下一轮覆盖上表覆盖缺口 + sigma-lang / mcp-watcher 等项目。

---

## 来源

- 狩猎方：3 路并行子代理（general_purpose_task），每路加载 BugHunter 方法论技能（bb-methodology / triage-validation 7-Q 门 / redteam-mindset / evidence-hygiene）。
  - 子代理 A：rx-mbt → 1 个（BUG-5）
  - 子代理 B：FIST-Mbt src/store + src/engine → 3 个（BUG-652/656/657）
  - 子代理 C：FIST-Mbt src/server + src/ops + src/router → 3 个（BUG-653/654/655）
- 终审：指挥官对 HIGH 级直读源码确认，其余采信 `moon test` 失败证据 + 对照实验。
- 技能分发：Trae 全局 + AtomCode（覆盖运行中 svc-atomcode 服务），各 84 个，0 冲突。
- Claude-BugHunter 库：`E:\IDEProjects\AI\Claude-BugHunter`（从 C 盘迁至 E 盘，git 完整）。
