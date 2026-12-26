# 2026-11-25 · T0r100 额度空转停摆只读盘点（执行身份 codearts）

> 任务口径：**不 reopen、只读盘点/最小改动、产出物写明路径**。
> 任务卡 `T0r100`（ns `autoplan`，assignee `codearts`，created_by `human_steward`，updated_at `2026-11-25T08:48:16Z`）。
> 本报告即交付物；submit 的 schema 只收 `task_id/namespace/agent`，摘要随本报告走（记忆已钉：多传 `deliverable` 会被静默丢弃）。

## 结论（一句话）

**本仓代码面无「额度耗尽 / agent 组全不可用」的判定分支，现象落在 provider/宿主侧单点；本仓该面当前既不会误判也不会自愈——停摆的根不在本仓可改的范围内。**

停摆是「上游断供 + 本仓无 402 档归因 + 池面无冷却兜底」三者叠加的静默态；本仓侧唯一可改的是**让这类静默态变成可见回执**（最小改动见 §5），而不是修额度。

## 结果摘要

| 维度 | 读数 | 判据 |
|---|---|---|
| 上游 probe（任务发起时的首轮） | 402 / 403，全部 agent 组不可用 | 任务卡口径（任务描述） |
| 本仓 402 处理分支 | **零处**（`src/**` 全量 grep `\b402\b` 无命中） | 静态普查 |
| 本仓 403 处理 | 仅 `src/router/ofm_failure.mbt:54` 与 `src/server/model_router_ops.mbt:1191-1197`：401/403 → `InvalidCredential`，**不 fallback** | 读源 |
| 402 在本仓的实际归属 | `classify_ofm_failure` 里 `status >= 400` 兜底 ⇒ **`BadRequest`**（请求体问题，不归因上游） | 读源 |
| 「全部不可用」路由分支 | `model_router.mbt:1161-1173`：双池皆空 ⇒ `available=false` + `last_reason="no available model: both pools exhausted or unconfigured"` | 读源 |
| OFM 端点实探（本轮） | `:18326/v1/models` 带 relay key 仍 **401** `missing or invalid relay key` | curl 实测 |
| OFM 池现状（`.fist-mbt/data/model-router-ofm-route-r1.json`） | `current_tier=free, free_idx=1, last_pick=ling-3.1-flash-free, switch_count=0`；free_pool 两条均 `used=0 limit=100 usage_pct=0 exhausted=false`；paid_pool 四条（limit=50） | 直读状态盘 |
| FIST 服务面 | 18641 `/mcp` initialize 回 `fist-mbt 0.3.15`；六服务 `/health` 全 200 | 实测 |
| autoplan 池面 | 已完成 91 / 执行中 8 / 待领取 2 / 已中止 1 / 已暂停 1（default 已完成 1）；agents 14 条全 `active`；`agent_service` 表 **0 行** | 直库实测 |

⇒ 三点分离：① 上游额度/凭据是本轮真阻断；② 本仓池面与 FIST 服务面**健康**（池有余量、服务有响应、agent 登记在册）；③ 因此「全部 agent 组不可用」不是本仓池耗尽，而是**执行会话取不到模型**（provider 侧），本仓只是**没有把它显示出来**。

## 证据链（L4 实测 / L3 读源）

### E1 · 402 无任何显式分支（静态普查）
`grep -rn '\b402\b' src/ --include=*.mbt`（排除 `40xx` 编译器码）⇒ 0 命中。
⇒ 「额度耗尽」这条语义在本仓只有两条可能落点：`classify_ofm_failure` 的 4xx 兜底（→`BadRequest`），或 `model_router.mbt` 的 `exhausted`/`in_cooldown`（那是**本地池记账**，不是 HTTP 额度）。

### E2 · 401/403 的既有语义：不 fallback（读源）
- `src/router/ofm_failure.mbt:54-55`：`status == 401 || status == 403 => InvalidCredential`
- `src/server/model_router_ops.mbt:1189-1198`：fallback 白名单只放 `UpstreamDown | NetworkError`；注释逐字写明「`InvalidCredential`（401/403）**不** fallback：换模型不解决 key 问题」「`RateLimit`（429，配额是端点级的）与 `BadRequest`（4xx，请求体问题）同理不换模型」
⇒ **设计上故意不重试**（避免把凭据故障掩盖成"已重试过"）。代价：额度/凭据断供时，流水线**停在原地且回执里只有原始错误**，没有"这需要人去充额度/换 key"的显式档位。

### E3 · 双池皆空时的唯一「全不可用」分支（读源）
`src/router/model_router.mbt:1161-1173` 只在 `free` 与 `paid` **都** pick 不出时置 `available=false`，`last_reason` 逐字为 `no available model: both pools exhausted or unconfigured`。
⇒ 该分支存在但**只在本地池记账驱动下触发**；上游额度断供不会把池标 exhausted（池 `used=0`），所以**这一格不会被点亮**——这就是「停摆却看不见」的确切机制。

### E4 · OFM 端点实探（本轮）
`http://127.0.0.1:18326/v1/models` 与 `/v1/chat/completions`，Bearer = `.fist-mbt/data/svc-codearts.apikey` ⇒ **401**
`{"error":{"message":"missing or invalid relay key","type":"invalid_request_error"}}`。
⇒ 401 与任务卡的 402/403 是**不同层**：401 是 relay key 层，402/403 是账号额度/策略层。两者都不 fallback（E2），所以执行会话首轮拿不到任何可用模型。

### E5 · 池面与服务面实测（直库 + 端口）
- `.fist-mbt/data/autoplan.db`：T0r100 = `执行中 / assignee=codearts / created_by=human_steward`；同批 T0r98(atomcode)/T0r99(freebuff)/T0r101(marvis)/T0r102(agent) 亦 `执行中`；`executions` 各一条 `executor='manual'`。
- 状态分布：`('autoplan','已完成',91) ('autoplan','执行中',8) ('autoplan','待领取',2) ('autoplan','已中止',1) ('autoplan','已暂停',1) ('default','已完成',1)`。
- `agents` 14 条全 `active`（最近 `last_seen=2026-11-25T08:48:18Z`）；`agent_service` 0 行；`circuit_breakers` 空。
- `model-router-default.json` 登记 3 个 agent_services（svc-webai / svc-xiaoquan / svc-workbuddy），而 `agent_service` 表为空 ⇒ **登记面存在、会话面未起**（18646 / 18650 为 `[STALE]`）。
- `memory/target.md` 旧实证：403 `access disabled by request policy` 已第三次实测并直库复位留痕。
- 宿主 DSH `harness.log` 同族两条（**陈旧，11-02/11-03，harness 已于 11-03 05:52 SIGTERM，不得当今日读数**）：
  `warn llm-codearts: dsh-codearts: model discovery found nothing usable; keeping the current catalog []`
  `session-error ...: 402: {"message":"workbuddy 上游失败：积分已耗尽（http 429）（code 14018）。... \"额度已用尽 ... 购买加量包 ...\"","type":"hard_credit","code":"hard_credit"}`
  ⇒ 这两条给出「402 = 积分/额度耗尽（hard_credit）」「nothing usable = 模型目录空」的**语义来源**，但时间上属历史面，仅作口径参照。

## 缺口与风险（诚实边界）

1. **未能复现 402/403 活读数**：`svc-codearts.apikey` 对 OFM 回 401（E4），宿主 harness 日志停在 11-03，DHS 侧当日探测不可得 ⇒ 402/403 的**当前**归属只能引用任务卡与 `memory/target.md`，不能由本轮实测独立确认。**这是本报告最大的证据缺口。**
2. **402 语义在本仓是错位的**：真实 402 是「额度耗尽」，本仓归 `BadRequest`。E2 已说明「不 fallback」是有意设计，故错位**不改重试行为**，但会让回执读起来像"请求体有问题"，误导排查方向。
3. **`agent_service` 空表 vs 登记 3 条**：若 watchdog/gateway 依赖 `agent_service` 做可用性判定，则"登记了但没起"会读成可用；本轮未见任何代码把两者对表（静态普查零命中）。
4. **`reports/` 本次为新增文件，未提交**（遵守工作树非干净、不清理他方 WIP 的前提；如需落库请用 `-- reports/2026-11-25-T0r100-quota-idle-stall-report.md` 明确路径提交）。
5. 未跑 `moon fmt` / `moon test`：本轮**零 `.mbt` 改动**，无格式面与编译面需要判（若后续按 §5 落地改动，须走 `python scripts/moon_test_env.py --target js test`）。

## 最小改动建议（三选一，均为最小面，不含重构）

**方案 A（推荐 · 纯增量、零回归）· 给 402 单列一档并显式归因**
- 动 1 处枚举 + 1 处分类：`src/router/ofm_failure.mbt` 增 `PaymentRequired`（`OfmFailure` 第 7 档），`classify_ofm_failure` 在 `status == 402` 时先于 4xx 兜底返回它；`label()` 出 `"PAYMENT_REQUIRED"`。
- 不动 fallback 白名单 ⇒ **保持"不换模型"的既有决策**，只把回执从 `BAD_REQUEST` 改成可识别的一档（调用方据此去充额度/换 key）。
- 同步：`src/router/ofm_failure_wbtest.mbt` 加两格（402→PaymentRequired；403 仍 InvalidCredential 不误红）；`docs/AGENTS-mcp-inventory.md` 若有档位清单则点名。
- 成本：~15 行；风险：枚举新增值会影响任何 `match` 穷尽性（需 `moon check` 兜）。

**方案 B · 让「全不可用」可观测**
- 在 `model_router_status` 回执已有 `last_reason`；最小增量是把 OFM 探活结果（`check_ofm_endpoint.py` 的 `probe()`）接进状态面，使「池有余量但端点 401/403/402」显式成一行。
- 成本：跨 `scripts/` 与 `src/server` 两面，比 A 大；收益：直接对上任务卡的「probe 返回 402/403」。

**方案 C · 只报告不改**（本单约束允许）：停摆根在 provider/宿主，本仓无可修项；把 §E1–E5 与§缺口交给人类指挥官决策（充值 / 换 key / 重启宿主）。**若选 C，本单无需任何代码改动**——这也是"最小改动"的字面答案。

## 任务分配记录（子代理回传格式）

- 执行身份：`codearts`（本人直接执行，未派子代理——本单为只读盘点，无写面，派发属空转）。
- 结论：见 §结论。
- 证据：§证据链 E1–E5（含实测命令与读数）。
- 分析：§结果摘要表 + §最小改动建议。
- 缺口与风险：§缺口与风险 5 条。
- 建议入档位置：`reports/2026-11-25-T0r100-quota-idle-stall-report.md`（本文件）；如需入账，`memory/bugs.md` 新号（本轮未立，遵守"不 reopen、最小改动"）。
- 资源消耗：只读 grep/读源 + 3 次 curl 探活 + 2 次直库查询；无构建、无测试、无长命令。
- 超额内容：E5 的宿主日志段为口径参照（已标注陈旧），如嫌超出可删。
- 来源：`src/router/ofm_failure.mbt`、`src/router/model_router.mbt:1120-1209`、`src/server/model_router_ops.mbt:935-1200,1511-1541`、`.fist-mbt/data/autoplan.db`、`.fist-mbt/data/ofm-route-r1.json`、`.fist-mbt/data/model-router-ofm-route-r1.json`、`.fist-mbt/data/model-router-default.json`、`memory/target.md`、`reports/2026-10-31-ofm-relay-fullchain-report.md`、`%APPDATA%/dsh-desktop/logs/harness.log`。
