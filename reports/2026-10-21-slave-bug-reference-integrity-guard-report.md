# R48 · 引用面↔账本抬头对表器（T0r30）报告

## 结果摘要

BUG-373 出路① 已交付：新增 `scripts/check_bug_reference_integrity.py`，把跟踪面 `.mbt` 里的
`BUG-n` 引用与 `memory/bugs.md` 抬头编号首次机械化对表，按出现面分 comment / string / code 三面；
判定面只保留 **J1 悬空-注释** 一条棘轮（上限 1，只许降），S1 悬空-字面量 / S1b 夹具说明注释 /
S2 疑似无归属 / S3 跨文件同编号 四面只报不判、必须出数；自拒走 `emit_fatal` 真给 rc=2。

现读：宇宙 **290** 份 `.mbt`、账本唯一编号 **356**、引用点 **946**、涉及编号 **157**
（comment 615 / string 331 / code 0）⇒ J1 **1**（`src/engine/engine.mbt:227` 引 BUG-147，账本无该抬头）、
S1 35 / S1b 2 / S2 195 / S3 113 个编号。执行面三处齐备：ci.yml 新步、电池 37→38、scripts/README 登记。

## 资源消耗

- 本机 JS 测试一整发（1302/1302）+ `moon check` 一发 + 守卫电池两发（提交前后）+ 变异台两发。
- FIST `execute` 回传的 tokens-in/out、cost、duration 是**按当轮体量估填**，不是仪表读数；
  报告里只有 `moon`、判据与变异台的数字是实测。
- 未新建依赖、未改 `.mbt`/`.mbti`（`.mbti` 的 18 份 Int→Int32 抖动已归一证明为纯拼写并还原）。

## 任务分配记录

- 本单由副机自驱闭环（T0r30）：发布 → 认领 → 实现 → 自测/变异台 → 金条八 → 提交 → 汇报。
- 未再拆子任务：改动集中在单个新脚本与三处执行面登记，拆分的通信成本高于收益。

## 遗留风险

1. **S2 是代理判据，不是结论**：195 条「疑似无归属」里可能混着合法引用；本轮只到「同包最松层」，
   逐条核过之前不许开判红（否则就是本仓反复吃过的假红）。
2. **S3 只作分布**：113 个编号跨文件出现，合法修复本就跨文件落；把它当缺陷清单会误伤。
3. **只剩一条 J1 在判定面**：`engine.mbt:227` 的 BUG-147 是现存唯一注释面悬空；修它或补账后
   棘轮必须降到 0，不能把上限留在 1（那是容忍带）。
4. **S1 的 35 条合成语料**（BUG-901/902/903/999）在 wbtest 里大量重复；若后续要开判红，
   必须先定义「哪些文件算夹具面」，否则改测试标题会连带刷出一批假红。
5. `cleanup_artifacts --check` 预存红读数 693（86 根 .db + 606 temp/ + 1 scripts/），属本机运行物，
   按声明期望命中，不是回归。

## 后续建议

1. **出路②分两批**：注释面一批可直接改；测试标题一批必须与 `moon test --update` 快照刷新同批
   （BUG-373 ⑥ 已说明混批无法归因）。
2. **出路③**：给「11 字段同构」补一条账本条目，或声明它归属哪条既有缺陷；别让证据只活在注释里。
3. S2 195 条按包分批人工核，核完把确认的合法引用降噪（扩展 `attributed()` 的最松层），
   确认的失配再谈棘轮。
4. 写侧 `report_bug` ID 取「现有最大值 + 1」仍未做（BUG-370 第三条出路），可在下一单顺手收。
5. `T0r27` 仍待指挥官归档；R41–R48 的 MR 入口需 owner 开。

## 超额内容

- `--dump` / `--show-ceiling` 两个诊断模式（不在任务包要求内，但让「只报面」可逐条查看）。
- 变异台 10 格（含两道假绿闸与显式 `PREV_REV`），超出「至少一台变异台」的底线。
- 首跑发现的 2 条夹具说明注释假红，机械化为 S1b 降档规则，并写进脚本 docstring 与 README。

## 来源

- 账本：`memory/bugs.md` BUG-373（R48 落地段）。
- 真源：`scripts/check_bug_reference_integrity.py`、`memory/bugs.md`、`git ls-files "*.mbt"`。
- 证据：`temp/r48_survey.log`、`temp/r48_dump.log`、`temp/r48_mutation.py`、`temp/r48_battery.log`、
  `temp/r48_moon_test.log`、`temp/chk49.json` / `temp/chk50.json`。
- 提交：主件 `88201f6`；分支 `slave/guard/bug-reference-integrity`（gitcode）。

## 回填（实测）

- `check_bug_reference_integrity.py --selftest`：**10/10** rc=0。
- `temp/r48_mutation.py`：**10/10** rc=0（M1/M2/M5 自拒 rc=2；M3 拆棘轮 J1 仍现形而 rc=0；
  M4 注释面坍缩 J1 1→0、S1 35→38；M6 纯注释反向对照读数不动）。
- 电池：**38 格 / 失败 0 / SKIP 0 / 缺执行面的尺 0**；G1 26 把尺（CI 23 / 电池 24）。
- `check_exit_code_contract`：`--selftest` **28 格** rc=0；全量判定面 **0**；宇宙 **86** 份 .py。
- 金条八：`moon test --target js -j 1` **1302/1302**；`moon check --target js --json` **489** 条与
  基线 `temp/chk49.json` 双向差集 **0**。
- `gen_plugins.py --check` rc=0（170 工具 / v0.3.9）；`check_scripts_index` PASS。
