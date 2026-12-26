# R39 唤醒巡检报告（2026-11-24）

## 一、结果摘要

本轮抓到 **1 条机制缺口**（立账 BUG-651，`memory/bugs.md`）与 **1 枚潜伏恒红格**，均非内容缺陷、不属 Round C 队列：

| # | 发现 | 性质 | 现读证据 |
|---|---|---|---|
| 1 | CI 从不跑整轮电池 ⇒ `run_guards.CASES` 里 expect!=0 / allow 的格在远端零执行面 | 机制缺口（BUG-651） | 10 格中 6 格 CI 零命中；两枚活样本本体在 `.github/workflows` 全 9 yml 零命中却实跑 rc=1 |
| 2 | `check_usage_tool_count.py` 以 `case(expect=0)` 登记而实跑 rc=1 | 电池潜伏恒红格（同族，未单列号） | `python scripts/check_usage_tool_count.py` rc=1，4 处漂移 |
| 3 | `USAGE.md:245` §6 `board_ascii` 参数列漏写 `group_by` | 真文档漂移（真源有该属性） | 真源 `src/server/server.mbt` schema 含 `group_by`；判据双向对表咬住 |

**未落码**：三条修复点（`USAGE.md`、`scripts/run_guards.py`、`.github/workflows/*.yml`）全部位于他方并发 WIP 或 CI 可视面，按禁区意识只出方案 + 挂账，不在本轮动。

**新发现的价值判断**：第 1 条是本轮真正的新东西——此前各轮只逐格看判据读数，没人问过「CI 到底跑不跑这些格子」。查清后确认：`ci.yml` 对 run_guards 只有 `--selftest` 与 `--list` 两次调用（ci.yml:272-273），`--list` 只报计数不判期望 ⇒ **known-red / diag / tolerant 四类格在 CI 面结构性不可见**，销账链只靠本地电池，而 `check_known_red_until.py` 正是管这条链的尺、它自己也零 CI 面。

## 二、并发 WIP 面（本轮未碰）

| 文件 | mtime | 状态 |
|---|---|---|
| `src/store/store_sqlite.mbt` | 11-24 18:49 | BUG-650 修复 WIP（他方） |
| `scripts/run_guards.py` | 11-24 19:55 | 他方改动进行中（真源读数随之移动） |
| `src/server/server.mbt` | 11-24 19:49 | 工具真源 194→196（他方加工具） |
| `USAGE.md` | 11-24 18:10 | 他方计数改写中（:170/:724 已改，:245 未改） |

`git diff --cached --name-only` 暂存面为空。`memory/bugs.md` 无未提交改动（`git status` 对该路径无输出）⇒ 本轮追加 BUG-651 不与他方冲突。

⚠️ **读数随时间漂移已在同一轮内实测到**：`check_usage_tool_count.py` 本轮先读「真源 194」后读「真源 196」，而同一时刻 `check_doc_surface.py --selftest` 的 J14 仍按 194 判 ⇒ 两把计数尺的**真源口径不一致**（一个读活体 tools/list、一个读注册表）。已在 BUG-651 evidence ⑤ 登记，本轮不裁决归谁。

## 三、查明细（可复现读数）

### 3.1 CASES 枚举（importlib 导入 `scripts/run_guards.py`）

```
CASES 总 184    expect!=0|allow 格: 10    Counter({'diag': 9, 'known-red': 1})
```

| script | argv | expect | allow | CI 命中 | kind |
|---|---|---|---|---|---|
| check_plan_location.py | [] | 1 | - | **否** | known-red |
| check_branch_ancestry.py | [] | 1 | - | 是（gate.yml:50） | diag |
| check_delivery_gap.py | [] | 1 | - | **否** | diag |
| check_worktree_hygiene.py | [] | 0 | (0,1) | **否** | diag |
| check_plan_landing.py | [] | 1 | - | 是（ci.yml:99/274/285） | diag |
| check_output_validate.py | [] | 2 | - | **否** | diag |
| check_deployment_freshness.py | [] | 0 | (0,1,2) | **否** | diag |
| cleanup_artifacts.py | ['--check'] | 0 | (0,1) | 是 | diag |
| fist_gate.py | [] | 0 | (0,2) | 是 | diag |
| check_ofm_endpoint.py | [] | 0 | (0,1,2,3) | **否** | diag |

反向差集（CI 跑但电池无格的 `check_`/`e2e_`）：`blackbox/e2e_heartbeat_xproc.py`、`blackbox/e2e_http_contract.py`、`blackbox/e2e_irm_line.py`、`blackbox/e2e_native_heap_probe.py`、`blackbox/e2e_reserve_xproc.py`。

### 3.2 两枚活样本（本体 CI 零命中 + 实跑红）

```
grep -rn "usage_tool_count\|known_red_until\|plan_location" .github/workflows/   → 三个名字全零命中

python scripts/check_usage_tool_count.py      → rc=1
  RED USAGE.md:170 计数漂移：写 194 而真源是 196
  RED USAGE.md:724 计数漂移：写 194 而真源是 196
  RED USAGE.md:245 §6 board_ascii 参数列漏写 group_by（活体 schema 有）
  USAGE 工具面对表：真源计数 196，活体 194 工具，4 处漂移/虚报/失锚/豁免过期

python scripts/check_known_red_until.py       → rc=1
  [known-red] 共 1 条 · [违规] 1 条：✗ [无有效到期日] check_plan_location.py
```

### 3.3 旁证读数

- `run_guards.py --list`：尺 173 / CI 面 49 / 电池面 129 / **缺执行面 2**（`pack_exe_to_md.py`、`blackbox/e2e_web_agent_p1.py`）/ 门禁尺 139 / 豁免 25 / 未归类 1。README:286 锚点仍写 `rulers=171 … missing=0 gate=138` ⇒ `check_battery_count_doc.py` rc=2 同源（缺面脚本未同批给执行面，判例-5 族第六次形态）。
- `run_guards.py --selftest`：rc=1，`repo-current-has-no-orphan-guard got=1 want=0`（同族：自检也不进 CI 判据）。
- `check_doc_surface.py --selftest`：rc=2 —— 这是**设计内的**「先判尺子再判被测」：J14 在真实现状面就红（10 处自述 188 vs 真源 194），不是尺子坏。
- `run_guards.py:712` 与 `:716` 重复声明 `case("check_fmt_gate.py", "--selftest")`（顺带发现，未落码）。

## 四、防线方案（只出方案，不落码）

三条修复点全在禁区，按「出方案 + 挂账」处理：

**A. `USAGE.md:245` 补 `group_by`（最小、零风险，单行）**
```
改前: | `board_ascii` | 实时任务看板：按状态分组 + 深度缩进渲染，一眼看项目全貌 | namespace(可选，空=全部) |
改后: | `board_ascii` | 实时任务看板：按状态分组 + 深度缩进渲染，一眼看项目全貌 | namespace(可选，空=全部) group_by(可选 status|butler，默认status) |
```
同批 `python scripts/gen_plugins.py`（USAGE 是插件态投影真源之一），再跑 `python scripts/check_usage_tool_count.py` 求 rc=0。
⚠️ 该行属他方 WIP 面（`USAGE.md` 18:10 起被他方改），本轮不动；且**计数漂移会再来**——真源此刻正在 194→196 移动。

**B. `run_guards.py` 的恒红格转正（known-red 带 until）**
```
case("check_usage_tool_count.py")
  → expected("check_usage_tool_count.py", 1,
             "known-red：USAGE §6 board_ascii 漏写 group_by（F094 引入侧 2cbb0d69b，USAGE 该行停在 84bddb299）；A 步落地即翻红逼转正",
             until={"kind": "rc", "value": 0, "script": "check_usage_tool_count.py", "argv": []},
             blame="subject")
```
前置：`check_known_red_until.py` R1 要求 known-red 必须有 `until`（三选一 rc/contains/manual+deadline）、R2 条件满足即判「该销账」⇒ 不转就是永久噪音。同批必须改 README `BATTERY-REGISTRATION` 锚点并跑 `check_battery_count_doc.py` 自证（gate/exempt 键不变、`missing` 需重算）。

**C. 机制面（BUG-651 主体，需 owner 裁决方向）**
- (C1) 给 run_guards 加**格子级执行面门**：`expect!=0` / `allow` 的格若在 `.github/workflows` 无同名步骤则红 —— 这是本仓 G1「每把尺必须有执行面」的格子级版本，把 §3.1 那张 6 格清单变成常驻锁。
- (C2) 或 CI 增一步裸跑 `run_guards.py` 并按 kind 分档（gate 硬判、known-red/diag/tolerant 只报不判），使销账链远程可见。
- ⚠️ 两条都动 `.github/workflows/*.yml`（他方可视面）与 `scripts/run_guards.py`（WIP 中），**须等 WIP 收口 + owner 批准**；本仓已有判例：CI 位置纪律要求硬门放在 Migrate 之后，改动 workflow 需连带核 ci.yml:520-546 的同类注记。

## 五、不改码边界与遗留风险

- 未改任何代码：`src/**`、`scripts/`、`.github/`、`USAGE.md` 全部未碰。
- **读数不稳定是本轮最大风险**：同一轮内真源计数 194↔196 移动，`server.mbt`(19:49) 与 `run_guards.py`(19:55) 仍在写 ⇒ §3 的表格是**时点读数**，不是稳定基线。下一轮复算时若数字变化，属他方 WIP 推进而非本报告错误。
- 两把计数尺真源口径不一致（`check_usage_tool_count` 读活体 tools/list vs `check_doc_surface` J14 读注册表）⇒ 可能出现「一把绿一把红」的互指假象，已在 BUG-651 evidence ⑤ 留痕，建议单独一轮裁决统一到单一真源。
- Round C 队列状态未变：BUG-527 `[medium] OPEN`（治本已被 2026-11-02 A/B 裁决否决，**严禁重跑**）、BUG-530 `[medium] FIXED`。本轮发现与该队列无关。
- `memory/bugs.md` 新增 BUG-651 后最大号为 651。

## 六、FIST 闭环

- ns=`wakeup-patrol`，链路：`publish`（human_steward 特权路径）→ `agent_acl_grant(agent_id=<AGENT>, can_write=true)` → `claim` → `execute` → `submit` → `verify` → `get` 终审。
- publish 成功绝不重发；TID 提取用 `grep -oE 'T0r[0-9]+'`（r318 稳健口径，对 notice 行免疫）。
- 若首格探活冷启动超时，按「报账留痕 + 下轮补步」处理，不冒名报绿。

## 七、资源消耗与来源

- **资源**：定向读取/枚举 ~20 次；一次 importlib CASES 枚举；一次并发 explorer 只读普查（201 轮预算耗尽前回传，其结论已由本统帅独立复核关键三项）；**无长构建、无 `moon test`**（本轮零改码 ⇒ 无编译面可验，符合 VERIFY 跳过条件）。
- **来源**：全部读数为**本机现读**（2026-11-24 19:09–20:32）。关键文件时间戳：`memory/bugs.md` 17:58:34、`USAGE.md` 18:10:53、`src/server/server.mbt` 19:49:31、`scripts/run_guards.py` 19:55:36。
- **任务分配**：本轮为单 agent 调查 + 1 个 explorer 子代理并发普查（派单理由：CASES↔CI 差集是纯机械枚举，适合子代理隔离产出）；终审由统帅本人完成，子代理的每条结论均以自己的命令复核（§3.1 表与 §3.2 读数均为本统帅实跑）。
- **超额内容**：§3.3 的 `run_guards --selftest` rc=1、重复 case 声明、CI-only 反向差集五项，均属附加发现，未落码、未单列号。

## 八、后续建议（下一轮）

1. **优先**：确认 `USAGE.md` / `run_guards.py` WIP 是否收口；收口后按 §四 A + B 一次落地（A 单行 + gen_plugins 同批；B 带 until + README 锚点同批），验收 = `check_usage_tool_count.py` rc=0 且 `check_known_red_until.py` rc=0。
2. **BUG-651 主体**（C 方向）需 owner 裁决：C1 格子级执行面门 vs C2 CI 增裸跑步。裁决前不动 workflow。
3. **两把计数尺真源口径对齐**单独一轮：`check_usage_tool_count`（活体 tools/list）与 `check_doc_surface` J14（注册表）当前读数不同（196 vs 194），须定唯一真源，否则互指假象会反复出现。
4. 顺带小单：`run_guards.py:712/716` 重复 case 去重（一行删除）。
5. 缺执行面 2 份（`pack_exe_to_md.py`、`blackbox/e2e_web_agent_p1.py`）需各给执行面（判例-5 族），但二者均属他方 WIP（`pack_exe_to_md.py` 有未提交改动）⇒ 待收口。
6. 若 src 仍占用，继续非阻塞巡检（候选：OFM 端点探活、BUG-636 接线半复核、`check_host_installable`）。

