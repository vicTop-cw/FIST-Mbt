# T0r59 门禁与工具数全链同步 · 盘点报告

- **任务**：T0r59（autoplan）——门禁：native/js 全绿；工具数 200（194+6）全链同步（AGENTS/README/USAGE/deliverable/server.mbt 头/R8/R3b/R7）
- **执行身份**：marvis
- **日期**：2026-11-25
- **本地 HEAD**：`c71404529`（`fix(core): 修正 execute 出路的 Completed 状态文案（T0r98）`）
- **约束口径**：只读盘点 / 最小改动

---

## 一、结论摘要（三句话）

1. **JS 门禁在本机可复现权威绿**：`python scripts/moon_test_env.py --target js` = **Total tests: 2127, passed: 2127, failed: 0**（rc=0）。首跑/再跑各出现一次唯一红 `src/store/multi_store_bug649_wbtest.mbt:17`，清掉共享库夹具 `.Fist-Mbt/tmp/bug649-main.db`、`temp/bak/bug649-main.db` 后即全绿 ⇒ 属夹具残留，非本仓逻辑红。
2. **native 门禁在本机/WSL 都拿不到可信绿读数，根因已实测定位**（见 §3）：本机 Windows 是 MSVC 静默丢弃 `-lsqlite3`（BUG-527 同根，与 moon 版本无关）；WSL 离线解不到含 `core/async` 的 `moonbitlang/async`；CI 最近一发 native 跑在旧 sha `788c35f3d` 且红因是上游 rx-mbt。
3. **工具数真源 = 197，不是 200**：`scripts/_tool_registry.py` 实扫 `src/server/*.mbt` 得 **197**，运行态 `tools/list` 亦为 197；`server.mbt` 头部自述已是 197。差口 3 个来自 longrun 系：`fist_longrun_baton` / `fist_longrun_start` / `fist_longrun_handoff` **未注册为 MCP 工具**（详见 §4）。

---

## 二、点名面守卫读数（当前工作树实测）

| 面 | 判据 / 命令 | 读数 |
|---|---|---|
| JS 测试门禁 | `python scripts/moon_test_env.py --target js` | **2127/2127, rc=0**（清 BUG-649 夹具后；日志 `temp/_js_r59b.log`） |
| 格式门 | `python scripts/check_fmt_gate.py` | **PASS**（`moon fmt --check rc=0`），日志 `temp/_fmt.txt` |
| 工具数/工具名一致性 | `python scripts/check_tools_sync.py` | PASS（真源 197；R3b/R7 现状面 182 份 + 历史豁免 25 份；R8 清单 21 组 ΣN=197），日志 `temp/_g2.txt` |
| USAGE 计数↔schema | `python scripts/check_usage_tool_count.py` | PASS（真源 197 × §6 表 83 行参数名集零漂移；豁免 0 条），日志 `temp/_g3.txt` |
| 插件态一源四态（cl7） | `python scripts/check_plugin_sync.py` | PASS（4 宿主 / 64 生成文件 / 197 工具 / v0.3.15 / `.mcp.dev.json`），日志 `temp/_g2.txt` |
| 插件投影自检 | `python scripts/gen_plugins.py --check` | OK（197 工具 / v0.3.15），日志 `temp/_g3b.txt` |
| 文档面 | `python scripts/check_doc_surface.py --selftest` / 全量 | **rc=2 / rc=1**：J14 计数自述滞后（4 面）、J14 CLI 分组和=188、J16 漏列 9 工具 |

> 说明：`--selftest` 那格红的是「J14 在真实现状面上就红了」（判据按设计先判尺子再判被测，见 §5.1），不是判据坏。

---

## 三、native 门禁：为什么本机/WSL 都不可出可信绿读数

### 3.1 本机 Windows（实测，权威入口之外的真实底）

| 探针 | 读数 |
|---|---|
| `moon check --target native`（全仓） | **Finished, ran 131 tasks（88 warnings, 0 errors）rc=0** ⇒ **解析面完好** |
| `moon test --target native src/longrun` | **Total tests: 20, passed: 20, failed: 0** |
| `moon test --target native src/store` | **LNK2019 × 44 + LNK1120**（`sqlite3_*` 全部无法解析） |
| `pwsh ./scripts/native-env.ps1` 后再跑 `src/store` | 仍红，链接行实测为 `... /link ... /LIBPATH:\\?\C:\Users\victo\.moon\lib -lsqlite3 libcmt.lib ...`，MSVC 回 **`LINK : warning LNK4044: 无法识别的选项"-lsqlite3"；已忽略`** ⇒ `C:\sqlite-dev\lib\sqlite3.lib` 从未进入链接行 |

⇒ 本机已具备 MSVC（`E:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools`）与 `C:\sqlite-dev\{include,lib}`，**缺的不是环境而是 flag 方言**：`-lsqlite3` 是 GCC 风格，MSVC 静默丢弃。这与 AGENTS.md/BUG-527 记录的机制一致（该单标 OPEN、治本方案已被 owner 裁决否决过一次）。

### 3.2 WSL(Linux)（ext4 干净副本 `/root/fmb`）

- `bash patches/sqlite-bug133/reapply.sh --force` → PATCH_RC=0（`.mooncakes/daqing/sqlite/stub.c` 已覆写）
- `moon check --target native` → **`Cannot find import 'moonbitlang/core/async' in moonbitlang/async@0.22.9`**，rc=255
- 把 registry index 里的 0.22.9 隐藏后重解 → 求解器改选 **0.22.10**，**同一报错**
- 两侧对照：Windows `.mooncakes/moonbitlang/async` 与 WSL 同为 `version="0.22.9"`，但 **WSL 侧 `async/src/` 下没有 `core/` 子目录**（Windows 侧亦无）；WSL 无外网（`registry_http=000`），无法重新解包
- ⇒ WSL 离线环境下求解器取到的 async 版本**不含** RX-MBT / mcp-watcher 所需的 `moonbitlang/core/async`

### 3.3 CI（Linux nightly，唯一权威 native 面）

- 最近一发 native run：sha `788c35f3d`（job 138323161645），失败步骤为
  `Error: failed to build c stub vicTop-cw/RX-MBT/monitor watch_native_stubs.c (native)`
  + `watch_native_stubs.c:16:10: fatal error: windows.h: No such file or directory`
  ⇒ **上游 rx-mbt 在 native stub 里 include 了 Windows 专属头**，与本仓工作树无关
- 本地 HEAD `c71404529` 尚无对应 CI run（`gh run list` 最新为 `5ba7123d` 的 Sync/Star gate，不含 Test 轨）

**⇒ 结论**：native 门禁本轮**不判红也不判绿**——本机与 WSL 两侧的可达读数都被环境/上游卡死，CI 侧最近读数落后于当前 HEAD。这不是本任务能靠最小改动收口的缺口。

---

## 四、工具数口径：197 vs 200（差口 3 个）

出处原文（`fist-mbt/plan/draft/2026-11-22-longrun-baton-p0.md:12`）：
> `[ ] 门禁：native/js 全绿；工具数 200（194+6）全链同步（AGENTS/README/USAGE/deliverable/server.mbt 头/R8/R3b/R7）`

提案 §4 cl1 列出的 6 个 longrun 工具：`start` / `checkpoint` / `resume` / `baton` / `handoff` / `guard`。实测注册面：

| 工具名 | 注册状态 | 证据 |
|---|---|---|
| `fist_longrun_checkpoint` | ✅ 已注册 | `src/server/server.mbt:3603` |
| `fist_longrun_resume` | ✅ 已注册 | `src/server/server.mbt:3655` |
| `fist_longrun_guard` | ✅ 已注册 | `src/server/server.mbt:3693` |
| `fist_longrun_start` | ❌ 未注册 | 全仓 grep 无 `instrumented_tool(... "fist_longrun_start")` |
| `fist_longrun_baton` | ❌ 未注册 | `docs/plans/2026-11-25-longrun-baton-handover-contract.md` 明写「server 层工具注册 ❌ 未落」 |
| `fist_longrun_handoff` | ❌ 未注册 | 同上；现有落地面是 CLI 入口 `scripts/longrun_cli.py`（start/baton/handoff/guard/resume 五子命令） |

⇒ 真源 **197 = 194 + 3**，距 200 差 **3**（start/baton/handoff）。补齐这 3 个要动 `src/server/server.mbt` 注册面（+ 可能连带 engine/core 接线），而 `src/engine/engine.mbt` 内 grep `longrun` **零命中**（引擎层未接线）⇒ **超出「最小改动」边界**，需 owner/指挥官裁决（见 §5.2）。

---

## 五、已落地的最小改动（1 处）

### 5.1 改动内容

- 路径：`docs/deliverable.md:17`
- 变更：`| MCP 工具 | **188**（+ 3 resources + 2 prompts）…` → `**197**`
- 理由：该行是硬指标快照，真源已由 `check_tools_sync` 实测为 197；同行下方 `:11` 早已是 197、`:18` 是旧测试读数 2067/2067（历史陈述，未动）
- 连带面：**无**。`docs/deliverable.md` 不在 README 分组表消费面（`gen_plugins.py` 只读 `README.md` 的 `### 分组（N）` 标题），故不需要重投影插件态；改后 `check_tools_sync` / `check_plugin_sync` / `gen_plugins --check` 复跑全绿（§2）

### 5.2 未纳入本任务的漂移面（需裁决，见 §7）

| 面 | 现状 | 命中判据 |
|---|---|---|
| `cmd/cli/help_topics.mbt:13/28/60` | 仍写 `188 MCP tools`；分组表 ΣN=188（19 组），**漏列 9 个真源工具**（`agent_service_list/register/revoke/start/status/stop`、`fist_longrun_checkpoint/guard/resume`） | J14、J16（全量 rc=1） |
| `ARCHITECTURE.md:93` | 「188 工具分组」 | J14 |
| `templates/tool_use_rubric.md:13` | 「暴露 188 个工具」 | J14 |
| `docs/agent-map.md:12/27/61` | 「188 个工具」（3 处） | J14 |
| `README.md:11` / `:58` | 散文写「19 组」，实际三级标题 **21 组** ΣN=197（分组表本身自洽，属判据盲区） | R8 读出 21 组 |
| `README_EN.md:12` / `:43` | 分别写 `130 MCP tools` / `PASS tools/list → 177 tools` | 判据未覆盖英文面 |
| `docs/AGENTS-mcp-inventory.md:10` | 仍写 `140+ 个 MCP 工具`（R8 判据面读出 21 组 ΣN=197） | 判据未覆盖该自述行 |

`cmd/cli/help_topics.mbt` 工作树已有他方 hunk（`FIST_VERSION` 0.3.11→0.3.15、183→188、Query 分组 2→5 等），且 `README.md` / `plugins/**` 全在并发 WIP 未提交面（本次会话起始快照即有 107 项变更）⇒ 直接改会带走他方 WIP，且改 README 分组还须同批 `gen_plugins.py` 重投影四宿主（否则 cl7 红）。

---

## 六、资源消耗

| 项 | 值 |
|---|---|
| 命令/判据轮次 | 约 30 次（含 native 探针、CI 查询、守卫复跑） |
| JS 全量测试 | 3 次全量（2117→2123→2127，最终 2127/2127 rc=0） |
| native 探针 | Windows 3 次（longrun 绿 / store 红 / 带 MSVC 环境仍红）；WSL 2 次解析失败 |
| 长命令日志 | `temp/_js_r59b.log`、`temp/_js_r59.log`、`temp/_ns.log`、`temp/_g2.txt`、`temp/_g3.txt`、`temp/_g3b.txt`、`temp/_fmt.txt`、`temp/_ds_full.txt`、`temp/_native_win*.log` |
| 代码改动 | 1 行（`docs/deliverable.md`） |

---

## 七、遗留风险与后续建议

1. **native 门禁无本机可信绿面**（高）。三条路各有代价：①本机改 MSVC flag 方言 = 动 18 份 `moon.pkg` 的 `cc-link-flags`，会断 CI native（BUG-527 A/B 实证已否决）；②WSL 补外网/registry 预置 `core/async` 版本，属环境工程；③CI 侧等当前 HEAD 出新 run 再对表。**建议维持「CI nightly 为唯一权威 native 面」的现行口径**，并把 §3.1 的实测证据（LNK4044）追加进 BUG-527 账本。
2. **工具数 200 缺口 3 个（start/baton/handoff）**（中）。补齐属新增功能（注册面 + engine 接线 + wbtest），不是计数改字。**建议拆新任务**：`fist_longrun_baton` 优先（契约已在 `docs/plans/2026-11-25-longrun-baton-handover-contract.md` 就绪），`start`/`handoff` 跟随。
3. **文档面 188 残留 6 处**（中）。修法明确（逐个 188→197 + help_topics 分组表重排成 21 组），但 `help_topics.mbt` 与他方 WIP 同文件、README 分组改动牵连 cl7。**建议在无并发 WIP 的窗口做**，一次改完同批 `gen_plugins.py` 重投影。
4. **J14/J16 全量 rc=1 是真实缺口而非尺子坏**（低）。这正是「计数搬家时这一面没人跟着改」的设计用途；它红着是可用的信号，修完 §5.2 即转绿。
5. **BUG-649 白盒锁夹具不自清**（低，他人任务 T0r53 自曝）。表现为每轮全量必先红一次；清 `.Fist-Mbt/tmp/bug649-main.db` 即可复绿。建议夹具自带 teardown。

---

## 八、来源与可回溯

- `docs/proposals/2026-11-22-longrun-upgrade-proposal.md` §4 cl1（6 工具清单、194+6 口径）
- `fist-mbt/plan/draft/2026-11-22-longrun-baton-p0.md:12`（本任务门禁行原文）
- `docs/plans/2026-11-25-longrun-baton-handover-contract.md`（`fist_longrun_baton` 未落注册）
- `src/server/server.mbt:1`（197 tools 自述）、`:3603/3655/3693`（longrun 三工具）
- `scripts/_tool_registry.py`（真源扫描唯一实现）、`scripts/check_doc_surface.py`（J14:917 / J16 实现）
- CI run 45358766130 / job 138323161645（native 臂失败步骤，`temp/_ci_native_log2.log`）
- `memory/bugs.md` BUG-527（本机 native link flag，OPEN）、BUG-388（fmt `--check` 本机缺陷，本轮未复现）、BUG-649（夹具残留）
