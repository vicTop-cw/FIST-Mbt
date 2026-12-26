# fist-agent 接力棒模式 P0（longrun 最小闭环）

> 来源：docs/proposals/2026-11-22-longrun-upgrade-proposal.md（方案 C，最高优先级）
> 病根：headless 服务认领后无跨会话执行上下文——没有 checkpoint/resume，接力棒传不出去。

- [ ] fist_longrun_checkpoint/resume 工具：任务级整包快照（D1=A），store 增 4 字段（checkpoint_path/last_baton/budget_used/idempotency_keys）
- [ ] fist_longrun_baton 交接包：生成/消费契约（上下文+进度+下一步指令+幂等键），字段齐全才可交接
- [ ] watchdog 心跳化：watchdog_tick 扫 RUNNING 长程任务→唤醒→resume→执行一步→checkpoint（45 分钟档，D4=A）
- [ ] fist_longrun_guard 护栏：双阈值熔断（token 预算 + 失败比例 30%，D2=C），幂等键任务内去重（D3=A）
- [ ] fist_longrun_handoff 入口 + scripts/longrun_cli.py（checkpoint/resume/baton/handoff/guard 五子命令）
- [ ] wbtest：checkpoint 写读回环、resume 状态机迁移合法、baton 生成/消费、guard 熔断与幂等去重
- [ ] 门禁：native/js 全绿；工具数 200（194+6）全链同步（AGENTS/README/USAGE/deliverable/server.mbt 头/R8/R3b/R7）
