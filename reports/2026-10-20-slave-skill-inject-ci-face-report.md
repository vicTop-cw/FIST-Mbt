# 2026-10-20 · slave/memory/skill-inject-ci-face · 判据可达性取证报告

## 结果摘要

用发行版 `fist-mbt` 命令自己给 `check_skill_inject` 做四格对照，定性一支**从未在流水线判过东西**的判据，并给出两个可执行方案 + 一个明确排除项。本分支只落账本与报告，零判据改动、零 CI 改动。

| 判据格 | 输入面 | 本机读数 | 干净检出/CI 读数 |
|---|---|---|---|
| S1/S2 静态形状 + 白盒锁 | `src/server/server.mbt`、`memory_test.mbt`（都入库） | PASS | 可判（这两支是真判据） |
| S3 落库资产反查 | 仓库根 `fist-mbt.db`（`:67` 写死，gitignored） | 空档案 rc=2 / 播种 1 条后 rc=0 | **永不存在 ⇒ 恒 rc=2** |

结论分辨：不是产品退化，也不是判据写错——是 CI 上缺一次播种。

## 证据

四格对照（2026-10-20，本机，全部实跑；被测对象是 `node dist/fist-mbt.js serve`，协议 `2026-07-28`，`tools/list` 面 166 工具）：

1. 空档案：默认台账 `fist-mbt.db` 有 52 条任务、`evolve_artifacts` 表 0 条 ⇒ `python scripts/check_skill_inject.py` ⇒ `FATAL evolve_artifacts 表里 0 条 [asset] 条目（档案面空）…`，rc=**2**。
2. 播种：按 `tools/list` 里 `evolve_asset_register` 的真 schema 发 `tools/call`，required 只有 `source`/`note`/`code`（**没有** `goal`、`asset_id` 参数，goal 由服务端拼成 `[asset]<source>`）⇒ 落库 `id=asset-code-review-2026-10-20T13:43:26Z`、`goal=[asset]code-review`、`note`/`code` 非空。
3. 复跑：同一判据 ⇒ `PASS 注入路径可测命中…已注册 1 条 [asset] 资产全部 asset_id 可反查且 note/code 非空可注入`，rc=**0**。
4. `--selftest` ⇒ `SELFTEST OK 注入路径判据可红可绿（合规 [asset] 条目不误红 / 匹配逻辑缺失或退化必红 / 档案面空与输入面退化必自拒 exit 2 / 现状真源与白盒锁不误红）`，rc=0。

流水线面：`ci.yml:197-201` 一个 `shell: bash` run 块里连跑 `--selftest` 与现状面；该 step 无 `continue-on-error`（全文件仅 :77、:364 两处带，均非此格）。`git check-ignore -v fist-mbt.db` 指到 `.gitignore` 的 `*.db` 那条规则。

## 分析

- Actions 对 `shell: bash` 的既定契约是 `-e`，第一条非零即中止 ⇒ 现状面 rc=2 会把整步判失败。而 master 现在的实际形态是更上游的 `moon check`/`moon test` 先红，job 提前终止 ⇒ 这一格**连失败都看不到**。两种路径同结论：S3 在生产上从未判过。
- 「自拒 exit 2」的设计意图是对的（判据自己写明「不静默绿」），问题出在设计时没回答"CI 上这个输入从哪来"。凡是只读运行态数据的判据，都默认继承这个坑；这不是 `check_skill_inject` 独有，普查里 `check_skill_inject` 只是唯一被 FATAL 话术暴露出来的那一支。
- 修法自带一处判据互锁：要落 `.db` 才有档案面，而 `cleanup_artifacts.py --check` 把仓库根与 `temp/` 的 `.db` 一律计入 DIRTY、`.gitignore` 把根 `*.db` 全排除 ⇒ 播种方案必须自带收尾（或把这一格加进卫生判据的白名单）。这一段写进了 BUG-338 的 ⑤，避免下一个接手的人用"随手建个库"把它解成新的红。

## 任务分配记录（金条四）

- 指挥官亲自做：判据源码定位、四格对照设计（缺一格就不能断定"只是输入面缺失"）、`tools/list` 真 schema 反查、CI step 契约核对、账本与本报告。
- 未下发子代理：本单是取证 + 只出方案，无并行面。
- 不可逆面：**CI 配置改动与判据输入契约改动都不在本单执行范围**，只交方案 + 预案。

## 资源消耗

- 一次 MCP stdio 会话（`serve`，3 发 JSON-RPC：initialize / tools/list / tools/call）；判据 4 次调用（现状 ×2、selftest ×2）；辅助 grep 2 次。
- 未跑 `moon check`/`moon test`（本机编译面仍物理不可用，BUG-329）；本单零 MoonBit 改动。

## 遗留风险

1. BUG-338 保持 OPEN，等指挥官/用户定方案。方案 A：CI 在跑判据前用**构建出的命令**播种一条合规资产（`FIST_DB_PATH` 指 workspace 根那份），跑完清库并把这一格纳入卫生判据白名单；方案 B：给判据加 `--db`（默认值与自拒语义不变，docstring 的扫描面/退出码契约必须同步改写，否则就是新的「范围自述 != 实现」）。两案建议同做。
2. 明确排除项（预案）：把 exit 2 降级成 exit 0 + 提示。那等于自废「不静默绿」，CI 上这条注入线只剩静态形状，产品落库面再无判据。
3. 本分支自身让 cl7 重新漂移（`gen_plugins --check` rc=1，投影计数少一条）——这正是 BUG-337 note 记的结构在现场复现，不是本单的新缺陷。合并顺序因此有硬约束：收口那发（`slave/misc/plugin-state-sync`）最后合，或采纳"CI 重生成 + `git diff --exit-code`"。
4. 本机副作用：gitignored 的 `fist-mbt.db` 里留着那条探针资产（未进任何提交）。它让本地档案面不再空、四格可复算；要清只需单删 `id='asset-code-review-2026-10-20T13:43:26Z'`。

## 后续建议

- 若采纳方案 A/B，落点建议一起做完：`ci.yml` 播种步 + `check_skill_inject.py` 的 `--db` + docstring 契约同改写 + `--selftest` 补一格「`--db` 指到不存在路径必自拒 exit 2」。判据的自测格子若不为新参数补，就等于新参数没锁。
- 建议对全守卫族做一次「输入可达性」清点：凡是读 gitignored 运行态文件（根 `*.db`、`temp/*`）的现状面判据，都要标出"CI 上这个输入由哪一步产生"，产不出就等同于恒不判。这一格成本很低（每支判据只多一行扫描面说明），收益是把"判据在场但从不判"这一族一次性摊开。
- 本机要恢复完整闭环（`moon build`/`moon test`/从源码构建 `fist-mbt`），仍需主机侧补 `~/.moon/lib/core` 的根 `moon.pkg` 与 `bundle/core.core` 或钉回可用工具链；这是"构建命令自我迭代"这条目标当前唯一实打实的阻塞面，不在副机权限内。

## 超额内容

- 无扩张：本分支只新增 3 份文件（`memory/bugs.md` 追加一条 OPEN、`memory/2026-10-20.md`、本报告），未动判据、未动 CI、未动代码。
- 多做的两格都是为为结论服务：`--selftest` 的 rc 读数（证明"判据本身没坏"）与 `tools/list` 的真 schema 反查（证明"播种方式不是猜的"）。

## 来源

- 判据实现：`scripts/check_skill_inject.py:5-45`（判据范围自述）、`:67`（`DB = "fist-mbt.db"`）、`:125-158`（`read_asset_rows` 与两类自拒）、`:161-181`（`[asset]` 条目形状校验）。
- 流水线：`.github/workflows/ci.yml:197-201`（step 与 run 块）、`:77`/`:364`（仅有的两处 `continue-on-error`）。
- 命令面：`node dist/fist-mbt.js serve`（v0.3.8 发行件，166 工具）之 `tools/list`、`tools/call evolve_asset_register`。
- 账本：`memory/bugs.md` BUG-338（OPEN，含方案与排除项）、BUG-337（同批发现的计数投影结构）、BUG-122（`FIST_DB_PATH` 改道针族）、BUG-329（本机编译面不可用）。
