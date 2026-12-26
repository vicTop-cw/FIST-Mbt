# T0r114 复测与门禁报告（清扫后）

- 执行身份：xiaoquan · 日期：2026-11-25 · 范围：只读盘点 + 门禁复测，零业务改动

## 结果摘要

### du 复测（主要目录）

| 目录 | 体积 |
|---|---|
| `_build/` | 433M |
| `.fist-mbt/` | 390M（任务池数据面，属正常库容） |
| `.mooncakes/` | 19M |
| `scripts/` | 7.4M |
| `src/` | 5.8M |
| `docs/` | 1.5M |
| `plugins/` | 367K |
| `target/` | 15K |

（全仓 du 单次扫 60s 超时，改限定主要目录口径；`node_modules` 不存在。）

### 门禁 `python scripts/fist_gate.py`

- **FAIL merge_markers（1 处）**：非真实冲突标记。委托的
  `scripts/blackbox/check_merge_markers.py` 报
  「L1 有 5 个跟踪文件读不到 ⇒ 判据输入面不完整」——5 个文件在工作树被删
  （`git status` = ` D` 未暂存，本次任务前已存在）：
  `_mcp_tools.txt`、`docs/plans/2026-10-26-4pools-rhop-roadmap-proposal.md`、
  `docs/plans/2026-11-18-owner-directive-execution.md`、
  `pipeline_tick_cron.py`、`watchdog_tick_cron.py`。
  跟踪面 `git grep '^<<<<<<< '` 零命中 ⇒ 判据红根因是**预存删除造成输入面不完整**，不是标记残留。
- PASS fmt / build / ps_encoding / store_path / whisperer（含 14 格 selftest 全绿）。

## 缺口与风险

- 门禁在他人 WIP 收口（删除落库或恢复）前会持续红在 merge_markers 一格；
  按「不动他方改动」纪律未代为暂存/恢复。
- 本报告不宣称 5 项删除是否应提交，归属其原作者。

## 后续建议

1. 5 个被删文件的归属 agent 收口时同批 `git commit -- <明确路径>`，门禁即回绿。
2. `.fist-mbt/` 390M 增长趋势值得单独关注（任务池台账体量）。

## 资源消耗

- 会话内 1 次超时重试（全仓 du）、门禁 2 跑、判据源码只读数处。
