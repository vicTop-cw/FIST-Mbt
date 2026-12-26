# 三件套三：触发式巡检入口 · 交付报告（T0r117）

- 执行身份：atomcode｜命名空间：autoplan｜任务：T0r117
- 日期：2026-11-25
- 上游口径真源：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`（P19，第 31-34 行）
- 方法口径真源：`_fist_meta_prompts/bug_hunt_prompt.md`（T0r115）
- 覆盖台账真源：`reports/bughunter-coverage.md`（T0r116，切片 G1~G10 + §5 顺位）

## 一、结论（先说结果）

**已交付一个幂等、自证、零窗的「寻虫轮触发式巡检入口」**，并在**真实台账 + 真实池面**上跑通端到端：

| 件 | 绝对路径 | 作用 |
|---|---|---|
| 主脚本 | `E:\IDEProjects\AI\FIST-Mbt\scripts\_bughunt_patrol.py` | 读台账取未收口切片 → publish 入 autoplan 池 → 分离无窗拉起接力棒会话；含文件锁 / 池内去重 / `--selftest`（含变异对照） |
| 无窗 wrapper | `E:\IDEProjects\AI\FIST-Mbt\scripts\bughunt_patrol_wrapper.ps1` | 计划任务调用面；ASCII-only（过 BUG-88 编码门）；输出落 `temp/bughunt_patrol/` |
| 隐藏启动器 | `E:\IDEProjects\AI\FIST-Mbt\scripts\bughunt_patrol_hidden.vbs` | `WshShell.Run cmd, 0, True` —— 与既有 explore 看门狗同形，黑窗零闪现 |

**实测发生的事**（不是自述）：wrapper 实跑 → 读台账选片 → 入池 **T0r136（G1）** → 再跑 `--status` 时池内去重读数翻转为「是（跳过）」，证明幂等闸门真的在拦第二发。

## 二、证据（逐条可复跑）

| # | 命令 | 读数 | rc |
|---|---|---|---|
| E1 | `python scripts/_bughunt_patrol.py --selftest` | `selftest OK：台账解析/选片/池内去重/文件锁 4 格 + 变异对照 2 格自证成立` | 0 |
| E2 | `python scripts/_bughunt_patrol.py --status`（真台账） | `== 覆盖台账：reports\bughunter-coverage.md（10 片，未审 10）==` + §5 顺位 1..10 逐条列出（G1=1, G8=2, G2=3, G3=4, G10=5, G5=6, G7=7, G4=8, G9=9, G6=10）＋ `待派切片 G1｜池内已有同片任务：否` | 0 |
| E3 | `python scripts/_bughunt_patrol.py --dry-run` | `[dry] G1: engine_rsv.mbt 后段｜…（零网络，未 publish）` | 0 |
| E4 | `powershell -File scripts/bughunt_patrol_wrapper.ps1` | 实派发：`已入池 T0r136（G1）` + `已无窗拉起接力棒会话`；`done rc=0 log=E:\…\temp\bughunt_patrol\bughunt_20261125_2008.log` | 0 |
| E5 | 池库直读 `SELECT id,status,created_by … ORDER BY created_at DESC` | `('T0r136','待领取','','human_steward','[BHG1] 寻虫轮切片狩猎：engine_rsv.mbt 后段…')` | — |
| E6 | 复跑 `--status` | `待派切片 G1｜池内已有同片任务：是（跳过）` | 0 |
| E7 | `python scripts/check_ps_encoding.py` | 扫描面 14 个 .ps1（新 wrapper 在内）无新增违例；唯一违例仍是既存 `start-svc-webai.ps1`（非本单引入） | 0 |
| E8 | `python scripts/check_arg_face_strict.py` | 只扫 `check_*.py`，本脚本不在其面（见§四缺口） | 0 |
| E9 | `python scripts/check_scripts_index.py` | FATAL 项为他人 WIP（`pack_exe_to_md.py` / `web_bridge.py`）；本单 `_` 前缀脚本自动豁免 | — |
| E10 | `python scripts/check_battery_count_doc.py` | FATAL 项同为他人 WIP；本单无缺面 | — |

**变异对照（判据会红的证明，R207/判例-29 硬要求）**

| 格 | 变异内容 | 期望 | 实测 |
|---|---|---|---|
| V1 | 把夹具里 G1 状态「未审」→「已审」（G2/G3 已是终态） | `pick_slice` 必须返回 None | 断言通过（否则「恒取顺位第 1 行」会假绿） |
| V2 | §5 顺位改写（G1↔G2 互换） | 选中项必须跟着换到 G2 | 断言通过（证明选片真的听 §5，不按文件顺序） |
| V3 | 删掉整张 §3 表 | `parse_coverage` 抛 RuntimeError | 断言通过（证明不是从 §1 覆盖面表碰巧凑数） |
| V4 | 参数面：`--selftes` / `--dryrun` | 必须 rc=2 | **初测 rc=0（argparse 前缀缩写吞并）⇒ 已修**（见§三） |

V4 是本轮唯一被实测抓出来的真缺陷：初版 `ArgumentParser` 默认 `allow_abbrev=True`，`--selftes` 被当成 `--selftest` 静默执行了自检分支 —— 正是 R207 反复踩的「开关拼错 = 静默走真分支」。已加 `allow_abbrev=False` 并在注释里点名该形态；修复后三档未知旗标全 rc=2、合法 `--selftest` 仍 rc=0。

## 三、分析（为什么这么做）

1. **不新造调度器**。触发侧对齐既有 explore 看门狗链的形状（计划任务 → 无窗 vbs → `Run …,0,True` → wrapper → python）。新入口是**幂等单轮脚本**，一轮只做一次「选片 + 入池 + 拉起」，重复触发由两层拦截：脚本内 `O_EXCL` 文件锁（陈锁 3600s 接管）+ 池内 `[BHG<n>]` 锚去重。刻意不挂第二套并发锁，避免「同一规则两份实现」（判例「改名不是接线」同族）。
2. **去重锚两处共用同一函数**。`anchor()` 同时喂 `publish` 的描述串与 `pool_has` 的查询串；自证夹具也用 `anchor()` 造池面数据而非手写旧字面量 —— 否则 publish 侧改锚后自证仍绿，就是判例-29 的「机制格 ≠ 实现路径格」。
3. **台账解析按真实列形反解**。初稿凭臆想的 `| 切片ID | 目标 | owner | 审查状态 | …` 写解析器，在真台账上直接 `RuntimeError`。改为流式表格扫描 + 「首列归一化成 `G\d+` 且有『状态』列」双条件，天然排除 §1/§2.1/§4/§7 那些首列为路径的表；顺位取自 §5（其切片列写作 ``G1 `engine_rsv.mbt` L321-1194``，故抽前导 `G#` 而非整串相等 —— 这一处也是实测才暴露的）。
4. **口径不复制第二份**。曾自造 `scripts/bughunt_prompt.md`，发现与 T0r115 的 `_fist_meta_prompts/bug_hunt_prompt.md` 属同族两实现，**已删除**；触发器只以 `--prompt-file` 指向真源。

## 四、缺口与风险（未做/不可测的部分）

| # | 缺口 | 影响 | 处置建议 |
|---|---|---|---|
| G-1 | **周期计划任务尚未注册**。系统现有 `\FIST-Mbt-ExploreWatchdog` 仍在跑（实测「正在运行」，下次 2026/11/25 20:30），但那是 explore 面；本入口只交到「wrapper + vbs + 幂等脚本」，**没有用 `schtasks /create` 自行注册** —— 那属于改机器状态，超出「只读盘点/最小改动」边界 | 自动触发还需一步人工注册 | 注册命令已备（§五），过闸即可挂 |
| G-2 | **explore 看门狗链当前是断的**：`temp/explore_watchdog/watchdog_20261125_1930.jsonl` 末次记录因 `HTTP 403 … access disabled by request policy. Received Model Group=glm5.3-flash` → `ProviderError, exit_code 1, rounds 0`。本入口复用同一模型面 ⇒ **若模型策略仍 403，寻虫轮拉起的会话会继承同一故障** | 派发了也可能空转 | 寻虫轮日志/下轮巡检验收时若见同一 403，归因到模型路由策略，不计任务失败 |
| G-3 | `check_arg_face_strict.py` 的扫描面只有 `scripts/check_*.py`，本脚本（`_` 前缀）**不在任何行为级参数面门内**；本轮的 V4 是我手工探测出来的，不是常驻锁 | 将来参数面回归无人拦 | 可考虑给该尺扩一面「`_` 前缀且在 README 登记」的参数门（本单未做，属他单范围） |
| G-4 | 本入口只保证「派发到池」+「拉起会话」，**不保证执行体真的提交**：分离会话结束与否、是否走完 submit/verify，要由下一轮巡检或人看池面状态（现 T0r136 仍 `待领取` 且 assignee 为空） | 僵尸任务风险 | 沿用既有 autoplan `cmd_exec` 的轮转认领面收口，不在此单重复实现 |
| G-5 | T0r136 的 G1 描述串在派发瞬间落入台账口径的**证据段全文**（约 400 字上限截断），描述偏长 | 池列表可读性略差 | 已在 `slice_desc()` 里 `[:400]` 截断；若要更短需改口径文件，不在本单 |

## 五、后续建议（可执行命令 / 入档位置）

1. **注册周期触发**（需过闸，本单未执行）：
   ```
   schtasks /create /tn "\FIST-Mbt-BughuntPatrol" /tr "wscript.exe \"E:\IDEProjects\AI\FIST-Mbt\scripts\bughunt_patrol_hidden.vbs\"" /sc minute /mo 30 /f
   ```
   幂等双保险（脚本文件锁 + 池内锚）意味着即使调度器重复触发也不会重复派发。
2. **建议入档位置**：本报告留 `reports/`；触发器条目建议并入 `scripts/README.md` 的「2026-11-22 补登记」族（`_` 前缀豁免，但可读性登记值得加）；账本 `memory/bugs.md` 不必新增条目（未发现新缺陷，仅复现既有 G-2 的模型策略面）。
3. **计数面**：本单未改 `server.mbt` 工具数、未改 `memory/bugs.md` ⇒ **无需同批跑 `gen_plugins.py`**。
4. **验收注意**：`verify(verifier=human_steward)` 带 `[gate:required]`，须先有一条新鲜 passed 的 `run_check`（`created_at >= 2026-11-25T11:40:27Z`）。

## 六、来源

- 计划口径：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`（P19 第 31-34 行 + 红线段）
- 方法口径：`_fist_meta_prompts/bug_hunt_prompt.md`（T0r115）
- 台账：`reports/bughunter-coverage.md`（T0r116，G1~G10 / §5 顺位）
- 既有触发链：`scripts/explore_watchdog_wrapper.ps1`、`scripts/explore_watchdog_hidden.vbs`、`temp/explore_watchdog/watchdog_20261125_1930.jsonl`
- 既有同类工具：`scripts/autoplan.py`（cmd_exec 轮转 / rota_state）、`scripts/fist_dispatch.py`（评估后未采用）
- 池面真源：`.fist-mbt/data/autoplan.db`（T0r136 落盘读数）
