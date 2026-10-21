# 2026-10-20 · slave/misc/plugin-state-sync · cl7 插件态收口报告

## 结果摘要

把两条恒红的 cl7 守卫（`gen_plugins --check`、`check_plugin_sync`）转到绿，修法就是判据 FAIL 末行写明的处置：重生成四宿主插件态。

| 项 | 基线（`34ce658`） | 本单 |
|---|---|---|
| `gen_plugins.py --check` | rc=1，13 份"内容不一致" | rc=0，`OK 插件态与真源一致（170 工具 / v0.3.9）` |
| `check_plugin_sync.py` | rc=1，J1 漂移 + J4 两处版本未声明 | rc=0，`PASS 插件态一致：4 宿主 / 64 个生成文件 / 170 工具 / v0.3.9` |

分支 `slave/misc/plugin-state-sync`，基点 `34ce658`（= gitcode/master tip）。提交面：13 份 `plugins/` 生成件 + `memory/bugs.md`（BUG-337）+ `memory/2026-10-20.md` + 本报告。

## 证据

改动全部是生成器输出，逐行核对 31 增/31 删，只有两类投影：

- 版本：`0.3.8` → `0.3.9`。出现面 = `plugins/claude/.claude-plugin/plugin.json`（`"version"` + description）、`marketplace.json`、四宿主 `skills/fist-mbt/SKILL.md` 与 `skills/fist-commander/SKILL.md` 的头注释 `host=<x> tools=170 version=<v>`、`plugins/README.md`（`.mcp.dev.json 为准（170 工具 / v<ver>）`）、三宿主 `INSTALL.md`、`deepseek-harness/instructions.append.md`。真源是 `moon.mod:14`。
- 台账计数：`BUG-1~323 共 323 条入账：12 条待修 / 290 条已修 / 10 条重复并入 / 9 条误报` → 本单追加 BUG-337 后为 `BUG-1~337 共 324 条：10 待修 / 293 已修`。真源是 `memory/bugs.md` 条目抬头状态。
- 工具数 `170` 基线与真源一致，**不是**漂移项（`check_tools_sync` 单独锁这一格，本分支读数仍 PASS）。

对照实验（顺序依赖，三个读数都在本机取到）：仓库里已提交的投影是 `共 323 条：12 待修 / 290 已修`（旧状态计数）；本分支**追加台账前**重生成得到 `共 323 条：10 待修 / 292 已修`（BUG-322/323 在 master 上已转 FIXED）；**追加 BUG-337 之后**重生成得到 `共 324 条：10 待修 / 293 已修`，此时 `--check` rc=0。反过来（先重生成、后追加）`--check` 就会以 323/324 之差红在自己身上——最终提交面取的是第三个读数。

## 分析

- 这一格的性质不是"有人忘了同步"，而是**投影与真源之间的耦合是持续的**：插件面把 `moon.mod` 的版本和 `memory/bugs.md` 的状态计数都编成了文本。版本那一格只在发版时漂，计数那一格在**每一次台账追加**时漂。所以任何"只动台账"的 PR（本仓库的常态：修一个 bug 就追加一条）合入后，cl7 必然重新变红，除非那个 PR 自己带一次重生成。
- 因此本单的合并语义要看清：它绿的是"当下这一格"，不是"以后都不红"。要让它最终有效，合并顺序必须是「台账类分支先合 → 插件态收口最后合」；否则先合本单、再合任一条台账分支，J1 会立刻回来。
- 判据本身可以做得更省人（写进 BUG-337 note，属主机决策）：CI 从"`--check` 比对"改成"重生成 + `git diff --exit-code`"，把同步责任从每个 PR 作者身上移到流水线；或者干脆把计数投影摘出插件面，只保留版本投影——宿主真正需要对齐的是版本与工具清单，台账计数只是给人看的摘要。

## 任务分配记录（金条四）

- 指挥官亲自做：守卫普查、误跑的自伤面归零（`git checkout -- plugins/`）、基线读数取证、顺序依赖对照实验、生成件差异逐行核对、账本与本报告。
- 本单是纯机械同步（不写代码、不改判据），未下发子代理。
- 不可逆面：合并与排序决策留给用户；本单不碰 `plugins/` 外的任何真源文件。

## 资源消耗

- 生成器 3 次调用（误跑 1、基线对照 1、最终 1）+ `--check` 4 次 + `check_plugin_sync` 2 次；守卫普查循环 1 轮（18 个静态判据）。
- 未跑 `moon check` / `moon test`：本单零 MoonBit 改动，本机编译面仍物理不可用（BUG-329）。

## 遗留风险

1. 本单不使整条 CI 变绿：`check_release_asset_names` 与 `check_entry_paths` 在**本分支仍 rc=1**（修法在姊妹分支 `slave/docs/asset-name-and-sop-entry`，BUG-335/336，本单刻意不携带文档改动）；`check_doc_surface`（USAGE 版本，归在飞 BUG-326）、`check_scripts_index`（归在飞 BUG-327）、`check_test_sync`（本机无法解析测试总数，需 `moon test` 日志）、`check_skill_inject`（`evolve_artifacts` 表空 ⇒ FATAL，需运行态数据）同样仍红。本单绿的只有 cl7 那两支。
2. **合并顺序风险**：三条在飞分支（doctor 线、文档线、本单）都新建 `memory/2026-10-20.md` ⇒ 拼接式冲突；插件态收口应最后合。`memory/bugs.md` 号段已互斥（331–334 / 335–336 / 337），内容不冲突，只可能落在同一追加点上。
3. 过程自伤面已归零但值得留字：守卫普查循环里"先 `--check` 再 plain 兜底"的写法，对带副作用的生成器等等于真的重生成一次。本单已把这条写进日志教训，后续普查一律显式只读。

## 后续建议

- 若主机认可，把 CI 的 cl7 一步改成"重生成 + `git diff --exit-code`"（或加一个 `make plugins` 的前置钩子），让这一格不再依赖每个 PR 作者的记忆。
- 文档面（`slave/docs/*`）与代码面（`slave/fix/*`）合完后，再合本单；若嫌反复重生成麻烦，也可以在合并流水线里由最后一次合入触发重生成。
- 本机要恢复完整闭环（`moon build` / `moon test` / 从源码构建 `fist-mbt`），需要主机侧补 `~/.moon/lib/core` 的根 `moon.pkg` 与 `bundle/core.core`，或把工具链钉回可用版本；这一步不在副机权限面内，也是"构建命令自我迭代"这条目标当前唯一实打实的阻塞面。

## 超额内容

- 无代码面扩张：本单只落 13 份生成件，未顺手改判据、未改真源、未重命名。
- 多做的一格是"顺序依赖对照实验"（同一发提交里 `--check` 在"先追加"与"先生成"两种顺序下的不同读数），因为它决定了合并顺序建议，不是可选修辞。

## 来源

- 判据读数：本机 2026-10-20，`python scripts/gen_plugins.py`、`python scripts/gen_plugins.py --check`、`python scripts/check_plugin_sync.py`、`python scripts/check_tools_sync.py`。
- 真源：`moon.mod:14`（0.3.9）、`memory/bugs.md`（条目抬头状态计数）、仓库根 `.mcp.dev.json`（启动参数与 170 工具面）。
- 成因提交：`8052e67 chore(release): bump version 0.3.8 -> 0.3.9（三处真源同步）`（未带插件态）。
- 账本：`memory/bugs.md` BUG-337（FIXED + 证据注）；承前 BUG-322/323（转 FIXED 造成计数漂）、BUG-326 / BUG-327 / BUG-329（在飞与阻塞面）。
