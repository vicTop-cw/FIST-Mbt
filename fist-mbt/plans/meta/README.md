# `fist-mbt/plan/meta/` — 元计划（P12 目标注册表）

跨计划的**意图连续性**决策层：每个目标一个 YAML，patrol 直接加载做覆盖对表。
与接力棒正交——接力棒解决执行连续性，这里解决意图连续性。

真源：`fist-mbt/plan/draft/2026-11-25-meta-plan-layer.md`（P12 设计）。

## 位置与读写权

| 项 | 口径 |
|---|---|
| 位置 | `fist-mbt/plan/meta/<goal_id>.yaml`（公开侧，随主仓走） |
| 唯一读取方 | `scripts/_bughunt_patrol.py` 的 `load_meta()` / `draft_draft_goal()` / `meta_reconcile()` |
| 写入权 | **人 / 管家显式写**；执行 agent 禁止改本目录（单向派生红线） |
| patrol 写动作 | 只有「落 draft 计划」一种，产物进 `plan/draft/`，从不改本目录任何文件 |

## Schema

```yaml
goal_id: <小写连字符>          # 必填·全目录唯一
title: <一句话目标名>           # 必填
status: active                 # 必填·active | saturated | retired
derived_from: [<计划slug/任务id>] # 必填·上游依据，无则 []
retired:                       # 可选·{reason, retired_at}
children:
  plans: [<计划slug>]
  tasks: [<task_id>]
priority: 高                    # 对齐池内口径：高/中/低
vision: <一句话泛化目标>
acceptance:                     # 必填·逐条可判定（含可观测证据措辞）
  - <…>
notes: <可选>
```

骨架示例见 `_schema.example.yaml`。它**不是真目标**：文件名不以 goal_id 命名，且
`status: retired` + `retired.reason` 自陈模板身份 ⇒ `load_meta()` 仍会校验它的字段合法性，
但 `meta_reconcile()` 的 active 过滤会排除它，**不会给骨架自动起草 draft**
（否则模板自己产垃圾计划）。新目标请新建 `<goal_id>.yaml`，不要复制本文件的 `goal_id`。

## 校验口径（实现即契约）

- `load_meta()` 硬校验 `goal_id` / `title` / `status` 三字段，缺一即抛错报红，**不静默跳过**；
- 顶层必须是映射；同 `goal_id` 多文件即冲突，报出来；
- `status != active`（saturated / retired）的目标不参与覆盖对表；
- `acceptance` 每条必须可判定，否则视为非法。

## 何时新建目标

- 有明确的**跨计划意图**需要被持续追踪（单计划内的事不进这里）；
- 能写出 ≥1 条可判定的 `acceptance`，且 `derived_from` 指向真实存在的计划/任务；
- 新增时在 `notes` 写理由（不设上限，但防无限膨胀）。

## 退役流程

1. 确认 `acceptance` 全部满足、且无派生活跃计划（patrol 会提示 `candidate_saturated`）；
2. 由人 / 管家把 `status` 改为 `saturated`（完成）或 `retired`（废弃），并填 `retired` 块说明原因；
3. **只改状态，不删文件**——历史留痕比对表更有用；
4. 退役后该目标自动退出对表面，不再产生新 draft。

## 硬规则

- **不自动 finalize**：本层只产 draft，入池必须经人 / 管家显式过闸；
- **单向派生**：元计划 → 计划 → 任务，执行层状态不回写污染本目录；
- **去重**：同 `goal_id` 已有未 finalize 的 draft 时，patrol 幂等跳过，不重复产。
