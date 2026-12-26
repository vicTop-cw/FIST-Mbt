# exec 轮转公平性收口：跨运行偏移持久化 + 避开已有存活会话的身份

## 背景（2026-11-25 实测证据）

`scripts/autoplan.py` 的 `cmd_exec` 构造 7 服务轮转池
（atomcode/freebuff/codearts/marvis/agent/xiaoquan/workbuddy，均已 `/health` alive），
但派发起点是**进程内局部计数**：

- `dispatched = 0`（:478）→ `start = dispatched % len(rota)`（:509）→ 命中后 `dispatched += 1`

⇒ **每次调用都从 `rota[0]` 重新起算**，跨运行不轮转。同日实测：
`--limit 4` 依次落 atomcode/freebuff/codearts/marvis；紧接着 `--limit 1` 又落 atomcode
（T0r68）。期间 `agent`(18649)、`xiaoquan`(18650)、`workbuddy`(18646) 三个身份
ACL 已授权（`can_write=1`，行 `8bf3f5f45ac39bdd` / `ad990db28c3c3f36` /
`78cb6efe040b399f`，均已在册且未被 revoke）、`/health` alive=True，却**一次都没被选中**。

两个后果：
1. 违反既有红线「执行会话不得全压单一服务」——派发集中在轮转池头部；
2. 授权动作失去意义：`xiaoquan`/`workbuddy` 扩权后仍结构性不可达，等于没授权。

另有一处同源缺口：`cmd_exec` 选身份时**不参考存活会话**，正在干活的会话会再收新任务，
与「先填满空闲身份」的目标相悖。

## 设计要点

- **偏移必须持久化**：轮转游标写进本地状态（`.fist-mbt/` 下，属运行态不上远端），
  或在既有台账内加字段；下一轮从上轮终点继续，而不是重新从头。
- **空闲优先**：选身份时读当前存活执行会话（探测口径见 `docs`/既有 `butler_patrol`），
  已有存活会话的身份排到最后；全部忙碌时才回落到普通轮转。
- **可复核**：dry-run 输出「选中身份 + 游标值 + 是否因会话避让」，使公平性可被断言，
  不靠肉眼看日志。
- **不改语义**：不动 ACL 判定链、不动 `claim`/`execute` 协议、不动任务状态机；
  只改「选谁」这一段。

## 工作项

- [ ] 修 `scripts/autoplan.py` 的 exec 轮转：① 派发偏移跨运行持久化；② 选择身份时优先
      避开已有存活执行会话的身份（全忙才回落）；③ `--dry-run` 打印所选身份、游标值与
      避让原因。验收 = 连续两轮 `--limit 1` 派发落在**不同**身份，且当前空闲的
      `agent`/`xiaoquan`/`workbuddy` 能在若干轮内各自被选中；补一条自证断言
      （合成场景：池内前 N 个身份均有存活会话时，任务必须落到第 N+1 个）
- [ ] 门禁：`python scripts/autoplan.py --selftest` 全绿 + `python scripts/fist_gate.py`
      全绿；改动只限 `scripts/autoplan.py` 与其自测，不触碰 MoonBit 源码面

## 红线

- 不碰 Marvis 未提交文件面（`src/engine/engine.mbt`、`src/store/store_sqlite.mbt`、
  `wt_tools.mbt` 等）——本计划只改 `scripts/autoplan.py`
- 不改 ACL 与 `agent_acl`，不改 `fist_gateway.py` 心跳 TTL 语义
- 轮转游标属本地运行态，写 `.fist-mbt/` 下，不进 git、不上远端
- 计划 = Markdown 清单，finalize = 拆弹器，publish = 入池闸口；本文件只产 draft
