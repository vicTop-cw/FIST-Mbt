# T0r97 · 立单清理现存残留（18641 7→1 / 18643 4→1）盘点与收敛报告

- 任务号：`T0r97`（ns `autoplan`，执行身份 `freebuff`）
- 任务真源：`fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md:43-44`
  「立单清理现存残留：经白名单闸门确认后清掉 18641（7→1）、18643（4→1）」
- 约束：**只读盘点 / 最小改动**；产出物写明路径
- 日期：2026-11-25
- 观察时点：`2026-11-25T15:52~15:55 +08:00`（本任务全部读数取自此窗口，非抄前序轮的数）

---

## 一、结果摘要

**结论：目标态已达成，本轮无需杀任何进程（不可逆动作执行次数 = 0）。**

计划书记载的冗余（18641 上 7 个 svc-codearts、18643 上 4 个 svc-freebuff）
在**本轮盘点时已不存在**：两端口当前**各 1 个 LISTEN 者**、**各 1 个网关进程**，
且该 pid 与注册表 `session_pid`、`/health` 回执三方一致。

| 端口 | 服务 | 计划书声称 | 本轮实测 LISTEN 数 | 实测 pid | 注册表 `session_pid` | `/health` pid | 判定 |
|---|---|---|---|---|---|---|---|
| 18641 | svc-codearts | 7 | **1** | 9144 | 9144 | 9144 | ✅ 已收敛 |
| 18643 | svc-freebuff | 4 | **1** | 48764 | 48764 | 48764 | ✅ 已收敛 |

六端口总览（同一时点）：

| 端口 | N_LISTEN | pid | 注册表匹配 |
|---|---|---|---|
| 18640 | 1 | 10324 | 10324 = svc-atomcode |
| 18641 | 1 | 9144 | 9144 = svc-codearts |
| 18643 | 1 | 48764 | 48764 = svc-freebuff |
| 18644 | 1 | 33436 | 33436 = svc-marvis |
| 18645 | 1 | 41860 | 41860 = svc-webai |
| 18649 | 1 | 11972 | 11972 = svc-agent |
| 18642 | 0 | — | （陈旧端口，本轮范围外，见 §五） |

⇒ **六端口各 1 个监听者、注册表 pid 与活体一致**（计划 L44 的收尾核对口径逐项成立）。

---

## 二、证据（全部本任务实跑，逐条可复现）

### 2.1 守护器只读盘点

```
python scripts/gateway_guardian.py --status     # rc=0
2026-11-25T15:52:45 [ROW] 18640  svc-atomcode   ALIVE  pid=10324
2026-11-25T15:52:45 [ROW] 18641  svc-codearts   ALIVE  pid=9144
2026-11-25T15:52:45 [ROW] 18643  svc-freebuff   ALIVE  pid=48764
2026-11-25T15:52:45 [ROW] 18644  svc-marvis     ALIVE  pid=33436
2026-11-25T15:52:45 [ROW] 18645  svc-webai      ALIVE  pid=41860
2026-11-25T15:52:45 [ROW] 18649  svc-agent      ALIVE  pid=11972
2026-11-25T15:52:45 [SUM] 6/6 活体
```

### 2.2 端口 LISTEN 计数（psutil `net_connections(kind='inet')`，守护器同口径）

```
18640 1 [(10324, '0.0.0.0')]
18641 1 [(9144,  '0.0.0.0')]
18643 1 [(48764, '0.0.0.0')]
18644 1 [(33436, '0.0.0.0')]
18645 1 [(41860, '0.0.0.0')]
18649 1 [(11972, '0.0.0.0')]
```

`kind='inet6'` 复核：**18640–18659 区间零 IPv6 LISTEN**（排除「第二层藏在 v6」）。

### 2.3 按 `--port` 统计网关进程（防「同一进程被重复计」以外的形态）

全盘扫描命令行含 `fist_gateway.py --service-id <sid> --port <p>` 的进程：

| --port | 进程数 | pid | 启动时刻 |
|---|---|---|---|
| 18640 | 1 | 10324 | 2026-11-25T14:18:05 |
| 18641 | 1 | 9144 | 2026-11-25T14:18:06 |
| 18643 | 1 | 48764 | 2026-11-25T14:18:06 |
| 18644 | 1 | 33436 | 2026-11-25T14:18:06 |
| 18645 | 1 | 41860 | 2026-11-25T14:18:06 |
| 18649 | 1 | 11972 | 2026-11-25T14:18:06 |
| 18646 | 1 | 50588 | 2026-11-25T15:28:24（svc-workbuddy，矩阵外） |
| 18650 | 1 | 19596 | 2026-11-25T14:23:15（svc-xiaoquan，矩阵外） |

六个矩阵服务的网关进程**父进程均为 pid 50212**（同一次批量拉起），
命令行为 `scripts/fist_gateway.py --service-id <sid> --port <p> ... --api-key-file .fist-mbt/data/svc-<sid>.apikey`。

### 2.4 注册表交叉核对（`.fist-mbt/data/agent-services.db` `agent_service`）

| service_id | status | session_pid | psutil 存活 | session_listen_addr |
|---|---|---|---|---|
| svc-agent | running | 11972 | True | 0.0.0.0:18649 |
| svc-atomcode | running | 10324 | True | 0.0.0.0:18640 |
| svc-autoclaw | registered | 0 | False | （空） |
| svc-codearts | running | 9144 | True | 0.0.0.0:18641 |
| svc-freebuff | running | 48764 | True | 0.0.0.0:18643 |
| svc-marvis | running | 33436 | True | 0.0.0.0:18644 |
| svc-webai | running | 41860 | True | 0.0.0.0:18645 |
| svc-workbuddy | running | 50588 | True | 127.0.0.1:18646 |
| svc-xiaoquan | running | 19596 | True | 127.0.0.1:18650 |

`svc-autoclaw` 为 `registered`（pid=0），**不是**「running 但进程死」的谎报形态。

### 2.5 `/health` 回执（活体自证）

```
18640 {"service_id": "svc-atomcode", "alive": true, "listen_addr": "0.0.0.0:18640", "pid": 10324}
18641 {"service_id": "svc-codearts", "alive": true, "listen_addr": "0.0.0.0:18641", "pid": 9144}
18643 {"service_id": "svc-freebuff", "alive": true, "listen_addr": "0.0.0.0:18643", "pid": 48764}
18644 {"service_id": "svc-marvis",   "alive": true, "listen_addr": "0.0.0.0:18644", "pid": 33436}
18645 {"service_id": "svc-webai",    "alive": true, "listen_addr": "0.0.0.0:18645", "pid": 41860}
18649 {"service_id": "svc-agent",    "alive": true, "listen_addr": "0.0.0.0:18649", "pid": 11972}
```

---

## 三、分析：为什么「不用清」

1. **三个独立口径同时指向 1**：LISTEN 计数（psutil / netstat 两法）、
   命令行进程普查（`--port` 归组）、注册表 + `/health` 互证。三者无一方给出 7 或 4。
2. **时间线解释**：六个矩阵网关进程的 `create_time` 全在 `14:18:05~06` 同一秒窗内，
   是同一次批量重启的产物。计划书写作时（其 §背景引的是更早的「重启五服务后复验证据」）
   18641/18643 确实曾叠加 7/4 个实例；14:18 那次重启把重复实例一并收掉了。
   ⇒ 残留清理的**目标态在事实上已成立**，本轮的正确动作是「核对并留档」，而不是再杀一遍。
3. **白名单闸门本轮未被触发**：计划 L48 规定杀进程只在「命令行含本服务 `--service-id`
   且能确认为网关进程」的白名单内进行。由于候选集为空，**闸门空转**，
   没有出现「闸门外的人需要告警等人工」的情形。

⚠️ 反面自问（避免「读到什么信什么」）：会不会存在一个不监听端口、
但仍算「残留实例」的僵尸网关进程？—— 已用 §2.3 的全盘命令行普查回答：
`fist_gateway.py` 进程总数 = 8（6 矩阵 + workbuddy + xiaoquan），
**每个进程恰好对应一个 `--port`，无第三个 codearts/freebuff 进程**。故不存在此类残留。

---

## 四、最小改动面

**本轮代码改动 = 0。** 未新增/修改任何 `.py` / `.mbt` / 配置 / 注册表字段；
未新增电池登记；未提交、未 push；未跑 `moon test`（无编译面）。

唯一的写动作是本报告文件本身（`reports/` 为跟踪面）。

---

## 五、缺口与风险

| # | 项 | 说明 |
|---|---|---|
| G1 | **清理闸门尚不存在** | 计划 L33-35 要求的新 `--prune-orphan <port> --yes` 闸门**未实现**（`gateway_guardian.py` 内 `prune`/`orphan` 零命中）。当前只有 `--force-restart`（强杀**单个**指定端口并重启）。⇒ 若将来再出现多实例残留，仍缺一条「点名清理」的显式确认通道。**属计划另一工作项，不在本单范围。** |
| G2 | **18642 陈旧 svc-marvis** | 当前**无任何 LISTEN 者、无 `--port 18642` 进程**（实测 0）。计划 L44 把它与 18641/18643 并列要求清理，但该残留同样已不存在 ⇒ 本轮范围外的第三项也已是目标态。 |
| G3 | **守护器未入跟踪面** | `git ls-files scripts/gateway_guardian.py` = 空、`git status --short` = `??`（untracked）。本次盘点完全依赖这份未入库脚本，其部署状态无法从仓库判定（同 T0r83 §3.10 的既有缺口，未在本轮扩解）。 |
| G4 | **多实例检出能力未落地** | 守护器现在仍只看 `port_open()`，不会统计「已经多个」。⇒ 下次真的长出多实例时，**没有任何自动告警**，只能靠人肉盘点（像本例）。计划 L30-32/L39-40 的那条工作项仍是 OPEN。 |
| G5 | 注册表 9 行 vs 矩阵 6 服务 | `svc-workbuddy` / `svc-xiaoquan` 在矩阵（`SERVICE_PORTS`）之外但有注册表行与活体进程；`svc-autoclaw` 为 `registered` 无进程。这不是缺陷，但读注册表时勿把「9 行」当成「9 个应有活体」。 |

---

## 六、产出物路径

| 路径 | 内容 |
|---|---|
| `reports/2026-11-25-T0r97-residual-cleanup-report.md` | 本报告（结论 / 证据 / 分析 / 缺口风险） |
| `memory/2026-11-25.md` | 当日日志追加（本地留置，`.gitignore` 忽略，不入库） |

未改任何跟踪面源码；未提交他方 WIP 文件；未新增电池登记。

---

## 七、来源

- 任务真源：`fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md:43-44`（工作项）、
  `:46-49`（红线）
- 真源脚本：`scripts/gateway_guardian.py`（`SERVICE_PORTS` L78-89、`--status` 只读盘点、
  `--force-restart` 闸门 L36/L741-746、`_cmdline_via_psutil` L308）
- 运行态：`psutil.net_connections(kind='inet'/'inet6')`、`netstat -ano`、
  `Get-NetTCPConnection` 等价读数、六端口 `/health`、
  `.fist-mbt/data/agent-services.db` 表 `agent_service`
- 同族佐证：`reports/2026-11-25-T0r83-patrol-gate-report.md`（§4.2 记「在跑 6 个网关进程」；
  其观测时点在 11:0x，与本轮 15:5x 的 6 进程读数一致，仅 pid 因 14:18 重启而变）
