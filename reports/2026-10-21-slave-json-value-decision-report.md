# 2026-10-21 · R34 · slave/docs/json-value-decision-memo（PR #21）

## 结果摘要

0020 弃用面最后一族 `Json::value` 从口味之争变成有量尺的决策稿。新增 `docs/decisions/2026-10-21-json-value-430-decision.md`（206 行）：真源语义取证 + 430/441 站点普查（包 × 作用域 × 形状 × 键）+ 4 组作用域探针 + A/B/C 三案同站点对等量尺 + 放置问题 + 9 批推进表 + 请指挥官定夺的 5 件事。**零 `.mbt` 改动**，三案试点全部当场回退。

推荐 A 案（每作用域一个私有 `jget`、调用点机械改写），它是唯一同时保住「0 errors」「零新增格式化分歧」「可机械批处理」三条的形态；B 案判据面与 A 完全相同但把 9 行的收益换成 ≈2260 行 `moonfmt` 重排；C 案要 410 次逐处人工兜底臂判断。选择权按金条四留指挥官。

## 实测读数（本单元的锁钉）

| 面 | 读数 | 物证 |
|---|---|---|
| 判据基线 | `moon check --target js` = 489 warnings / 0 errors；0020=448，其中 value 族=430 | `temp/chk39.json` |
| 冷跑复现 | `moon clean` 后 489 / 0 / 448 / 430 逐格相同（排除缓存截断解释） | `temp/chk_cold.json` |
| 站点普查 | 9 包 / 53 文件；生产 93 + 白盒 37 + 黑盒 300；match-head 410 / binding 11 / is-test 7 / 实参位 2；每行 1 处；字面键 166 个 distinct（top `verdict` 25）；动态键 37 | `temp/analyze_jsonvalue.py`、`temp/gap_census*.py` |
| 作用域定律 | 同包生产+生产 / 黑盒+黑盒 / 生产+白盒 ⇒ declared twice（rc=1）；生产+黑盒 ⇒ rc=0 / 0 errors | `temp/probe_dup_helper.py`、`probe_dup_helper2.py` |
| A 案（25 处同站点） | numstat +35/−25、464 warnings / 0 errors、value 族 430→405、moonfmt 新增分歧 0 | `temp/pilot_abc2.py` |
| B 案（同 25 处） | numstat +26/−25、判据面逐格同 A、moonfmt 新增分歧 128（D0=5→D1=133） | `temp/pilot_b_only.py` |
| A 案整树背书 | 3 文件 54 处：`moon test --target js -j 1` = 1302/1302/0、新增分歧文件数 0、`.mbti` 不变 | `temp/pt_pilotA.log` |
| 判据盲区 | 文本 441 vs 判据 430 ⇒ 11 处沉默跨 8 文件；反向哨兵 0 处 | `temp/gap_census.py` |
| CI 格式门 | `moon fmt --check` 两条轨都有（ci.yml:80 / fist-ci.yml:49），都是 `continue-on-error: true` | 实读 workflow |
| 守卫面 | doc_surface / test_sync / scripts_index / entry_paths / release_asset_names 全 PASS（新增这份 docs 后） | 本轮实跑 |
| 构建面 | `moon build cmd/cli --target js` rc=0 | `temp/build21.log` |

## 资源消耗

tokens-in 212 000 / tokens-out 17 600 / 估算成本 0.57（按 qoder-agent 档位口径）/ 时长 ≈ 11.5 分钟（690 000 ms）。全部计入 FIST 根任务 T0r15 的 execute 记录。

## 任务分配记录

- T0r15（根任务，`human_steward` 发布 → `slave-agent` 认领/执行 → `commander` 验收）：完整生命周期五步 publish→claim→execute→submit→verify 全部 rc=0，最终状态「已完成」——本项目第 17 次连续完整生命周期。
- 本单元不分派子代理：核心工作量在于「每个数必须我自己跑出来」，外包会把量尺变成转述。机械部分（普查、探针、试点回写）用 `temp/*.py` 脚本承担，判定部分（作用域定律怎么读、B 案代价怎么说、五件事怎么摊）自己做完。

## 遗留风险

1. **BUG-361 待裁决**：不收这一族，489 warnings 就永久停在 489，用户「提交前零 WARNING」的硬要求无法达成；本单元只把代价量化，没有替指挥官选形态。
2. **BUG-362（新入账判据缺陷）**：按 430 收口会留下 11 处弃用调用而门是绿的——「绿着的谎」形状。收口口径本身待裁决（元规则层面）。
3. 三案的 B/C 全量数字是**外推**（同站点线性外推），稿内已逐处标注；A 案的整树背书只覆盖 54 处而不是全量。
4. native 后端未测（本机工具链不可用），格式门的实际阻断力依赖 owner 对 A′「nightly 全仓 fmt」根修的裁决，本单元不假设其结果。
5. gitcode 侧无镜像流水线（仓内无 `.gitcode/`、`.workflow/`），MR 的门禁读数要在 GitHub Actions 侧看；按既有裁决「交 CI 当门、PR 里如实标注」执行。

## 后续建议

1. 指挥官回答稿 §7 的五件事（选案 / 命名 / 放置 / 黑盒私有件 / 收口口径），之后按 §6 九批推进，单批 ≤60 站点。
2. BUG-361 与 BUG-362 合并执行成本最低：A 案落地时直接用文本普查 441 当改写清单，盲区那 11 处自然收掉。
3. 建议补一支守卫 `scripts/check_deprecated_text_census.py`（文本命中数 vs 判据命中数，棘轮只许差额缩小），把这类「判据少报」变成会红的门而不是靠人想。
4. 把 B 案的翻盘条件与 BUG-358、A′ 根修裁决放在同一张表上决定，避免「格式门一直 continue-on-error」变成默认放行。

## 超额内容（本单元多做/改动面的坦白）

- 决策稿之外新增 8 支 `temp/` 取证脚本（普查 2、探针 2、试点 3、复算 1），均不入库（`temp/` 已 ignore）。
- 对上一轮草稿做了三处自我纠正并写进文档：① 「每文件一份辅助件」被实测推翻为「每作用域一份、全仓 15 份」；② 生产/测试二分口径纠正为「生产 93 + 白盒 37 + 黑盒 300」（普查脚本的后缀判定把 `_wbtest.mbt` 并进了测试桶）；③ 「CI 是否有格式门」从猜测改为实读（有，但 continue-on-error）。
- 顺带发现并独立入账 BUG-362（原判据缺陷不属本单元范围，因它直接影响本单元收口口径的可信度，不能只当注脚）。
- 试点期间对源码树做过改写与回退（gate.mbt / dag_mc_test.mbt / server.mbt 及探针涉及的 4 个文件），最终工作树 CLEAN、`.mbti` 已 restore；一次探针写入器 bug 曾把 `github_gitcode_wbtest.mbt` 的 EOL 归一化（内容零变化），已 `git restore` 复原。

## 来源

- 真源代码：`~/.moon/lib/core/json/json.mbt:79-86`（`Json::value` 弃用注解与弃用体）、`json.mbt:17-72`（其余弃用访问器）、`src/server/mcpcf_embed.mbt:108/121/134`（房内 `arg_*` 私有辅助件先例）。
- 判据与普查物证：`temp/chk39.json`、`temp/chk_cold.json`、`temp/analyze_jsonvalue.py`、`temp/gap_census.py`、`temp/gap_census2.py`。
- 作用域探针：`temp/probe_dup_helper.py`（R1–R3）、`temp/probe_dup_helper2.py`（R4–R5）。
- 三案量尺：`temp/pilot_a.py`（A 案改写器）、`temp/pilot_abc2.py`（A/B 同站点对等量尺）、`temp/pilot_b_only.py`（B 案修正写入器重测）、`temp/fmt30.py`（零新增分歧口径）、`temp/pt_pilotA.log`（A 案整树测试）。
- 门禁定义：`.github/workflows/ci.yml:64-80`（Format check 步，BUG-118 + A′ 降门注释）、`.github/workflows/fist-ci.yml:46-56`。
- 本仓账本与记忆：`memory/bugs.md`（BUG-344 收口口径铁律、BUG-346 mbti 改写与排序律、BUG-359 同一原语族、BUG-360 star-gate 编码不一致、本单元新增 BUG-361 / BUG-362）、`memory/2026-10-21.md`（R32–R34）、`docs/decisions/2026-10-21-json-value-430-decision.md`（本单元主交付物）。
