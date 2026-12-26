# T0r93 守护器陈旧端口扫描 · 只读盘点报告

- **任务**：P13 `2026-11-25-svc-registry-liveness` / 工作项 T0r93
- **执行身份**：freebuff
- **动作性质**：**只读盘点**（零杀进程、零写注册表、零 spawn；仅一次 `--selftest` 纯函数自检）
- **扫描时刻**：本地 `2026-11-25T15:55:09 +0800` = UTC `2026-11-25T07:55:09Z`
- **判据真源**：`scripts/gateway_guardian.py:78` 的 `SERVICE_PORTS`（六服务矩阵）
- **本报告路径**：`fist-mbt/reports/2026-11-25-T0r93-gateway-stale-port-scan.md`

---

## 一、结论（一句话）

全盘命令行含 `fist_gateway.py --service-id <sid>` 的真守护器进程 **8 个**，分属 **8 个不同 sid**、
占用 **8 个不同端口**；其中 **6 个在守护器真源内**（健康、被守护），
**2 个不在真源内**（`svc-xiaoquan@18650`、`svc-workbuddy@18646`）。
**本轮未发现「同 sid 多实例叠加」与「注册表 pid 与监听不符」两类残留**
（计划背景里点名的 18641×7、18643×4、18642 陈旧 svc-marvis 在本读数下均已消失）。

⚠️ **口径校正（重要，影响计划定案）**：18641 / 18643 / 18642 三处「冗余实例」在当前读数下
**已不存在**（详见 §4「计划读数 vs 本轮读数」）。计划文档 `fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md`
第 12–13 行与 `.fist-mbt/data/autoplan-plans.json` P13 的 T0r97 描述仍按旧读数书写 ⇒
**计划文档滞后于现状**，T0r97 的清理对象在本轮为空。建议 owner 裁决是否改口径或重扫。

---

## 二、扫描面与判据（可复现）

| 项 | 值 |
|---|---|
| 进程枚举 | `Get-CimInstance Win32_Process`（全量）+ psutil 契约表 680 条 |
| 匹配式 | 命令行含 `fist_gateway.py` **且**含 `--service-id` |
| 监听面 | `Get-NetTCPConnection -State Listen`，窗口 `18635–18700` |
| 真源面 | `scripts/gateway_guardian.py:78` `SERVICE_PORTS` |
| 注册表面 | `.fist-mbt/data/agent-services.db` 表 `agent_service` |
| 状态面 | `.fist-mbt/data/gateway-guardian.state.json` |
| 日志面 | `.fist-mbt/data/guardian-logs/guardian.log`、`temp/gateway-<sid>.log` |

判据定义：**陈旧端口 = 进程为 `fist_gateway.py` 网关、其 `--port` 值不在 `SERVICE_PORTS` 的 6 个端口内**。
按 sid 计：**真源外 sid 数 = 2**（`svc-xiaoquan` / `svc-workbuddy`）；按进程计：**2/8**。
（若改按「注册表有登记即不算陈旧」，则两者均已在册、该口径下为 0 —— 故本报告以**守护器真源口径**为准，并同时给注册表面。）

---

## 三、八进程全清单（PID ↔ 端口 ↔ 真源 ↔ 注册表 ↔ 心跳 五路一致）

| # | PID | service_id | 端口 | 绑定 | 解释器 | 真源内 | 注册表 status / pid / listen_addr | /health |
|---|---|---|---|---|---|---|---|---|
| 1 | 10324 | svc-atomcode | 18640 | 0.0.0.0 | Marvis py311 | ✅ | running / 10324 / 0.0.0.0:18640 | alive ✅ |
| 2 | 9144 | svc-codearts | 18641 | 0.0.0.0 | Marvis py311 | ✅ | running / 9144 / 0.0.0.0:18641 | alive ✅ |
| 3 | 48764 | svc-freebuff | 18643 | 0.0.0.0 | Marvis py311 | ✅ | running / 48764 / 0.0.0.0:18643 | alive ✅ |
| 4 | 33436 | svc-marvis | 18644 | 0.0.0.0 | Marvis py311 | ✅ | running / 33436 / 0.0.0.0:18644 | alive ✅ |
| 5 | 41860 | svc-webai | 18645 | 0.0.0.0 | Marvis py311 | ✅ | running / 41860 / 0.0.0.0:18645 | alive ✅ |
| 6 | 11972 | svc-agent | 18649 | 0.0.0.0 | Marvis py311 | ✅ | running / 11972 / 0.0.0.0:18649 | alive ✅ |
| 7 | **19596** | **svc-xiaoquan** | **18650** | **127.0.0.1** | Loomy python-runtime 3.13.13 | ❌ | running / 19596 / 127.0.0.1:18650 | alive ✅ |
| 8 | **50588** | **svc-workbuddy** | **18646** | **127.0.0.1** | WindowsApps python.exe | ❌ | running / 50588 / 127.0.0.1:18646 | alive ✅ |

- **8 端口各 1 个监听者**：无 `SO_REUSEADDR` 多实例叠加（每端口 LISTEN pid 唯一）。
- **注册表 pid ↔ 真实监听 pid**：8/8 完全一致（计划背景所述 `session_pid=43200` 类失配**当前不存在**）。
- **/health**：8/8 `alive=true`，回包 `pid` 与上表逐个相符。

### 真源外两条的完整命令行（逐字）

```
PID 19596  C:\Users\victo\AppData\Local\Loomy\python-runtime\3.13.13-09efd5c6\python.exe
  scripts/fist_gateway.py --service-id svc-xiaoquan --port 18650 \
  --db .fist-mbt/data/agent-services.db --host 127.0.0.1 \
  --api-key-file .fist-mbt/data/svc-xiaoquan.apikey \
  --audit-log temp/gateway-svc-xiaoquan.log

PID 50588  C:\Users\victo\AppData\Local\Microsoft\WindowsApps\python.exe
  scripts/fist_gateway.py --service-id svc-workbuddy --port 18646 \
  --db .fist-mbt/data/agent-services.db --host 127.0.0.1 \
  --api-key-file .fist-mbt/data/svc-workbuddy.apikey \
  --audit-log temp/gateway-svc-workbuddy.log
```

（注：本机 Python 对 argv[0] 显示为 `python3.13.exe` 时取 CIM 记录；CIM 里该进程 `Name=python3.13.exe`。）

### 误报排除（本扫描必然自命中，必须点名）

| PID | 名称 | 判定 |
|---|---|---|
| 17040 | atomcode.exe | **误报**：本会话 agent 自身，命令行是 `-p "<任务文本>"`，文本里含 `fist_gateway.py --service-id` 字样 |
| 50340 / 47600 / 536 | bash.exe ×2 / powershell.exe | **误报**：本次扫描命令自身的进程链（父 PID 17040 → 17040 的子链） |

⇒ 三条误报全部由「扫描命令的文本自身」引入，已按「是否为 `fist_gateway.py` 可执行入口 + 是否真监听端口」两条件剔除。

---

## 四、计划读数 vs 本轮读数（对账）

计划文档第 12–13 行 / T0r97 声称的冗余态，在本轮**全部不成立**：

| 计划声称 | 本轮实测 | 判定 |
|---|---|---|
| 18641 上 7 个 svc-codearts | 18641 上 **1 个**（pid 9144） | 计划滞后 |
| 18643 上 4 个 svc-freebuff | 18643 上 **1 个**（pid 48764） | 计划滞后 |
| 18642 上 2 个 svc-marvis（陈旧端口） | **18642 无任何监听**；18644 上 1 个 svc-marvis | 计划滞后 |
| svc-marvis 注册表 `listen_addr=127.0.0.1:18642`、pid=47364 | 注册表现为 `0.0.0.0:18644`、pid=33436 | 已被后续实例心跳覆盖 |
| svc-atomcode `session_pid=43200` vs 实际 26296 | 注册表 10324 = 监听 10324 | 已一致 |

**旁证（非本轮扫描的直接目标，但同族证据）**：`.fist-mbt/data/gateway-guardian.state.json`
里记的 6 个 pid（26296/41536/32624/35616/18800/6392）**全部与当前监听 pid 不符**，
`last_ok` 年龄 ≈ **7721–7953 秒（约 2.2 小时）**，而 `guardian.log` 最近一行是 `15:52:45 [SUM] 6/6 活体`
（≈ 3 分钟前）⇒ 守护器**仍在跑**，但它的 state 文件自约 2 小时前起就没再更新。
⇒ 这是 `check_once()` 的状态写回与实际拉起 pid 之间的脱节，属 P13 的 T0r94（注册表现实核对）
与 T0r92（多实例检出）应覆盖的缺口；**T0r93 只做陈旧端口识别，不在本任务范围内修它**。

---

## 五、守护器脚本现状（为 T0r92~T0r96 提供的起点事实）

> ⚠️ **并发漂移记录（本轮实测）**：本报告扫描期间 `scripts/gateway_guardian.py` 被并发改写
> —— 首次读取时 **792 行 / mtime 早于本轮**，复跑 `--selftest` 时已变成 **1199 行 /
> `mtime=2026-11-25T15:56:49`**（即本轮扫描开始后的 1 分钟内），文件体积 51,578 字节、未 git 跟踪。
> 结论：P13 的实现面正由另一执行流并行落地，T0r92~T0r96 的多数内容可能已被覆盖。

- `scripts/gateway_guardian.py` **未被 git 跟踪**（`git ls-files` 空、`git status` 显示 `??`）
  ⇒ 提交时须新建跟踪面，且遵守仓库「往 `scripts/` 加 `.py` 必须同批给执行面」纪律
  （`check_battery_count_doc` 会因缺执行面 FATAL）。
- **新版已实现（T0r93 的判据面已落进守护器，逐字核对如下）**：
  - `parse_gateway_port(cmdline)`：`--port N` / `--port=N` 两种写法；解析不到回 `None`
  - `is_gateway_cmdline(cmdline)`：按 `GATEWAY_SCRIPT_MARKER` 判定，分隔符与大小写不敏感
  - **`find_orphan_gateway_ports(processes, known_ports=None)` ⇒ `{pid: port}`**
    = 命令行是网关、但端口不在 `SERVICE_PORTS` 真源内 —— 即计划定义的「陈旧端口」
  - `is_multi_instance(pids)`（判据一，≥`MULTI_INSTANCE_MIN`）、`registry_pid_verdict(...)`（判据三）
  - 模块级总开关 `REQUIRE_PID_IS_LISTENER = True`（让 `registry_pid_verdict` 可被变异对照改坏）
  - 人工闸门 `--prune-orphan`（与 `--force-restart` 同款显式确认形状）
- **T0r93 判据交叉验证（本轮用新函数实跑，非引用实现）**：
  以 psutil 全量契约表（680 条）喂 `find_orphan_gateway_ports(known_ports={六端口})` ⇒
  **`{19596: 18650, 50588: 18646}`** —— 与本报告 §2/§3 由 CIM+监听面独立得出的两条陈旧实例
  **完全一致**。⇒ 两条独立路径同解，T0r93 的结论已被新实现复现确认。
- `selftest` 实测：**33 格全绿，rc=0**（反解族：`B×2 / C×7 / G×2 / L×12 / M×10`），
  其中 `L×12` 即多实例检出 + 陈旧端口识别 + pid/监听不符三判据族
  （含 `L7-orphan-mutation-red` / `L12-pid-mutation-red` 两处变异对照）。

---

## 六、验证证据（本轮实际执行的读操作）

| 检查 | 命令 / 来源 | 结果 |
|---|---|---|
| 全量进程命令行 | `Get-CimInstance Win32_Process` 过滤 `fist_gateway` | 5 条命中 → 2 真 + 3 误报 |
| 监听面 | `Get-NetTCPConnection -State Listen` @ 18635–18700 | 8 行，端口唯一 |
| 契约表交叉 | psutil `process_iter(['pid','cmdline'])` | 680 条；8 个监听 pid 的命令行全部为 `fist_gateway.py` |
| 注册表面 | sqlite `select * from agent_service` | 9 行（6 矩阵 + xiaoquan/workbuddy + svc-autoclaw registered 空行） |
| 探活 | `curl http://127.0.0.1:<p>/health` × 8 | 8/8 alive，pid 逐一对齐 |
| 审计日志新鲜度 | `stat temp/gateway-<sid>.log` | 7/8 mtime 在 30s 内；svc-webai mtime `14:03:47`（71 分钟前，与该行无请求流量一致，非故障） |
| 守护器自检 | `python scripts/gateway_guardian.py --selftest` | **SELFTEST OK: 33 格（B×2 / C×7 / G×2 / L×12 / M×10），rc=0** |
| T0r93 判据交叉验证 | `find_orphan_gateway_ports(psutil 契约表)` @ 新实现 | `{19596: 18650, 50588: 18646}`，与独立扫描一致 |
| 单实例锁 | `.fist-mbt/data/gateway-guardian.lock.held` | 存在，10 个历史 pid 行 ⇒ 守护器运行中 |

> **未做的事**（明确划出边界）：未杀任何进程、未改任何注册表字段、未改 `SERVICE_PORTS`、
> 未新增/修改任何仓库文件（本报告除外）、未调用 `--force-restart`、未写哨兵文件。

---

## 七、缺口与风险

1. **口径分叉**：`SERVICE_PORTS`（守护器真源）与 `agent_service` 注册表**已经不一致**
   （注册表 9 行 vs 真源 6 行）。P13 的 T0r94「注册表 ↔ 监听 pid 比对」若不先统一这个分叉，
   会把 xiaoquan/workbuddy 判成「真源外的异常」还是「合法新增」取决于读哪一面 ⇒ **建议先立真源口径**。
2. **`svc-webai` 审计日志 71 分钟未动**：`/health` 仍 alive，但该行自 `14:03` 起无工具调用记录；
   属「活着但可能闲置」，不是本次判据范围，点名供 owner 判断是否回收。
3. **state.json 与实况脱节**（§4 末）会让 T0r92 的多实例计数**基于错数据**：若某轮按 state 里的 pid
   去 `net_connections` 反查，会得出「无人监听」的错误结论。建议 T0r92 实现时**只信 `net_connections` 实时面**。
4. **本报告本身是未跟踪新文件**：按仓库纪律，提交时不得顺手 `git add -A`，须逐个列路径。

## 八、给 T0r97 的输入

- **白名单内的可清理对象（按本轮实况）**：空 —— 18641/18643 已各 1 实例，18642 无监听。
- **真源外待裁决对象**：`svc-xiaoquan@18650`（pid 19596）、`svc-workbuddy@18646`（pid 50588）。
  二者 `/health` 均活、注册表均 running 且 pid 一致 ⇒ **在确认它们是否属于正式服务矩阵之前，不应清理**。
  清理属不可逆动作，红线要求「命令行含本服务 `--service-id` 且能确认为网关进程」+ 显式 `--yes`，本任务不代做。

## 九、建议入档位置

- 本报告：`fist-mbt/reports/2026-11-25-T0r93-gateway-stale-port-scan.md`（已落盘）
- 计划侧：T0r93 收尾；并把 §4 的「计划读数滞后」结论回写到
  `fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md`（属 T0r96 门禁/对表面，本任务不越权改计划文档）
