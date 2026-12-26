# T0r137 · 一：出口架构定案（选型 + 唯一出口钉死）—— 交付报告

- 任务：`T0r137`（namespace `autoplan`，计划真源 `fist-mbt/plan/active/2026-11-25-global-net-exit.md` 工作项一）
- 执行身份：`codeforce`
- 日期：2026-11-25
- 判定口径：证据梯 ≥ L4（实测才算数），不据自述报绿
- 边界：只读盘点 / 最小改动；未动生产进程、未改 `global_tunnel.py`、未改网关

## 一、结果摘要

**结论：承载选型沿用已裁决 B1；唯一出口端口权威值钉死为 18654；「唯一出口」目标在当前时刻尚未达成（现场 7 条违规映射，属工作项三/五的修复面）。**

### 产出物

| 件 | 路径 |
|---|---|
| 唯一出口白名单守卫 | `scripts/check_net_exit_allowlist.py` |
| 电池登记 | `scripts/run_guards.py`（`--selftest` 一格，含不登记裸跑的理由注释） |
| README 登记 | `scripts/README.md`（§2026-11-25 登记） |
| 本报告 | `reports/2026-11-25-t0r137-exit-architecture.md` |

### 选型结论（B1：两者并存，cloudflared 立即打通 / frp 待命）

| 档 | 结论 | 依据 |
|---|---|---|
| 主承载 | **cloudflared quick tunnel**（零采购、零服务器、当天可验） | 本轮端到端实证：precheck 全 pass + `Registered tunnel connection … protocol=quic` + 经代理 GET 公网域 HTTP 200 且回探针 JSON（直连 = 000） |
| 备承载 | frp（配好待命，本轮不启用） | B1 裁决；cloudflared 单点依赖（DNS/边缘）时的退路 |
| 采购 | **本轮不采购**（B2） | 无域名需求：quick tunnel 白送随机 `*.trycloudflare.com` 主机名 |
| api-key | 多 key 表 + 机器绑定，形态 `fist-XXXXXXXX`（B3） | 鉴权门实测有效：18654 匿名 `/v1/models` = HTTP 401 |
| 限速 | **不限速**、不设并发硬闸，仅保留可关的保守请求超时兜底（B4） | 防挂死非限速 |

### 唯一出口白名单

```
ALLOWED_PORTS = (18654,)     # FIST_AUTO_PORT
```

**18654 是「每机仅 fist-auto 可映射」的端口面表述**：任一台机器上对外映射集合必须 == {18654}；
不限制其它机器各自部署自己的 fist-auto 出口（B1/B3 的机器绑定正好按机器维度落地）。

**端口权威来源（不是本文件拍的）**：
- `reports/2026-11-25-T0r124-fist-auto-design-report.md` §1.3 —— A1 原定的 18651 已被 OFM-1 占用，
  实测空档起点取 18654；
- `docs/2026-11-25-fist-auto-public-access.md` §2.1 —— 同口径 18654；
- 现场实测：18651/18652/18653 均被 OFM-1/2/3 占用（`/health` 回 `service_id=OFM-1`、`/v1/models`
  带 `OFM-1.apikey` 才 200）⇒ **18654 是唯一可用空档**。

> **漂移回报（本单自查出并已修）**：首版实现把 `FIST_AUTO_PORT` 写成 **18651**，
> 即 A1 的**旧值**——若照它落库，守卫会去保护一个已被 OFM-1 占用的端口，而真正的 fist-auto 反而被判违规。
> 已改为 18654，并在自检里加 M2 变异对照（把白名单换成服务口必红 + 干净态不误红）钉死这个常量。
> 同批 `reports/2026-11-25-T0r139-tunnel-ledger-report.md` 与 `memory/2026-11-25.md` 里出现的 18651
> 属历史陈述面（判据显式豁免，不回改），但**任何新代码不得再引用旧值**。

## 二、证据

### 2.1 公网链路端到端实证（一次性探针，未触生产端口）

临时起 `127.0.0.1:18699` → `--credentials-file /tmp/credtest.json --url http://127.0.0.1:18699`：

```
precheck: 全 pass
INF Registered tunnel connection … protocol=quic
经代理 GET <公网域>/probe -> HTTP 200 + 探针 JSON      （直连 = 000）
```

⚠️ 本机出网**必须走代理 `http://127.0.0.1:7897`**，直连 trycloudflare 一律 000
（注册 API 与公网主机名同此）；这与 T0r141 报告的「no_proxy 环境限制」是同一条事实的两种读法。

### 2.2 推翻 P21 §二 记载的根因（重要，避免后人按错前提修）

计划 §二 记「`--protocol http2` 不被接受」。**实测不成立**：cloudflared 2026.11.2 上该旗标被接受
（`INF Initial protocol http2`）。真实报错出现在**缺凭据**时：
`Cannot determine default origin certificate path` + `Error locating origin cert`。

⇒ 「必须修 `--protocol`」**不得**作为修复依据写入后续工作项；
真正待修的旧脚本缺陷是**把服务端口纳入映射**（现为 `DEFAULT_PORTS` 六口字符串，见 E4）。

### 2.3 现场观测（守卫真跑读数，2026-11-25 本机）

```
python scripts/check_net_exit_allowlist.py
[FAIL] 发现白名单外的对外映射 -> [18640, 18641, 18643, 18644, 18645, 18649, 18699]
[FAIL] E4 global_tunnel.py 仍残留旧 PORTS 清单 [18640,18641,18643,18644,18645,18649]（多出口旧实现）
      白名单(唯一允许)=[18654] | 服务端口真源=[18640,18641,18643,18644,18645,18649]
      观测面: 台账=6 进程=7 凭据残留=8(不判)
[FAIL] 对外映射集合与白名单 {18654} 不符          rc=1
```

**双面观测设计**（任一单面都会骗人）：

| 面 | 为什么必须有 | 实测 |
|---|---|---|
| A 台账 `.fist-mbt/data/tunnels.json`（真字段 `backend_port`） | `global_tunnel down` 清台账却不停进程 ⇒ 台账为空 ≠ 无映射 | 6 条（18640/41/43/44/45/49） |
| B 活进程（PowerShell `Get-CimInstance Win32_Process` 按镜像名匹配） | 唯一能证明「此刻真有公网映射」的面；**不要求 cloudflared 在 PATH**（本机它就不在） | 7 条（多出 18699 = 本轮一次性探针残留） |
| 凭据残留 | **只记账不判红**：隧道死后凭据长期留存（实测 8 份），算成映射会造假红 | 8（不判） |

进程面用 PowerShell 而非 netstat：本机 wmic 不存在，`netstat -ano` 输出 GBK 会导致解码异常致判据恒自拒
（首版踩过）。

### 2.4 18654 端点实况（工作项二/三的产物已落地）

```
TCP 127.0.0.1:18654 LISTENING  pid=48376
命令行: python scripts/fist_gateway.py --service-id fist-auto --port 18654 --host 127.0.0.1 ...
匿名 GET /v1/models -> HTTP 401      （鉴权门生效）
```

### 2.5 自检与门禁读数

```
SELFTEST OK（21 格，失败 0）                rc=0
--definitely-not-real -> rc=2               allow_abbrev=False
--selftes            -> rc=2               缩写不被静默当 --selftest
python scripts/check_arg_face_strict.py -> PASS 参数面全部严格（104 把）
```

自检 21 格构成：解析 4（含「多候选取最后一个」）/ 台账双键型 1 / fallback 嵌套元组解析 + 非贪婪截断对照 2 /
eval 语义 4 / 合成违例必红 + 干净合成不误红 2 / **变异对照 M1（无视白名单的 mutant 必须分叉）**
+ **M2（端口权威被换必红 + 反向对照干净态不误红）** / 自拒 1 / **E4 三格（列表形 + 逗号串形必红、
`FIST_AUTO_PORT` 单口不误伤）** / 真机面可读格 1（容忍 rc∈{0,1,2}）。

> **CI 可移植性修复**：真机面自检格原要求 rc∈{0,1}，会让它在 CI（Linux、无 `tunnels.json`）
> 走「两面皆空」自拒分支读 rc=2 而恒红——而它正是登记进电池的那一格。已放宽为 {0,1,2}
> 并断言 FAIL 行存在性与 rc 一致。

## 三、分析

1. **判定「现场 7 条白名单外映射」为不合格是正确读数，不是判据缺陷。**
   这 7 条正是工作项三（回收旧隧道）与工作项五（合规自检）的对象；守卫的价值恰恰是在它们
   清干净后变绿。把期望写成 0 会让电池在本机恒红、在 CI 又因自拒读 2 —— 两端都不是「代码坏了」，
   故**裸跑格刻意不进电池**，只登记环境无关的 `--selftest`。
2. **同族两把尺并存，口径已对齐、职责未合并**：`scripts/_single_exit_gate.py`（工作项五 / T0r141，
   29 格自检，另有「边缘注册证据」面 + 凭据来源分级）与本件覆盖面重叠。两者现读均判红（rc=1）。
   **未做合并**：合并属「同一规则多份实现」的清理动作，超出本单「最小改动」边界，
   建议由 owner 决定是否留一把（见后续建议 1）。
3. **`--protocol http2` 不是根因**（见 §2.2）。若后续按错误前提去「修」它，改完不会有任何行为变化，
   却会产出一笔看似相关的提交 —— 这正是本仓反复吃亏的「改了但没接线」。

## 四、缺口与风险

| # | 项 | 性质 | 建议 |
|---|---|---|---|
| 1 | 现场 7 条隧道仍在公网侧对外（18640/41/43/44/45/49 + 探针残留 18699） | 违反唯一出口 | 回收动作**不可逆**（停进程/清台账）⇒ 只出方案，执行权留 owner/工作项三车道 |
| 2 | 探针残留未清：18699 活隧道（pid 42536）+ `%TEMP%\credtest.json` + `creds-18653.json` / `creds-t0r140-18651.json` | 本单副产物 | 同上，需人确认后清理；守卫已对「凭据残留只记账不判红」，不会因此假红 |
| 3 | 两把尺功能重叠（本件 + `_single_exit_gate.py`） | 维护债 | 建议留一把；若留本件则需把「边缘注册证据」面并入 |
| 4 | 公网可达性未从本机直连验证 | 环境限制 | 本机出网必须走代理（`127.0.0.1:7897`），直连 000；跨机真请求验收见 T0r140 |
| 5 | `global_tunnel.py` 的 `DEFAULT_PORTS` 仍是六口清单（E4 已判红） | 工作项三修复面 | 守卫已钉住它，改完 E4 自然转绿 |
| 6 | 电池锚点 `check_battery_count_doc` 现读 FATAL | **他方 WIP，非本单引入** | 缺面 `pack_exe_to_md.py` / `blackbox/e2e_web_agent_p1.py`（untracked） |
| 7 | 白名单值现硬编码在守卫常量里 | 上游漂移 | 建议改为从定案文件解析（或至少一处常量 + 注释指向本节）|

## 五、后续建议

1. **两把尺二选一**：本件优势 = E4「旧实现残留」面 + CI 可移植的自检格；`_single_exit_gate.py`
   优势 = 「边缘注册证据」面（区分真通与空转）+ 凭据来源分级。留哪把取决于工作项五是否还要
   「边缘真收」这一格 —— 若要，则把该面并入本件更省事（本件已是电池 + README 双登记）。
2. **回收隧道时同时清台账与停进程**（只做一半会让下一轮读出假干净或假违规）；
   收完后复跑本件，预期 `rc=0` 且 offenders 空。
3. **把白名单改为从定案来源解析**（T0r141 风险 4 的收口）：常量一处 + 注释指向本报告 §1。
4. 工作项三修 `DEFAULT_PORTS` 时，E4 格是天然回归锁。

## 六、资源消耗

- 新增脚本 1 份（472 行）、报告 1 份；改电池 1 处 + README 1 节。
- 实测命令：PowerShell 进程枚举 ×3、台账读取 ×4、端口监听核 ×2、curl 探针 ×3、
  守卫自检/真跑/JSON 各若干发、参数面探测 ×3。
- 未动任何生产进程、未改 `global_tunnel.py`、未改网关、未提交 git。

## 七、超额内容

- 加了 E4「旧多出口清单残留」面（超出「选型 + 白名单」的字面要求）——理由：计划 §一硬约束要的是
  **唯一出口**，而旧脚本的六口映射清单正是该约束的反面；不钉住它，改完别处也会被旧入口重新打开。
- 加了「自检里真机面可读格」（超出纯离线自检惯例）——理由：本仓有过「自检只喂合成件、真跑路径
  两处 bug 全绿」的实测教训（T0r141 §三.2），一面真机读数比十格合成夹具更能暴露解析面问题。

## 八、来源

- 计划真源：`fist-mbt/plan/active/2026-11-25-global-net-exit.md`（§一硬约束 / §三工作项一~八 / §四 B1-B4）
- 端口权威：`reports/2026-11-25-T0r124-fist-auto-design-report.md` §1.3、
  `docs/2026-11-25-fist-auto-public-access.md` §2.1
- 同族实现：`scripts/_single_exit_gate.py`（T0r141）、`scripts/check_global_exit_down.py`（down 面）
- 现场事实：`.fist-mbt/data/tunnels.json`、`.fist-mbt/data/tunnel-logs/`、`.fist-mbt/data/agent-services.db`
- 旧脚本：`scripts/global_tunnel.py`（L36 `DEFAULT_PORTS` 字符串形态）
