# 2026-10-20 · slave/docs/asset-name-and-sop-entry · 分发文档同步报告

## 结果摘要

一发提交修掉两条**判据恒红**的文档脱同步，两条判据由红转绿，判据自身的 selftest 仍全绿：

| 单 | 文件:行 | 改动 | 判据 |
|---|---|---|---|
| BUG-335 | `README.md:141` | `fist-mbt-js-v0.3.8.zip` → `fist-mbt-js-v0.3.9.zip` | `check_release_asset_names` R13 |
| BUG-336 | `docs/SOP.md:44` | `_build/js/debug/build/cmd/main/main.js` → `.../cmd/cli/cli.js` | `check_entry_paths` R1 |

分支 `slave/docs/asset-name-and-sop-entry`，基点 `34ce658`（= gitcode/master tip）。提交面：`README.md`、`docs/SOP.md`、`memory/bugs.md`、`memory/2026-10-20.md`、本报告，共 5 份，无代码面改动。

## 证据

基线取证在**一次性 worktree** 上做（`git worktree add --detach temp/wt-base 34ce658`，用完 `git worktree remove`），不动工作树，因此"改前红在这一行"是可复算的读数而不是回忆：

- 基线：`check_release_asset_names` ⇒ `R13 README 的资产名版本字面量 fist-mbt-js-v0.3.8.zip ≠ moon.mod 的 "0.3.9"` / `FAIL 发布资产名/安装器版本真源不一致` / rc=1（违例仅 1 格）。
- 基线：`check_entry_paths` ⇒ `入口清单：cmd/cli, cmd/main｜发布 cmd/cli｜退役 cmd/main｜扫描面 200 份` / `R1 docs/SOP.md:44 引用退役入口 cmd/main` / `FAIL 现状面仍有 1 处违例` / rc=1（违例仅 1 格）。
- 改后：两判据 `PASS` rc=0；`check_release_asset_names --selftest` ⇒ `SELFTEST OK（… R13×2 …）` rc=0；`check_entry_paths --selftest` ⇒ `SELFTEST OK（8 格）` rc=0。变异格仍必红 ⇒ 绿是真绿，不是把判据改松。
- 溯源：资产名真源 = `.github/workflows/release.yml:93,98` 的 `fist-mbt-js-v${version}.zip`（version 取 `moon.mod`，当前 `0.3.9`）；发布入口真源 = `scripts/blackbox/build_release.ps1:15` 的 `moon build --target $target cmd/cli`。
- 成因取证：`c434a5c fix(docs): README 离线线的资产名版本字面量 0.3.6→0.3.8` 已修过同一格；`8052e67 chore(release): bump version 0.3.8 -> 0.3.9（三处真源同步）` 只同步 `cmd/cli/help_topics.mbt`、`moon.mod`、`src/server/server.mbt`，未带 `README:141`。

## 分析

- BUG-335 的价值不在那一个数字，而在它暴露的**复发结构**：版本号字面量实际有第四处落点，而 bump 提交自我描述为"三处真源同步"。判据 R13 是这一族的守门人（R1 只扫安装器、J4 只认 `@x.y.z`，正文裸字面量原本无人认领），所以只要判据还在跑，这个结构缺陷每发一版就会红一次——修数字治不了它。
- BUG-336 两条危害线都在源码头对得上：发布流程下 SOP 那条路径**不会存在**（只 build cmd/cli），手动喂给 `scripts/patch_esm_main.py` 会撞它 `:58-59` 的 `FileNotFoundError`；若操作者跑过全量 build 让它存在，SOP 就会**静默地**把人引到不发布的那棵树——`cmd/main/main.mbt` 全文 6 行、主体只有 `@lib.run_server()`，Doctor 等子命令派发在 `cmd/cli/main.mbt:48`，于是装出来的东西连 `fist doctor` 都没有。第二种比第一种贵：它没有报错。这正是 BUG-93 立 R1 的原委。
- `patch_esm_main.py:6` 的 docstring 也写 `cmd/main`，但 R1 对"只改注释"专门配了不误红的格子（BUG-118），而该脚本 `:51` 的手动示例早已是 `cmd/cli/cli.js`、缺省路径走 `_find_executable_js()` 自动扫描。所以本单不碰它——判据不红、行为不依赖退役入口，改它只是噪音。

## 任务分配记录（金条四）

- 指挥官亲自做：意图与分流、基线取证设计（worktree 而不是改树）、两处判据读数复核、bugs.md 账本撰写与合并顺序判断。
- 本单为单文件级文档改动，属"轻任务"直改直验，未下发子代理。
- 不可逆面：合并、推送 tag、重生成插件面均不在本单执行范围，只给方案。

## 资源消耗

- 工具链：Python 守卫 6 次调用（2 判据 × 现状+selftest）+ 基线侧 4 次 + `gen_plugins --check` 2 次 + 1 次 diff；`git worktree` 建/销各 1。
- 未跑 `moon check` / `moon test`：本单零 MoonBit 改动，且本机 `moon build`/`moon test` 物理不可用（BUG-329 缺 `bundle/core.core`），跑了也不会给新信息。

## 遗留风险

1. **结构性成因仍在**（BUG-335 note 已记）：不自动化同步的话，下一次 bump 仍会红 R13。两候选——README 离线线改模板形态 `fist-mbt-js-v$VERSION.zip`（判据 selftest 专门有一格锁"模板形态不误红"，说明这条路判据允许）；或把同步做进 bump/release 步骤。属主机决策。
2. **`cmd/main` 退役包仍留在可执行清单**：判据必须长期维护退役名单，靠删包一次性消灭会牵动 `@lib` 依赖面与历史引用，需独立评估。
3. **本单不使整条 CI 变绿**：`check_doc_surface` 仍红在 `USAGE.md 自述版本 0.3.8 != 0.3.9`（归在飞的 `slave/docs/usage-0.3.9-sync` / BUG-326）；`gen_plugins --check` / `check_plugin_sync` 仍红在既存 13 文件插件漂移（本单前后 diff 为空，未加一针）；`check_badge` 需 `moon test` 日志，本机交不出。
4. **合并顺序**：本分支与在飞的 docs 分支同改 README/USAGE 面，若 BUG-326 先合，README 无冲突（不同行），`memory/bugs.md` 是 append-only，两边都在尾部追加 ⇒ 大概率可在 34ce658 之后直接续，冲突只可能落在同一追加点上；本单已用 335/336 两个号，避开工装上已占用的 324–334。

## 后续建议

- 若主机认可，把「版本 bump 必检 R13 + R1」写进 release checklist（或 `install_onecmd.ps1` 侧加一步 README 同步），让 BUG-335 这一族不再有下一格。
- `USAGE.md`（BUG-326）与本单合流后，文档面的版本字面量才算全绿；两条分支谁先合都不改变判据语义，但 `memory/bugs.md` 的号段已互斥，不必重新分配。
- 本机若要恢复 MoonBit 编译面（金条八的完整闭环），需要主机侧补 `~/.moon/lib/core` 的根 `moon.pkg` 与 `bundle/core.core`，或把工具链钉回 0.10.13 之前的版本；这一步不在副机权限面内。

## 超额内容

- `git status` 曾出现一枚本会话遗留的未跟踪 SQLite 文件 `temp$UNIQUE`（135168 字节、18 表 0 行）：是我早先探针里 `FIST_DB_PATH` 未加引号导致 `$UNIQUE` 展开为空的路径拼接产物，确认空库后已删除，未进提交。顺带一格旁证：SQLite 后端在**建库即写 18 张表**，所以任何改道针失效的脚本都会在落点留下一个非空文件——这与 BUG-334 的观察面同族。
- 本单只多写了 2 条判据 selftest 读数与 1 次插件漂移 diff 对照，无代码面扩张；`docs/SOP.md` frontmatter 的 `updated:` 字段刻意未动（无判据读它、既有文档提交也无 bump 先例）。

## 来源

- 判据读数：本机 2026-10-20，`python scripts/check_release_asset_names.py`、`python scripts/check_entry_paths.py`（现状 + `--selftest`）、`python scripts/gen_plugins.py --check`（基线/本树各一次并 diff）。
- 基线环境：`git worktree` @ `34ce658435a620bcc98b30d7fe23f9fbe52c665a`。
- 真源：`moon.mod:14`、`.github/workflows/release.yml:49,93,98`、`scripts/blackbox/build_release.ps1:15`、`scripts/patch_esm_main.py:6,51,57-60`、`cmd/main/main.mbt`、`cmd/main/moon.pkg:6`、`cmd/cli/moon.pkg:9`、`cmd/cli/main.mbt:48`。
- 账本：`memory/bugs.md` BUG-335 / BUG-336（含 `### FIXED` 证据注）、BUG-93 / BUG-118 / BUG-120 / BUG-326 / BUG-329（同族与承前）。
