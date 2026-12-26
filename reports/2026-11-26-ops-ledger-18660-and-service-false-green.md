# 运维台账：18660 双占用冲突 + 服务台账假绿

日期：2026-11-26｜记账人：管家（butler）｜证据口径：全部现网实测，非回执

---

## 账一：18660 端口双占用冲突（fist-models 常驻网关原定端口不可用）

### 事实（实测命令行 + pid）

| pid | 进程 | 来源 | 性质 |
|---|---|---|---|
| 49636 | `python temp/t0r130-trae/capture_server.py 18660 temp/t0r130-trae/capture.jsonl` | T0r130-Trae 遗留捕获脚本 | 他单遗留 |
| 58920 | `python par_gateway/http_skeleton.py --port 18660 --api-key-file nul` | T0r153 自测实例 | 本单自测残留 |

### 影响

- 用户/助手原定 fist-models 常驻网关端口 = **18660**（方案 draft 与 README :16 均写死该值）。
- 两个**无关进程**占着该端口 ⇒ 常驻网关现在起不来；T0r153 的自测实例还占着「本项目的」名义端口。
- 按 P13 红线（多实例/陈旧端口只告警不自动杀），**本次不动这两个进程**。

### 待拍板（需用户裁决，属偏好不是实现选择）

1. 常驻网关换端口（如 18654/18655/18656…）并同步改 README/draft；或
2. 先清 pid 58920（本单自测残留，语义上可回收）再清 49636（他单遗留，需确认 T0r130 已终态），复用 18660。

### 处置状态

已挂账未动进程。下次涉及 18660 的派发/启动必须先过此闸门。

---

## 账二：服务台账假绿（心跳新鲜 ≠ 端口存活）

### 事实（两路面并列）

`.fist-mbt/data/agent-services.db` `agent_service` 表：10 行全 `status=running`，心跳字段在 03:04–03:05Z 仍在刷新（写库时刻 03:22 观测仍新鲜）。

`/health` 逐端口实测（三轮复测，结果一致）：

| 端口 | service_id | /health | 台账 status |
|---|---|---|---|
| 18640 | svc-atomcode | **000** | running |
| 18645 | svc-webai | **000** | running |
| 18641 | svc-codearts | 200 | running |
| 18642 | svc-marvis | 200 | running |
| 18643 | svc-freebuff | 200 | running |
| 18646 | svc-workbuddy | 200 | running |
| 18647 | svc-autoclaw | 200 | running |
| 18649 | svc-codeforce | 200 | running |
| 18650 | svc-xiaoquan | 200 | running |
| 18652 | svc-agent | 200 | running |

**5 个端口实测 000（18640/18644/18645/18651/18653），其中 2 个有注册行（svc-atomcode/svc-webai）却仍标 running。**

### 连带后果（已实证）

- autoplan `--service` 默认值写死 `http://127.0.0.1:18640`（:921）。该服务一挂，`exec` 前置 `probe_quota` 连拒 → **整拍崩 WinError 10061**，与额度是否可用无关。已修：probe 改走轮转池首个存活服务（`_key_for` 按身份取 key，修掉跨服务 401）。
- T0r154 被死服务 `svc-atomcode` 锁住 assignee：`reopen_task` / `pause`+`resume` **都不清 assignee** ⇒ 僵尸单无法重派，只能经 `execute{agent}` 通道转派。

### 判据（已定为口径）

**服务存活判据只用 `/health` 实测**，`agent_services.db` 心跳字段不作存活真源、不作并发上限输入。
`gateway_guardian` 若依赖注册表推导，须叠加 `/health` 复验，否则假绿会一路传导到守护循环。

### 处置状态

- 出告警（本报告），**不自动改库、不自动杀进程**（P13 红线）。
- 并发上限实算：已拉起 8 / 在用 1 / 可用 7（上限 = 真实存活服务数 8），较上一拍的 9 服务收缩 1。

---

## 附：本轮 P22 收口动作

| 单 | 处置 | 结果 |
|---|---|---|
| T0r151 | 既有 | 已完成（gitcode 私有仓 VictorTop/fist-models，init 232b810f3c） |
| T0r152 | submit + verify(human_steward) | **已完成**（文件实证 3234 行、导入实测 OK、README 三红线齐备） |
| T0r153 | 既有 + 现网复测 | 已完成（selftest rc=0，/health 200、无 key 401、错 key 401） |
| T0r154 | reopen 复位 → execute 转派 codeforce | **执行中**（剥离代码 gateway_guardian.py +153/-8 已落盘，自检 2/53 格红待修） |
| T0r15/T0r16 | pause 去重 | 已暂停（两条与**已完成的 T0r17** 正文逐字同题） |

遗留：移植文件尚未 git 提交（gitcode 仍只 init 提交）；`tests/`、`data/` 为空目录。
