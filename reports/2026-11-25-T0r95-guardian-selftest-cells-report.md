# T0r95 自检补格：守护器三条活体口径判据的合成夹具

## 结果摘要

给 `scripts/gateway_guardian.py` 的三条活体口径判据补上 `--selftest` 合成夹具格：

| 判据 | 纯函数（新增） | 自检格 |
|---|---|---|
| 多实例检出 | `is_multi_instance(pids)`（L512，阈值常量 `MULTI_INSTANCE_MIN=2`，L459） | L1 / L2 / L3 / L4(变异) |
| 陈旧端口识别 | `find_orphan_gateway_ports(processes, known_ports=None)`（L537），辅助 `parse_gateway_port`（L517）+ `is_gateway_cmdline`（L530） | L5 / L6 / L7(变异) |
| pid 与监听不符判非活 | `registry_pid_verdict(session_pid, listener_pids)`（L559），开关 `REQUIRE_PID_IS_LISTENER=True`（L463） | L8 / L9 / L10 / L11 / L12(变异) |

自检读数：**21 格 → 33 格，rc=0**（`SELFTEST OK: 33 格（反解：B×2 / C×7 / G×2 / L×12 / M×10）`）。

## 证据

1. **基线（改动前实跑）**：`python scripts/gateway_guardian.py --selftest` → `SELFTEST OK: 21 格 … rc=0`。
   当时守护器只有「单占用者反查」（`find_port_owner`），三条判据一条都不存在 —— 补格的前提是先把判据落成纯函数。
2. **纯函数面**（零 IO、不写盘、不杀进程，故自检可全合成）：
   - `distinct_listener_pids` 归一（去重排序、读不到回空表）；`is_multi_instance` 只比阈值；
   - `find_orphan_gateway_ports` 扫 `{pid: cmdline}`，命中「是网关 + 端口不在 `SERVICE_PORTS` 真源」即入表；
   - `registry_pid_verdict` 三态：监听集空 ⇒ `unknown`（不猜）、pid 不在集内 ⇒ `dead`、其余 `alive`。
3. **变异对照（真实改代码，非注释）**：把源码副本临时替换后跑 `--selftest`，三次各翻红且命中对应格：
   | 变异 | 结果 |
   |---|---|
   | `MULTI_INSTANCE_MIN = 999` | rc=1，`L2-multi-two-trigger` 红 |
   | `GATEWAY_SCRIPT_MARKER = "gateway_typo"` | rc=1，`L5-orphan-stale-port-found` 红（`{}`） |
   | `REQUIRE_PID_IS_LISTENER = False` | rc=1，`L9-pid-not-listener-dead` + `L11-pid-garbage-unknown` 红 |

   三个变异副本已删（`temp/mutcheck/` 清理完毕）。
4. **只读盘点（工作项 5 的实况半）**：`--status` 六端口 6/6 ALIVE，rc=0；本任务未产生任何 spawn、未改注册表 status。

## 分析

- 为什么先落纯函数再补格：原文件的三条判据只有「单占用者」这一种形状（`find_port_owner` 返回单个 pid），既无多实例也无陈旧端口扫描；夹具没有断言对象就会变成空转（本仓 BUG-514 的失效形态）。
- 判据三做成**开关 + 三态**而不是布尔：`unknown` 是刻意的失败安全位 —— 读不到监听集时若回 `alive` 就是「死进程判活」，与计划背景里注册表被陈旧实例劫持的形态同源。
- 阈值/标记/开关都提为模块常量，是为了让 `--selftest` 能真的改坏它们证明锁会翻面（判例-29：机制格 ≠ 实现路径格）。

## 缺口与风险

1. **本轮只补「判据 + 夹具」，未接线真实巡检**：`check_once` / `write_status` 仍是原样，三条判据目前无人调用（纯函数级覆盖，端到端未验）。这是计划工作项 1–3/5 的范围；把它们合并进来会引入 spawn / 改 status 等副作用，超出「只读盘点/最小改动」。
2. **`write_status` 未加「实例数 / 陈旧端口」两列**（工作项 5），因此本轮 `--status` 的 6/6 不能说明陈旧端口已被识别 —— 只是既有健康面读数。
3. 并发面提示：`scripts/gateway_guardian.py` 当前是**未跟踪**文件，且在我作业期间行数从 792 变为 1075（他方在改同一文件）。提交时若整份落盘会带走他方 WIP，须按路径+单文件精确处理。
4. `session_listen_addr` 与实际 listen_addr 不一致只记 WARNING 这一格（工作项 3 后半）尚未做夹具。

## 后续建议

- 接线顺序建议：先 `write_status` 增两列（只读、零副作用）→ 再把三条判据接进 `check_once`（告警 + 哨兵 + 自动路径只改 `status`）。
- 工作项 6「立单清理现存残留」含杀进程（不可逆），需白名单闸门 + 人工确认，不在本轮范围。
- 若继续补 `session_listen_addr` 夹具，注意它依赖真源比对形状（`registry_listen_addr == actual`），建议同样做成纯函数 + 变异对照。

## 来源

- 计划单：`fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md`（工作项 4）
- 实现：`scripts/gateway_guardian.py`（判据块 L448–570，自检 L 族 L1137–1184）
- 命令：`python scripts/gateway_guardian.py --selftest`（rc=0）、`--status`（rc=0，6/6 ALIVE）
