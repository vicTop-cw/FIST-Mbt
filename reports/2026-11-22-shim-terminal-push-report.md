# shim 终态主动推送（laya-inbox）· 收尾报告

## 任务
任务到达终态时经 laya-inbox 推送终态通知，复用既有 inbox 通道。约束：只读盘点/最小改动。

## 盘点结论
- 既有通道：`.fist-mbt/data/laya-inbox.jsonl`（append-only），现役写入方 `scripts/notify_agent_service_up.py`（服务上线通知）与 `scripts/autoplan.py`（裁决落定）。
- 「shim」= `scripts/fist_gateway.py` 的 OpenAI 形状面（`/v1/chat/completions` 发布 + `/v1/tasks/<id>` 回执）；终态在 `/v1/tasks/<id>` 观测点判定（原判定：`status in ("已完成", "已归档")`，wait=1 长轮询处）。
- 另一份 `scripts/fist-gateway.py` 是多服务托管网关（supervisor 守护），与本任务无关，未动。

## 改动（最小）
`scripts/fist_gateway.py` 三处：
1. 新增模块级 `notify_terminal(inbox_path, service_id, task_id, inner)`：终态（已完成/已归档）时追加 `{"type":"task_terminal", service_id, task_id, status, title, at}` 进 laya-inbox.jsonl；按 task_id+status 扫描去重，同任务同终态只推一次。
2. `_handle_task_status` 轮询退出后接线调用（非终态不写）。
3. `main()` 增加 `--selftest`；`--service-id` 由 required 改为默认值以放行自检（其余 CLI 契约不变）。

## 验证
`python scripts/fist_gateway.py --selftest` → rc=0，四格自证：非终态不写 / 终态追加 / 同态幂等去重 / 异态（已归档）仍追加。含变异对照（改状态后必须仍能写入），去重键不是裸 task_id。

## 资源与分配
- 执行：本会话直改（单文件最小改动，未派子代理）。
- 未跑全仓测试：纯 Python 网关侧改动，不触 `.mbt` 面；模块级自检即本改动的针对性验证。

## 遗留风险 / 后续建议
- laya 侧读取方按 `type` 过滤即可拿到终态事件；旧消费方读其他 type 不受影响（append-only，无 schema 破坏）。
- 推送时机是「观测到终态」（回执被查或轮询命中），非状态转移瞬时的钩子；如需瞬时语义需在 MCP 服务端 verify/submit 落点接，属另一改动面。
- `scripts/README.md` 未登记本次（改既有条目而非新脚本，`check_scripts_index` 面不新增缺口）。

## 来源
- 用户任务池任务：shim 终态主动推送（复用 laya-inbox 通道）。
