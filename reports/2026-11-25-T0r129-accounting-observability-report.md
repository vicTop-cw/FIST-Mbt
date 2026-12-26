# T0r129「六：记账与观测」交付报告

- 任务：`T0r129`（ns `autoplan`，assignee `codeforce`，status 执行中）
- 计划真源：`fist-mbt/plan/active/2026-11-25-fist-auto-model.md:64-67`
- 验收判据（计划原文）：**状态面可读，含跳过原因字段**
- 执行口径：只读盘点 + 最小改动；不动选路策略（条目四的面）、不动工具数真源
- 执行时间：2026-11-25 20:40~20:42（本机）

---

## 一、结论

**已满足验收判据。** `scripts/fist_gateway.py` 的 `CompletionPool` 现在具备可读状态面，且含
**跳过原因字段**：

| 缺口 | 修前 | 修后 |
|---|---|---|
| 跳过原因 | 无字段 | `skip_reason`（每候选）+ `skipped`（顶层汇总：`{candidate, reason}`）+ `warnings` |
| 谁在轮转 | 只有 `cursor` | `cursor` + 每候选 `used` / `last_used`（UTC ISO） |
| token 记账 | 未落库到状态面 | `tokens_in` / `tokens_out` / `tokens_total` |
| 失败归因 | 只有 `fail_count` 计数 | `last_error` 文本 + 每次调用 `attempts[]` |
| 时间戳 | 无 | `stamped_at`（对齐 `model_router_status_impl`） |
| 凭据缺失被跳过 | 有 `continue` 但状态面看不见 | 记 `skip_reason=missing_env:<ENV>`、`skip_count += 1` |

顶层字段现为：`cursor` / `max_attempts` / `stamped_at` / `skipped` / `candidates` / `warnings`；
每候选：`id` / `kind` / `url` / `used` / `fail_count` / `cooldown_until` / `skip_reason` /
`skip_count` / `last_used` / `last_error` / `tokens_in` / `tokens_out` / `tokens_total`。

**定位**：本条目只做「确定性不可用」这一档跳过判定（声明的 env 凭据未设置），与 `complete()`
里既有的那条 `continue` 分支同源。busy / cooldown 过滤属**条目四**（T0r127，进行中）的
轮转策略面，本轮**有意不预支**其语义——否则两个任务会在同一段 `_pick_next` 上互相覆盖。

## 二、证据

### 2.1 修前状态（实测，非自述）

`git diff` 显示 `scripts/fist_gateway.py` 有 **494 行未提交 WIP**（工作项二/四所写，
`git log -S'CompletionPool'` 无命中 ⇒ 该骨架从未进过提交）。修前骨架逐字核对结果：

- `self.state[...] = {"id", "used", "fail_count", "cooldown_until"}` —— `cooldown_until`
  **只在初始化里出现一次**，全文再无写入点（`grep -n 'cooldown_until'` 仅命中 :192 与 `describe()` 的拷贝）；
- 无任何 `skip_reason` / `skip_count` / `last_used` / `last_error` / `tokens_*` 字段；
- `describe()` 只回 `cursor` / `max_attempts` / `candidates[{...}]`；
- `describe()` 的唯一暴露路径是**补全失败回执**里的 `fist_auto_status`
  （`scripts/fist_gateway.py` `_handle_real_completion` 的 502 体）；GET 面只有
  `/health` 与 `/v1/models` ⇒ 「一眼看出」在成功路径上无处可读。

### 2.2 本轮改动（仅 `scripts/fist_gateway.py`，`CompletionPool` 一段）

1. `__init__`：每候选状态补 `skip_reason` / `skip_count` / `last_used` / `last_error` /
   `tokens_in` / `tokens_out` / `tokens_total`（既有 4 个字段逐字保留，零回归）。
2. 新增 `_now()`（UTC `%Y-%m-%dT%H:%M:%SZ`，与 `model_router_status_impl` 的 `stamped_at` 同形）。
3. 新增 `skip_reason_of(backend)`：实时判定当前是否会被跳过并给出原因；只判
   `missing_env:<ENV>` 一档，与 `complete()` 的 continue 分支同源。
4. `describe()`：补 `stamped_at` / `skipped` / `warnings`；每候选加 `skip_reason`。
5. `complete()`：六个分支各补记账 —— 缺凭据（`skip_count += 1`、`skip_reason`、`last_error`、
   `last_used`）、HTTPError / network / non_json_body / upstream_error / 空正文（`fail_count += 1`、
   `last_error`、`last_used`）、成功（`used += 1`、`fail_count = 0`、清 `last_error`、写 token 三项）。
   **选路与返回契约一字未改**。

### 2.3 验证（实际运行读数）

编译与导入：`python -m py_compile scripts/fist_gateway.py` → **COMPILE OK**；`ast.parse` 通过。

合成用例（本地假上游，实测输出）：

```
=== 空池 ===
{"cursor": 0, "max_attempts": 1, "stamped_at": "...", "skipped": [], "candidates": [], "warnings": []}
complete on empty -> {"ok": false, "error": "无可用补全候选（未配置 --complete-backend）", "attempts": []}

=== 缺凭据候选 ===
top keys: ['candidates', 'cursor', 'max_attempts', 'skipped', 'stamped_at', 'warnings']
skipped: [{"candidate": "trae", "reason": "missing_env:FIST_AUTO_TRAE_KEY"}]
after  : skipped= [{"candidate": "trae", "reason": "missing_env:FIST_AUTO_TRAE_KEY"}]
state(nok): {"used": 0, "fail_count": 1, "skip_reason": "", "last_used": "2026-11-25T12:41:36Z",
             "last_error": "network: URLError: ...", "tokens_*": 0}

=== 成功路径（假上游返回 usage 11/7/18）===
ok: True | content: '真回答'
cursor: 1 | skipped: [{"candidate": "skipme", "reason": "missing_env:FIST_AUTO_SKIP_KEY"}]
 good  {used:1, fail_count:0, skip_reason:'',           last_used:'2026-11-25T12:41:49Z', tokens_in:11, tokens_out:7, tokens_total:18}
 skipme {used:0, fail_count:0, skip_reason:'missing_env:FIST_AUTO_SKIP_KEY', tokens_*:0}
```

判据侧未受影响：`python scripts/check_tools_sync.py --selftest` → **SELFTEST PASS，rc=0**（工具数真源未动）；
`git diff --stat` 确认本轮只落在 `scripts/fist_gateway.py`（工作树另有他方 WIP，**未清理、未覆盖**）。

## 三、分析

1. **为什么复用既有 `continue` 分支而不新造判定**：`complete()` 里「env 凭据未设置 ⇒ 跳过该候选」
   已经是既成事实的选路行为。观测面若另立一套判定，必然与真实选路漂移（本仓反复吃的
   「同一规则多份实现」亏）。把原因从这条既有分支里"读出来"，是唯一不会漂移的做法。
2. **为什么不判 busy/cooldown**：计划条目四的验收明列「跳过 busy」「跳过 cooldown」，
   那是 `_pick_next` 的过滤职责，归 T0r127（进行中，`claimed @ 2026-11-25T12:35:16Z`）。
   同文件在 20:38 仍被他方写入 ⇒ 并发改 `_pick_next` 会互覆。**观测面只需保证**：
   条目四落地后，`skip_reason_of` 的一个枚举值换成它的过滤结论即可（形状已留好）。
3. **`cooldown_until` 仍为空串**：这是**如实反映现状**——修前它就从不被写入，本轮未伪造一个
   不存在的冷却机制。条目四若引入冷却，写入点应与其过滤同批落地（否则状态面会说谎）。
4. **token 是准入辅助不是计费真源**：裁决 A4 已定，`used` 不作计费依据；此处 `tokens_*`
   同样只作可观测面，真实计量另立。注释与代码都未宣称「省积分」。

## 四、缺口与风险

| # | 缺口 / 风险 | 影响 | 处置建议 |
|---|---|---|---|
| G1 | 状态面无独立 GET 路由：成功路径下要读状态面只能靠失败回执 | 「一眼看出」打折 | 建议后续（或条目五 T0r128）加 `GET /v1/complete/status`，与 `/health` 同免认证口径；本轮未加是为了不与他人在飞的路由改动互覆 |
| G2 | 记账仅存内存，进程重启即清零 | 长周期统计缺失 | 需落库时另立（动 schema / 注册表），不在本条目最小面内 |
| G3 | `cooldown_until` 字段仍在但恒空 | 可能被误读为「有冷却」 | 建议在条目四接冷却时同步写入；本条已在报告点名，未擅自填值 |
| G4 | `scripts/fist-gateway.py`（51,135 B / 1,036 行，14:33）与 `scripts/fist_gateway.py`（68,978 B / 1,408 行，20:38）并存 | 同名两文件，入口指向哪一份未在本条核实 | 建议收口方确认唯一入口，另一份移入 `deprecated`（本条目不处置） |
| G5 | 本轮改动位于**他方未提交 WIP 之内** | 无法单独提交（提交即带走 494 行他人改动） | 按提交纪律本就不该由我提交；交回复口方随其批次落盘，本报告为凭据 |

## 五、建议入档位置

- 计划验收：`fist-mbt/plan/active/2026-11-25-fist-auto-model.md:64-67` 条目六标记完成（由收口方勾）。
- 账本：`memory/bugs.md` 增一条「fist-auto 补全池记账字段面」的记录，指向本报告与 G1/G3。
  ⚠️ 若落 `memory/bugs.md` 或任何计数面 ⇒ **同批跑 `python scripts/gen_plugins.py`**（AGENTS.md 强制）。
- 代码：改动随工作项二/四的收口提交落 `scripts/fist_gateway.py`（本轮不单独提交，见 G5）。
- 报告：本文件 `reports/2026-11-25-T0r129-accounting-observability-report.md`。

## 六、产出物路径清单

| 路径 | 性质 |
|---|---|
| `scripts/fist_gateway.py`（`CompletionPool`，约 :209-330 与 `complete()` 各分支） | 代码改动（在他方 WIP 内，随其提交） |
| `reports/2026-11-25-T0r129-accounting-observability-report.md` | 本报告 |

## 七、来源

- 计划：`fist-mbt/plan/active/2026-11-25-fist-auto-model.md`（条目六、裁决 A1-A4）
- 任务卡：`.fist-mbt/data/autoplan.db` `tasks` 表 `T0r129`（status 执行中，assignee codeforce）
- 参照面：`src/server/model_router_ops.mbt`（`model_router_status_impl` 的 `status`/`state_path`/`exists`/`stamped_at`/`warnings`）
- 相邻条目：`reports/2026-11-25-fist-auto-design-report.md`（一）、`reports/2026-11-25-T0r126-candidate-pool-assembly.md`（三）
