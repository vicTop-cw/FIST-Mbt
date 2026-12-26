# T0r118 清欠报告 · 7 条发现入账 + BUG-652 优先修复派发

> 任务：T0r118（ns autoplan，assignee=freebuff）｜执行身份：freebuff
> 来源计划：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md` P19
> 发现真源：`reports/2026-11-24-bughunter-selfhunt-findings-report.md`（BugHunter 自驱狩猎 2026-11-24）
> 时间：2026-11-25

---

## 一、结果摘要

| 项 | 结果 |
|---|---|
| 入账条数 | **7**（FIST-Mbt 6 条 + rx-mbt 1 条） |
| FIST-Mbt 新编号 | BUG-652 ~ BUG-657（连续、未占用、与尾部 BUG-651 相接） |
| rx-mbt 新编号 | BUG-5（该仓 max=BUG-4，取下一号） |
| 严重度分布 | high 2（BUG-652 / rx BUG-5）、medium 5（653~657） |
| 账本计数变化 | 636 → **642** 条；待修 10 → **16** |
| 插件态重投影 | 已跑 `gen_plugins.py`，cl7 `check_plugin_sync.py` **PASS rc=0**（197 工具 / v0.3.15 / 4 宿主 64 文件） |
| 优先修复派发 | **T0r123**（autoplan，level 6，含最小修复方案 + 回归锁 + 变异对照要求） |
| 他人 WIP | BUG-651 hunk 原样保留，未被触碰 |

**逐条入账清单**

| 编号 | 严重度 | 状态 | 位置 | 摘要 |
|---|---|---|---|---|
| BUG-652 | high | OPEN | `src/store/store_sqlite.mbt:285,:327` | `fb_txn` ROLLBACK 只 prepare 不 execute ⇒ 失败路径不回滚 + 连接中毒 |
| BUG-653 | medium | OPEN | `src/server/server.mbt:1483-1499,:1514-1524` | `get_i64`/`get_double` 不接受字符串形态数字（BUG-590 半修复缺口） |
| BUG-654 | medium | OPEN | `src/server/server.mbt:5695,:5700` | `evolve_lesson` 解析了 `score` 却不转发，落档分恒 0.5 |
| BUG-655 | medium | OPEN | `src/server/evolve_lesson.mbt:24-26` | `dup_key` 混入 reason ⇒ `is_duplicate` 恒 false，重复行累积 |
| BUG-656 | medium | OPEN | `src/store/store.mbt:456-468` | `MemoryStore::clear()` 漏清 circuit_breakers/saga_log（双后端语义分裂） |
| BUG-657 | medium | OPEN | `src/store/multi_store_bug649_wbtest.mbt:18` | 固定 db 路径且不清理 ⇒ 第二次跑必红，污染验证门 |
| rx BUG-5 | high | OPEN | rx-mbt `rhop/cipher_gcm.mbt`（native） | 短 key/iv 越界 panic（证据等级见下） |

**假阳性不入账**：报告透明度段列出的 5 条（如「两后端 challenges 都不清」经反向对照判为设计选择）**未入账**，仅在此留痕。

---

## 二、资源消耗

| 项 | 读数 |
|---|---|
| 直读源码面 | `store_sqlite.mbt`(fb_txn 全文)、`server.mbt`(get_*/evolve_lesson)、`evolve_lesson.mbt`、`evolve/lesson.mbt`、`evolve/evolve.mbt`(is_duplicate)、`store.mbt`、`multi_store_bug649_wbtest.mbt`、`gen_plugins.py`、`check_plugin_sync.py` |
| 外部命令 | `moon` 相关 0 次（本轮未改 .mbt）；`python scripts/gen_plugins.py` ×1；`python scripts/check_plugin_sync.py` ×2；curl/task_query ×若干 |
| 落盘文件 | `memory/bugs.md`（+6 条）、`E:/IDEProjects/AI/rx-mbt/memory/bugs.md`（+1 条）、插件态 9 个文件重投影、本报告 |
| 耗时量级 | 约 20 分钟（含核实与派发） |

---

## 三、任务分配记录

| 任务 | ns | 层级 | 内容 | 状态 |
|---|---|---|---|---|
| T0r118 | autoplan | L6 | 清欠：7 条发现入账 + 优先修复（本单） | 执行中 → 本单收口 |
| **T0r123** | autoplan | L6 | **P0 修复 BUG-652**（`fb_txn` ROLLBACK 真执行 + 回归锁 + 变异对照） | 已发布，claim_ready=true |

**为什么单独派发而不自修**：本任务是「清欠」——把已有发现精确入账并立修复单；修复属另一件可分配工作，
按 FIST 角色边界交给子代理，且**只产 draft、入池需人工过闸**（计划红线）。本轮未改任何 `.mbt` 源码。

T0r123 任务包已含：目标 / 边界（只许动 `store_sqlite.mbt` 两处 + `store_fb_test.mbt`）/ 验收标准（5 条）/
回传格式（结论/证据/分析/缺口与风险/建议入档位置）/ 自我提交流程（claim→execute(agent=freebuff)→submit→verify）。

---

## 四、遗留风险

1. **rx-mbt BUG-5 证据等级为「转述」**：本轮入账人**未直读 rx-mbt 源码逐行复核**，形态描述取自狩猎报告。
   已在条目 evidence 里显式标注，并要求修复开工前先重跑最小复现核实 panic 发生在哪一层、native/js 是否真分叉。
   其余 6 条均已逐行直读源码确认（见 `memory/bugs.md` 各条 evidence）。
2. **BUG-655 判重失效的主因已直读确认**：`is_duplicate`（`src/evolve/evolve.mbt:340-358`）**只比较 `a.goal`**，
   而 `dup_key = goal_l + " " + reason`（`src/server/evolve_lesson.mbt:24-26`）——字段错配成立。
   「handler 未先 sync_db_lessons」是次要缺口（报告口径），修复时应一并处理。
3. **账本计数面已变 ⇒ cl7 依赖同批投影**：本轮已重投影并 PASS。**若他人再改账本而漏跑
   `python scripts/gen_plugins.py`，CI 的 cl7 必红**（AGENTS.md 提交门禁已载此律）。
4. **`moon fmt --check` 本机不可用（BUG-388）**：本轮未改 `.mbt`，格式门不涉；T0r123 的验收已写明改用
   `python scripts/check_fmt_gate.py`。
5. **BUG-652 修复触及生产路径**：`fb_txn` 是 file_binds 原子替换的唯一事务入口且被 `server.mbt` 直连，
   故 T0r123 的验收要求「同一连接后续读正常 + DELETE 不残留」，不只看 `fb_txn` 返回值。

---

## 五、后续建议

| 优先级 | 建议 |
|---|---|
| P0 | 执行 T0r123（BUG-652）；修完在账本加 `### FIXED(...)` 小记点名 BUG-652，并把抬头改 FIXED |
| P1 | BUG-653/654/655 三缺陷同根族（evolve 学习闭环数据可信度），建议**合并为一轮**修，共用一组白盒锁 |
| P1 | BUG-656/657 与既有 BUG-151 / BUG-461/462 同族，建议并入「后端语义一致性」专项 |
| P2 | rx-mbt BUG-5 在兄弟仓单独立单（rx-mbt 有自己的账本与提交流水线），本仓只保留依赖侧跟踪 |

---

## 六、超额内容

- **无**。本单严格限定为「入账 + 立 P0 修复单」，未顺手修任何源码，未做超范围重构。
- 唯一计划外动作：为确认漂移来源做了一次插件态 diff 诊断（`tempfile` 临时目录内重生成后逐文件比对），
  证明 cl7 漂移是**纯账本计数投影**（651→657）而非内容漂移，随后才重跑生成器——这是门禁纪律要求的必要步骤，非额外改动。

---

## 七、来源

| 来源 | 路径 |
|---|---|
| 发现真源 | `reports/2026-11-24-bughunter-selfhunt-findings-report.md` |
| 所属计划 | `fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`（P19） |
| 账本（本仓） | `memory/bugs.md` BUG-652 ~ BUG-657 |
| 账本（兄弟仓） | `E:/IDEProjects/AI/rx-mbt/memory/bugs.md` BUG-5（写入后 sha256 已与本地成稿核对一致） |
| 修复单 | T0r123（ns autoplan，level 6） |
| 验收工具 | `scripts/check_plugin_sync.py`（cl7）PASS rc=0；`gen_plugins.py` LEDGER_SUMMARY = `BUG-1~657 共 642 条入账：16 条待修 / 585 条已修 / 13 条重复并入 / 28 条误报` |
