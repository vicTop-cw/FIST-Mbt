# 额度断供自愈与派发并发压制：probe 恢复自动续跑、同身份在途 ≤1、全局在途上限

## 背景（2026-11-25 实测证据）

T0r53（fist_longrun_checkpoint/resume）自 11-22 起被反复 claim→死亡→reopen 共 8 轮，
relay-patrol 两次留痕：
`[error] account balance insufficient (HTTP 402)`（2026-11-24T20:40 进程死）与
`403 probe: provider still blocking all model groups`（2026-11-25T01:41）。
T0r100 只读盘点进一步钉死三层事实：

1. **断的是上游 provider 账号额度**，不是本仓池：402 = `hard_credit`（「积分已耗尽」，
   code 14018，需购买加量包）；403 = 该 provider **封了全部模型组**。
   本地 OFM 池 `free_pool used=0/limit=100 exhausted=false` —— 路由器记账完全感知不到上游断供。
2. **自动路由轮转帮不上忙，且是设计使然**：401/403 → `InvalidCredential`，
   fallback 白名单只放 `UpstreamDown | NetworkError`（`src/router/ofm_failure.mbt:54`、
   `src/server/model_router_ops.mbt:1189-1198`，注释逐字「换模型不解决 key 问题」）；
   402 落 `>=400` 兜底成 `BadRequest` 同样不换。且账号层封全组时本组内无路可换。
   ——轮转没法救账号余额，这个判断本身成立；但「恢复后自动续上」现在也没有：
   T0r100 口径是「人工或巡检解除」，T0r53 停在「已暂停」就再没人管。
3. **T0r107 落地的轮转有再集中效应**：`last_ok` 会被提到队首（`autoplan.py:447-452`），
   上一成功身份继续优先接活——与「不能多个任务压同一服务」直接相反。
   且所有执行会话都是本机 `atomcode -p` 拉起、**共用同一个默认模型**，
   服务轮转只分散网关身份、不分散模型额度 ⇒ 一旦额度断，全部在途会话同时 402/403，
   个个半成品，恢复后上下文都得重读。

## 设计要点

- **probe 前置**：exec 每拍派发前先做一次轻量探测（对执行会话将用的模型组发最小请求，
  或归类 harness/网关最近一次错误）；结果写进 `rota_state`，作为本轮「派/停」的总开关。
- **恢复自动续上**：probe 从 402/403 恢复为可用 ⇒ 自动 resume 因额度停摆的任务
  （如 T0r53），并落一条 `quota_recovered` 事件（含探测时间戳与错误码生命周期）。
  停摆与恢复都幂等，重复探测不刷屏。
- **并发压制**：同一身份在途执行会话 ≤1（探测存活会话，命中顺延下一身份）；
  全局在途上限默认 3，超限本轮不派。轮转游标继续跨运行持久化，但**取消 last_ok 提队首**
  （改为中性轮转或排到队尾），避免再集中。
- **可复核**：dry-run 输出「probe 结果 / 每身份在途数 / 全局在途数 / 本轮派给谁」，
  公平性与停摆态都可断言。

## 工作项

- [ ] 额度恢复自动续跑：`scripts/autoplan.py` exec 派发前置 probe；402/403 ⇒ 本轮停摆
      不派并把 `quota_stalled` 写进 rota_state；probe 恢复 ⇒ 自动 resume 额度停摆任务
      （T0r53 等，按描述内「【停摆】」标记识别），落 `quota_recovered` 事件；
      验收 = 停摆与恢复各有事件、幂等、无需人工干预
- [ ] 派发并发压制：同一身份存活执行会话 ≥1 ⇒ 顺延下一身份；全局在途 >3 ⇒ 本轮不派；
      移除 last_ok 提队首（中性轮转）；dry-run 输出在途计数与 probe 结果；
      验收 = 连续两轮派发不落同一身份，且并发上限可被 dry-run 断言
- [ ] 门禁：`python scripts/autoplan.py --selftest` 全绿 + `python scripts/fist_gate.py`
      全绿；改动仅限 `scripts/autoplan.py` 与 `.fist-mbt/data/exec_rota_state.json`
      （本地运行态，不进 git）

## 红线

- 不碰 Marvis 未提交文件面（`src/engine/engine.mbt`、`src/store/store_sqlite.mbt`、
  `wt_tools.mbt` 等）——本计划只改 `scripts/autoplan.py`
- 不改 `src/router/` 的 fallback 语义（401/403 不换模型是正确设计，本计划不推翻），
  只在 exec 派发层做 probe 与停摆/恢复
- 不改 ACL 与 `agent_acl`，不动任务状态机语义（resume/pause 既有动作照用）
- 运行态（rota_state、probe 记录）写 `.fist-mbt/` 下，不进 git、不上远端
- 计划 = Markdown 清单，finalize = 拆弹器，publish = 入池闸口；本文件只产 draft
