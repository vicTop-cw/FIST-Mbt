# T0r156 不合规清理 · 删除清单合规核查报告

- 日期：2026-11-26 · 核查人：human_steward（agentcode 会话）· 依据：`fist-mbt/plan/draft/2026-11-23-fist-project-dev-standards.md` §2.1/§3
- 背景：T0r156 会话（codearts）按任务卡执行清理，于 14:50–15:38 间在工作树产生 **5 处删除**，随后被模型限流（5h 窗口耗尽，约 17:38 恢复）中断，**未落清理报告**。本报告对已发生的删除逐条做合规判定。

## 结论摘要

**5 处删除全部判定为合规，内容零丢失，无需回滚。** 理由：① 均有《规范》条款或既有收编任务依据；② 每处删除对象在备份目录或目标位置留有同内容副本（可完整恢复）；③ 两处 cron 脚本删除后其职能已由 `scripts/fist_gateway.py` 内置 `watchdog_tick`/`pipeline_tick` 承接，计划任务动作为 gateway 调用而非独立脚本。

## 逐条判定

| # | 删除对象 | 依据 | 副本留存 | 判定 |
|---|---|---|---|---|
| 1 | `_mcp_tools.txt`（根） | §2.1 根目录定员仅入口面固定名文档 | 备份 `.Fist-Mbt/tmp/t0r102/_mcp_tools.txt` | 合规 |
| 2 | `docs/plans/2026-10-26-4pools-rhop-roadmap-proposal.md` | §2.1 计划只进公开侧 `plans/` | **已迁** `fist-mbt/plan/done/同名.md` | 合规（搬迁非删除） |
| 3 | `docs/plans/2026-11-18-owner-directive-execution.md` | 同上 | 备份 `.Fist-Mbt/tmp/t0r102/docs/plans/同名.md`；另存 `docs/owner-directive-execution.md` | 合规 |
| 4 | `pipeline_tick_cron.py`（根） | §2.1 散脚本归位；旧外部驱动已被 gateway 内置 tick 取代 | 备份 `.Fist-Mbt/scripts/pipeline_tick_cron.py` | 合规 |
| 5 | `watchdog_tick_cron.py`（根） | 同上 | 备份 `.Fist-Mbt/scripts/watchdog_tick_cron.py` | 合规 |

### 脚本删除的机制替身（实测）

- `scripts/fist_gateway.py:567` 自带 `watchdog_tick()` 方法、`:601` 自调用；`e2e_acceptance_recheck.py:612,615` 经 gateway 工具面调 `watchdog_tick`/`pipeline_tick`。
- 现行计划任务动作全部指向 gateway/wrapper（`seekmoon_patrol_hidden.vbs`、`explore_watchdog_hidden.vbs`、mcp-watcher `watch_daemon.vbs`），**无一指向被删的两个 cron driver**。
- ⇒ 删除不造成机制真空。

## 遗留未完成项（限流所致，需续做）

1. **根目录临时物**：`server.log`、`t152.json`、`tmp_tools.json`、`.aider.chat.history.md` 等仍在根目录，按 §2.1 应清入 `.fist-mbt/tmp/`（T0r156 会话日志已定位到此集合，未及处置）。
2. **报告命名**：`fist-mbt/reports/` 两份历史报告缺 `-report` 后缀，待按 §3 命名规则修正。
3. **清理报告本体**：即本报告补齐留档。

## 风险与边界声明

- 备份目录 `E:/IDEProjects/AI/_bak/FIST-Mbt-20261126/` 全程只读未动。
- 本报告不改变工作树任何字节；未提交、未推送任何改动。
