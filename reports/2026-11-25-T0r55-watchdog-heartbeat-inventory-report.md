# T0r55 · watchdog 心跳化：只读盘点 + 最小落地设计（45 分钟档，D4=A）

> 任务：`watchdog_tick 扫 RUNNING 长程任务 → 唤醒 → resume → 执行一步 → checkpoint`（45 分钟档，D4=A）
> 约束：只读盘点 / 最小改动；产出物写明路径。
> 日期：2026-11-25 · 执行：AtomCode（FIST 任务池 autoplan）

## 1. 结论（一句话）

心跳化的**目标语义**已可精确落图，但按提案 §3 的显式串行依赖（P0→P1→P2）与 §7「规则先于授权」教训，
**本轮不改 watchdog_tick 代码**：P1 guard（预算熔断 + 幂等键）尚未落地，此时让 watchdog 自动
resume→执行一步等于无护栏自动化；本轮交付**盘点 + 可直接施工的最小设计**，代码改动留 P1 落地后的修复单。

## 2. 盘点（真源逐条核过，非转述）

### 2.1 已有资产

| 资产 | 路径 | 现状 |
|---|---|---|
| 看门狗单入口 | `src/ops/ops_watchdog.mbt`（`watchdog_tick`，全读） | 已有：heal 回滚（固定 timeout / phi_gate）、自动续轮、autodispatch、mode 模板。**无任何 longrun 分支**——扫到「执行中/已领取/拆分中」只记 active，不唤醒、不续接 |
| longrun P0 | `src/longrun/longrun.mbt` | `checkpoint`（整包快照 D1=A，`fist-longrun-checkpoint-v1` 信封）/ `resume`（`resume_target_status` 状态机：已暂停/执行中/已领取→已领取）已落地；wbtest 含变异对照（`src/longrun/longrun_wbtest.mbt`） |
| MCP 工具 | `src/server/server.mbt` 注册 | 仅 2 个：`fist_longrun_checkpoint` / `fist_longrun_resume`（见 `docs/AGENTS-mcp-inventory.md` §长程接力）。baton/guard/start/handoff 未落地 |
| store 四列 | `checkpoint_path` / `last_baton` / `budget_used` / `idempotency_keys` | 已由 `ensure_task_columns` 幂等加列 |
| 心跳面 | `heartbeat_index`（ops_watchdog.mbt:138）+ `heartbeat_history` 表（R90） | watchdog_tick 判活数据源已齐 |
| 提案真源 | `docs/proposals/2026-11-22-longrun-upgrade-proposal.md`（方案 C；D4=A 45 分钟档默认维持）+ 计划草稿 `fist-mbt/plan/draft/2026-11-22-longrun-baton-p0.md` | P0 ✓（T0r53）→ P1 guard（未落地）→ P2 心跳化（本单） |

### 2.2 缺口（心跳化落地前必须补齐的）

1. **P1 guard 未落地**（提案 §6：P1 是 P2 前置）：无预算熔断/失败比例阈值时，watchdog 自动
   resume→执行一步→checkpoint 是无护栏无人值守自动化，Loop 失控即烧 token（提案 §7 护栏教训原文）。
2. **cron 执行器不存在**：提案点名的 `watchdog_tick_cron.py` / `execute_cron.py`（45 分钟档）
   与 `longrun_cli.py` 在 `scripts/` 下**均未落地**（glob 实证 0 命中）。
3. **watchdog_tick 无 longrun 视角**：现有 active 分类（ops_watchdog.mbt:303-311）不区分
   「长程任务（有 checkpoint_path/last_baton）」与普通在途任务。

## 3. 最小落地设计（P1 落地后的施工图，本轮不动代码）

**新增可选分支 `longrun_heartbeat=true`（默认 false 零回归，沿 phi_gate/autodispatch 先例）：**

1. **扫**：active 分类处增加判定——`执行中/已领取` 且 `checkpoint_path != ""`（长程任务标记），
   收集为 `detail.longrun.running_ids`（纯读，不改变既有 action 语义）。
2. **唤醒/续接**：对每条调用引擎侧 `fist_longrun_resume` 同款裁决（`resume_precheck`：
   状态合法 → 快照存在），结果并入 `detail.longrun.resumed`；不合法只点名不静默。
3. **执行一步**：watchdog_tick **不亲自执行**（金条四：不亲力亲为）——回执
   `detail.longrun.wake[]` 给出 baton（`last_baton`）与建议命令（`scripts/longrun_cli.py` 的
   checkpoint 子命令），由外部 cron 执行器（45 分钟档调用方）接棒跑一步。
4. **checkpoint**：执行器跑完一步后走既有 `fist_longrun_checkpoint` 落快照 + baton 更新；
   watchdog 下一拍从 1. 重新观察——心跳闭环由此成立，watchdog 自身保持「心跳 + 编排」不越界成执行器。
5. **节拍**：D4=A 维持 45 分钟唤醒（timeout_sec=2400 留 5 分钟余量，同 templates 口径）；动态唤醒留 P2 优化不立项。

**改动面预估**：`src/ops/ops_watchdog.mbt`（+~60 行分支）+ `src/ops/ops_watchdog_*_wbtest.mbt`
（+4 格：扫/续接拒/无标记零回归/变异对照）+ server 描述同步 + `docs/AGENTS-mcp-inventory.md` 一行。

## 4. 风险与边界

- 无 guard 前不合并任何自动执行路径（本单红线）。
- `watchdog_tick` 回执结构向后兼容：新增字段只进 `detail.longrun`，顶层 action 五态不变。
- 提案 §7 的显式串行约束（同一时间一个会改代码的 Loop）在心跳化实现轮必须落成断言/锁，不是注释。

## 5. 本轮产出物与路径

| 产出 | 路径 |
|---|---|
| 本报告（盘点 + 设计） | `reports/2026-11-25-T0r55-watchdog-heartbeat-inventory-report.md` |
| 代码改动 | 无（按「只读盘点/最小改动」约束 + P1 前置未满足，零代码写入） |
