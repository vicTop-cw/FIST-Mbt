# 活体盘点口径与计数漂移收口：守护器端口真源、巡逻覆盖、工具数声明、游离任务

## 背景（2026-11-25 实测证据，均为本机复核非推断）

P14 收口后继续巡检，池面 98 已完成 / 2 执行中 / 2 待领取 / 1 已暂停 / 1 已中止。
同时暴露四处**实测**口径漂移：

1. **守护器把活服务判 STALE**（未修）：`scripts/gateway_guardian.py --status` 输出
   `[STALE] 18646 svc-workbuddy` 与 `[STALE] 18650 svc-xiaoquan`，而同一时刻两服务
   `GET /health` 均返回 `{"alive": true}`（pid 50588 / 19596 在册、心跳 0 分钟前）。
   根因：`SERVICE_PORTS`(:80) 只有 6 项，缺这两个新端口 ⇒ 盘点不认识它们，
   判据把「不在真源」等同于「陈旧」。这会让任何新注册网关**天然被误报**，
   P13 的「多实例/陈旧端口」判据因此对新服务恒假。
2. **巡逻覆盖面窄于真源**（未修）：`scripts/butler_patrol.py` 的 `SERVICES`(:41-42)
   只有 4 个端口（18640/18641/18643/18644），缺 18645(webai)/18646(workbuddy)/
   18649(agent)/18650(xiaoquan) ⇒ 五个在跑服务的健康与心跳**无人巡**。
3. **工具数三处不一致**（未修）：`src/server/server.mbt:1` 头注释「暴露 197 tools」、
   同文件 :12778 注释仍写「工具数 182→183」、而池内 T0r59 的验收目标写作「工具数
   200（194+6）」；本机实测 `tools/list` = 197。三处口径互不隶属，且都已偏离真源。
   按 `USAGE.md:549` 的既有裁决（BUG-525：工具数是那次实跑的截面，手册不当契约抄死），
   正解不是把某处改成另一个死数，而是**统一声明「以 tools/list 实测为准」并删除抄死的数字**。
4. **两条游离任务长期占位**（未修）：T0r15/T0r16 描述**逐字重复**（「缺陷修复（方案 B）：
   多根 watch 合并…」）、无 parent_id、无计划引用、无 task_events 记录（实测 0 条），
   自 2026-11-22 起停在「待领取」。它们不会被任何 finalize/exec 路径认领
   （exec 门禁只放行 active 计划派生的任务），属发布链漏挂的孤儿。

## 设计要点

- **真源唯一**：端口真源从「手写常量表」改为**注册表 `agent_service` 现实推导**
  （`status='running'` + 有 `session_listen_addr`），常量表只留显式排除项；
  这样后续再注册服务不必改代码（沿用 P13「注册表活体口径」的方向）。
- **不抄死数**：凡涉及工具数/端口数，一律改为「运行时探测」并在文档标注口径来源，
  删除 `server.mbt` 与计划文案里的硬编码数字。
- **孤儿处置走闸门**：删除/中止类动作不自动执行，先出可核对的处置建议，经
  human_steward 过闸后才动池内状态（延续 P14 红线）。
- **不改执行语义**：本计划只做盘点口径与文档，不动 `fist_gateway.py` 心跳 TTL、
  不动 `autoplan.py` 派发链、不动 ACL。

## 工作项

- [ ] 守护器端口真源改造：`scripts/gateway_guardian.py` 的 `SERVICE_PORTS` 改为由
      `.fist-mbt/data/agent-services.db` 的 `agent_service` 表现实推导（running +
      有 listen_addr），保留显式排除/别名机制；验收 = `--status` 对当前 8 个服务
      给出 8/8 活体，且**不再出现** `[STALE] 18646` / `[STALE] 18650` 两行；
      `--selftest`（S1/S2/S3 格）全绿，合成夹具需覆盖「新注册端口不误报」这一判据
- [ ] 巡逻覆盖对齐真源：`scripts/butler_patrol.py` 的 `SERVICES` 同样改为注册表推导
      （或对 coding/webai 两类分别处理，需在回执里说明取舍理由）；验收 = 巡检报告
      覆盖全部 running 服务，且原有 4 口的复位口径（12h 无更新且无存活会话）不变
- [ ] 工具数声明收敛：`src/server/server.mbt` 头注释与 :12778 处的硬编码数字改为
      「以 `tools/list` 实测为准」（按 USAGE.md:549 口径），并同步池内 T0r59 目标串
      「200（194+6）」；验收 = 全仓 grep 不存在与实测不符的抄死工具数，
      且 `python scripts/check_plugin_sync.py` 的 J6/J7 判据不受影响
- [ ] 孤儿任务处置建议：为 T0r15/T0r16 出一份可核对的处置说明（含重复证据：描述
      逐字相同、parent 为空、events=0、无计划引用），给出建议动作（保留/合并/中止）
      与影响面；**动作本身留待 human_steward 过闸**，本项只产说明与证据，不改池内状态

## 红线

- 不碰 Marvis 未提交文件面（`src/engine/engine.mbt`、`src/store/store_sqlite.mbt`、
  `wt_tools.mbt` 等）——工作项 1/2 只改 `scripts/`，工作项 3 只改注释与池内描述文本
- 不改 `fist_gateway.py` 心跳 TTL=300s 语义，不动 ACL 与 `agent_acl`
- 不做删除类动作（工作项 4 只出说明，状态变更需人工过闸）
- 本地运行态（`.fist-mbt/` db/缓存/日志/apikey）不上远端
- 计划 = Markdown 清单，finalize = 拆弹器，publish = 入池闸口；本文件只产 draft
