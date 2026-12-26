# T0r92 · 守护器多实例检出 — 交付报告

- **任务**：`T0r92`（autoplan）· 工作项 1「守护器多实例检出」
- **执行身份**：atomcode
- **日期**：2026-11-25
- **计划真源**：`fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md` L30-32
- **改动面**：`scripts/gateway_guardian.py`（单文件，最小改动）
- **红线遵守**：只读盘点 / 不自动杀进程；不可逆动作只出方案

---

## 一、结果摘要

每轮巡检现在对六个真源端口各取一次 `LISTEN` 进程计数，并按实例数分流：

| 实例数 | 动作 | 说明 |
|---|---|---|
| `0` | `spawn` | 没人听 ⇒ 走既有拉起链（未新增逻辑） |
| `1` | `keep` | 保持现状（即原 `port_open()` 路径） |
| `>=2` | **`alert`** | 输出 `[ALERT]` 告警行 + 写 `patrol_trigger`，**不杀** |
| 读不到（psutil 缺失） | `unknown` | 计数缺失 ⇒ 跳过计数分支，**不猜、不动手** |

> **不改任何既有定案**：`sO_REUSEADDR` 下多进程 LISTEN 属允许形态，「有几个」不等于「该杀哪个」。
> 归属判定与清理仍只经人工闸门 `--force-restart <port> --yes`。

### 产出物路径（本任务唯一改动文件）

```
scripts/gateway_guardian.py
```

新增/改动的三处面（均在同一文件内）：

1. **`listen_pids(ports)`** —— 三态读数，复用 `psutil.net_connections(kind="tcp")`，
   一次全表枚举取回全部真源端口的 `{port: {pid,...}}`；psutil 不可用或枚举异常 ⇒ `None`。
   只数 `LISTEN`、只认真源端口、按 pid 去重。
2. **`instance_action(count)`** —— 纯函数决策（无 IO、无副作用），阈值读**单一真源**
   `MULTI_INSTANCE_MIN`（P13 判据段常量），本函数内不留第二份副本。
3. **`check_once(state)`** —— 每轮先 `listen_pids` 取全端口计数，再逐端口按
   `instance_action` 分流；`alert` 分支输出 `[ALERT]` 并调
   `touch_patrol_trigger("guardian_multi_instance", sid)`，同时把
   `multi_instance` / `instance_count` / `last_multi_instance` 落进 state。

---

## 二、证据（实测读数，非自述）

### 2.1 改造前基线（六端口实况）

```
18640 LISTEN_count= 1 [('0.0.0.0', 18640, 10324)]
18641 LISTEN_count= 1 [('0.0.0.0', 18641, 9144)]
18643 LISTEN_count= 1 [('0.0.0.0', 18643, 48764)]
18644 LISTEN_count= 1 [('0.0.0.0', 18644, 33436)]
18645 LISTEN_count= 1 [('0.0.0.0', 18645, 41860)]
18649 LISTEN_count= 1 [('0.0.0.0', 18649, 11972)]
```

### 2.2 自检（含变异对照）

```
$ python scripts/gateway_guardian.py --selftest
SELFTEST OK: 44 格（反解：B×2 / C×7 / G×2 / L×12 / M×10 / N×3 / R×8）
rc=0
```

本轮新增 **N 族 3 格**（N1 计数口径 / N2 分流阶梯 / N3 阈值变异对照）。

**内存变异实证**（证明锁真的在看，不是恒绿）：

| 变异 | 改坏的实现 | 结果 |
|---|---|---|
| A | `listen_pids` 去掉 `status != "LISTEN"` 过滤 | `SELFTEST FAIL: 1/44` → N1 红（ESTABLISHED 被计入） |
| B | `instance_action` 阈值改成永不告警 | `SELFTEST FAIL: 2/44` → N2 + N3 双红 |

两发变异都翻红且 rc=1 ⇒ N 族不是恒绿锁。

### 2.3 实跑（真端口）

```
$ python -c "... listen_pids + instance_action ..."
live listen_pids: {18640:[10324], 18641:[9144], 18643:[48764],
                   18644:[33436], 18645:[41860], 18649:[11972]}
instance_action per port: 六端口全 'keep'

$ python scripts/gateway_guardian.py --status
[ROW] 18640 svc-atomcode ALIVE pid=10324  实例=1  reg=ok
[ROW] 18641 svc-codearts ALIVE pid=9144   实例=1  reg=ok
[ROW] 18643 svc-freebuff ALIVE pid=48764  实例=1  reg=ok
[ROW] 18644 svc-marvis   ALIVE pid=33436  实例=1  reg=ok
[ROW] 18645 svc-webai    ALIVE pid=41860  实例=1  reg=ok
[ROW] 18649 svc-agent    ALIVE pid=11972  实例=1  reg=ok
[SUM] 6/6 活体
rc=0
```

`python -m py_compile scripts/gateway_guardian.py` ⇒ COMPILE OK。

---

## 三、分析

### 3.1 为什么复用 `_owner_pids_via_psutil` 的口径而不是另起扫描

`_owner_pids_via_psutil(port)` 已是 `net_connections` 的权威反查面。新写的
`listen_pids` 走**同一次 `net_connections` 枚举**、同一 `LISTEN` 判定，只是把
「每端口各扫一遍全表」改成「一次取回全部端口」，避免判例「同一规则多份实现」
在两处漂移。计数与归属判定**分离**：前者只报数字，后者仍由
`find_port_owner` / `command_belongs_to` 负责，未被本次改动触碰。

### 3.2 并发撞车与收敛（重要）

执行期间 `scripts/gateway_guardian.py` 被**另一路 agent 并行编辑**（文件从 792 行
长到 1223 行，mtime 期间多次变化）。对方独立落地了 P13 活体口径判据
（`is_multi_instance` / `MULTI_INSTANCE_MIN` / `find_orphan_gateway_ports` /
`registry_pid_verdict`）及其自检 L 族 12 格。

**冲突点**：我最初也定义了同名语义的 `MULTI_INSTANCE_THRESHOLD = 2` —— 同一规则
两份常量。已收敛：删除我的副本，`instance_action` 改为消费对方的
`MULTI_INSTANCE_MIN`，全文件只剩一个阈值真源。

**分工边界**：L 族钉的是 `is_multi_instance`（P13 判据一），**不覆盖**我接进
`check_once` 的两个新面。故补 N 族 3 格专钉本实现路径 —— 否则把 `check_once` 的
接线整段拆掉，L 族照样全绿（判例-29「机制格 ≠ 实现路径格」）。

### 3.3 阈值口径的取舍

「同端口 `LISTEN` pid 数 >= 2」是**观测事实的计数**，不是「谁是异类」的判断。
多实例可能包含别的宿主/别的 agent 起的网关；`SO_REUSEADDR` 让多个进程共享端口
成为可能。因此检出只告警 + 留痕，清理交人工闸门 —— 与项目红线
「自动路径不杀不认识的人」一致。

---

## 四、缺口与风险

| # | 项 | 性质 | 处置 |
|---|---|---|---|
| 1 | **`scripts/gateway_guardian.py` 仍是 git 未跟踪文件**（`?? scripts/gateway_guardian.py`） | **既存缺口**（T0r83 报告 §3.10 已记，非本任务引入） | 本任务只做最小改动，**未**代替入索引/登记 |
| 2 | 未进 `run_guards.py` 电池、未接 CI | 既存缺口 | 同上 |
| 3 | 未跑 `>=2` 的真实场景端到端（当前实况 6 端口均 1 实例） | **验证缺口** | 已用合成夹具 + 内存变异替代证明检出路径有效；真实双开需临时起第二个网关实例，属有副作用动作，未做 |
| 4 | `listen_pids` 读的是「全系统 TCP LISTEN」，同端口可能有非网关进程 | 设计边界 | 这正是「只告警不杀」的原因；归属判定留给既有 `find_port_owner` |
| 5 | 并发编辑：文件可能在本报告写完后继续变化 | 风险 | 以本报告的实测读数为准；提交须走 scoped commit |

---

## 五、建议入档位置

- **当日日志**：`memory/2026-11-25.md` 追加一条（本文件同批）。
- **计划清单**：`fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md` 工作项 1 勾除
  （属他方/指挥官的动作，本报告只作建议）。
- **脚本登记**：`scripts/README.md` 的 `gateway_guardian.py` 条目**已经**写到
  「多实例（≥2 监听者）只告警 + 写 `temp/patrol_trigger.json`
  （event=`guardian_multi_instance`），不自动杀」——与本实现一致，无需改。

---

## 六、超额内容

无。本任务严格限定工作项 1；工作项 2（陈旧端口扫描）、3（注册表核对）、
4（自检补格）**均已由并发的另一路 agent 在同一文件落地**（P13 判据 + L 族 +
`check_registry_truth`），本任务不重复认领、不重复实现，只做阈值收敛与
N 族补格。

## 七、来源

- 计划真源：`fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md` L30-32
- 代码面：`scripts/gateway_guardian.py`（`listen_pids` / `instance_action` /
  `check_once` / `selftest` N 族）
- 前序实证：`reports/2026-11-25-T0r83-patrol-gate-report.md`
- 实测命令与读数：见本报告 §2
