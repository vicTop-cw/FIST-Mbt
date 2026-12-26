# T0r119 扩面狩猎一轮 · 汇报

- 日期：2026-11-25
- 执行身份：codearts（ns=autoplan）
- 任务定义：`.Fist-Mbt/data/autoplan-plans.json` P19「扩面狩猎一轮」；计划全文 `fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`
- 终审口径：本报告由执行 agent 自审后提交，验收权归 human_steward

---

## 1. 结果摘要

| 缺口 | 结论 | 产出 |
|---|---|---|
| P19-3 `src/engine/engine.mbt` 全量状态机非法转移 | **1 条新缺陷 HUNT-119-A（中危）+ 1 条恒绿锁孔** | `reports/2026-11-25-T0r119-engine-statemachine-hunt.md` |
| P19-4 `src/engine/engine_rsv.mbt` challenge-nonce-verdict 链 | **负结论**，4 条候选逐条否决 | `reports/2026-11-25-T0r119-rsv-nonce-hunt.md` |

### 主发现 HUNT-119-A

父任务不处于可 execute 态（实测「待验收」）时，**最后一个子任务的 `verify` 静默丢掉向上归并**，
并把 `submit` 的迁移错误当成工具错误回给调用方：叶子已落「已完成」、父仍停原态且 deliverable 未变。

- 证据：JSON-RPC 原文 `{"code":-32000,"message":"非法迁移: submit 要求状态 [执行中]，当前是 [待验收]"}`；
  `kid final status = 已完成 completed_by=human_steward` / `parent final status = 待验收 deliverable='父自述交付'`。
- 根因：`src/engine/engine.mbt:1003-1006` 的 `match parent.execute() { Ok(x)=>x; Err(_)=>parent }`
  静默回落 ⇒ L1024 `pe.submit()` 在原态上必失败 ⇒ L1036 `Err(e) => Err(e)` 冒到 MCP 层。
- 对照格：case C（父停「拆分中」）归并正常 ⇒ 非普遍回归。
- 排重：BUG-184（TOCTOU/CAS）、BUG-59（提升后交付物为空）均**未覆盖**本形态。

### 附带缺口

`src/engine/engine_promote_r6_test.mbt` 的 `p6_finish_leaf` 用 `ignore(e.verify(...))` 丢弃返回值
⇒ 该形态下测试恒绿。本轮实跑 `python scripts/moon_test_env.py --target js src/engine` = **407/407 passed**，
缺陷仍在 ⇒ 锁孔实证成立。

## 2. 资源消耗

- 探针脚本 1 份（`.fist-mbt/tmp/hunt_r119_probe/probe_state.py`，cases A/B/C/D），隔离库 4 个文件，全部落在 `.gitignore` 覆盖的 `.fist-mbt/` 下。
- 读取：`engine.mbt` 关键切片、`engine_rsv.mbt` L60-839 全链、`core_task.mbt` L630-1009、`store_challenge.mbt`、`auth_mode.mbt`、`server.mbt` 若干 handler。
- 运行：JS 产物 + STDIO JSON-RPC 驱动 4 次探针；`moon test --target js src/engine` 1 次。
- 子代理：4 次派发全部 ProviderError 零产物 ⇒ 降级自做（已在日志记为方法学注记）。

## 3. 任务分配记录

| 项 | 状态 |
|---|---|
| engine 状态机狩猎（我亲自执行） | 完成 |
| rsv nonce 链狩猎（我亲自执行） | 完成（负结论） |
| 子代理 4 路 | 全部中断，改由本人收口 |

## 4. 遗留风险

1. **HUNT-119-A 未修**（红线只读）：任何「父先自行执行并提交、再等子任务」的拆解树都会触发；自动归并链断裂且报错不指向真因。
2. 恒绿锁仍在仓库里 ⇒ 后续轮次可能重复「以为有覆盖」。
3. case D（父处已暂停/已打回/已归档三态矩阵）**未跑成**（脚本顺序挡住 `pause`），触发面矩阵不完整。
4. 子代理通道不可用属环境面问题，本轮影响效率不影响结论。

## 5. 后续建议

1. 将 HUNT-119-A 入账（新号从 BUG-658 起），并把 `engine_promote_r6_test.mbt` 的 `ignore` 一并改为断言 `Ok`——两件事同一笔。
2. P19 把缺口 4 标为「已扫 · 负结论」，避免下轮重复投入。
3. 若采纳修法方案 1（幂等分支），建议同批补「父处三态 × 叶子数 N」的白盒矩阵。
4. 下一轮派发前先探测子代理可用性，避免 4 次空转。

## 6. 超额内容

- 无超出「只读盘点 + 最小改动」红线的动作；未改任何 src / `.git` / `moon.mod`，未跑 `gen_plugins.py`。
- 唯一一次写 src 邻近面是备份 `src/engine/engine.mbt.bak` 到 `.fist-mbt/tmp/`（**不在 src 目录内**），src 未被修改。

## 7. 来源

- 任务定义：`.Fist-Mbt/data/autoplan-plans.json`（T0r119 / P19 items）
- 计划：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`
- 上一轮基线：`reports/2026-11-24-bughunter-selfhunt-findings-report.md`
- 取证：本报告 §1 所列实测读数，探针脚本可复跑
