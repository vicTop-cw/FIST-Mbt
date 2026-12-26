# P11 会话内嵌 fist-agent worker（AtomGit issue #1）+ 跨机云机器接线

> **状态：已归档（不推进）** —— T0r154「fist-mbt 深度剥离」（2026-11-26，派工单
> `E:/IDEProjects/AI/fist-models/fist-mbt/plans/archived/2026-11-26-fist-models-dispatch.md`（2026-11-27 迁至 fist-models 仓）工作项四）：fist-mbt 不再依赖
> 第三方 agent 会话拉起服务，本计划的「会话内嵌 worker」相关条目停止推进、仅存档。
> 恢复推进需用户明确说明。红线：历史清除（gitcode/github rewrite + force push）未执行，
> 等用户单独说明后另立单。

## 来源

AtomGit issue #1：https://atomgit.com/VictorTop/Fist-Mbt/issues/1
核心诉求：`fist agent serve` 会话内后台常驻 worker——轮询仓库任务池/消息池、
领取、调用执行器、回写回执；不依赖 cron/schtasks/systemd。
用户裁定：AtomGit 有真实云机器可用，跨机四池可真接线（不再双目录模拟）。

## 前置缺口（issue 附录，先修）

- [ ] Node 版本门：`dist/fist-mbt.js serve` 在 Node<24 报 node:sqlite 错且无版本门；
      serve/agent 启动路径加 engines 检查，<24 给出明确指引退出
- [ ] HTTP 桥识别 dist：`scripts/run_fist_mbt_http.py:62` 只认 _build/target，
      增加 FIST_SERVER_JS 环境变量与 dist/fist-mbt.js 回退

## 工作项（对齐 issue 实现计划 P0-P3）

- [ ] P0 骨架：cmd/cli 新增 agent 子命令（serve/status/stop）+ --once 单轮
      （锁→心跳→list→claim→task-packet→回执）+ --dry-run + 单实例文件锁
      agent.lock + status/日志落 <data_dir>/agent-service/；测试含锁冲突与 rc 契约
- [ ] P1 执行器+回写：--executor 命令模板（{packet}/{project}/{task_id}）+超时+
      stdout/exit 收集；未配置=claim-only 回执 executor_missing；失败写
      failure_reason 不假绿；execute→submit，--auto-verify 才 verify；commissar_send 回执
- [ ] P2 仓库池：fist-msg-pool inbox/processing/processed/failed 原子 rename；
      YAML backlog claim/archive 复用 run_fist_task_pool.py 协议；每轮
      git pull --rebase（失败跳过本轮不覆盖）；MCP/YAML/both 三池兼容
- [ ] P2+ 跨机云机器接线：GitCode 伴生仓 fist-msg-pool 为跨机介质，
      云机器侧按 issue 2.1 同一命令拉起 worker；跨机四池路径对齐
      4pools-rhop-roadmap-proposal（.fist-mbt/pool/messages 大写 F 实测口径），
      与 crosspool_bridge.py 互操作判据
- [ ] P3 文档：docs/agent-service-skill.md + USAGE「会话内嵌 worker」节 +
      fist help agent + 插件态重生成
- [ ] 门禁：issue 验收标准 1-10 逐条对表（含黑盒 dist 可拉起、不依赖 cron、
      幂等/锁冲突/失败不假绿变异测试）；js 门全绿

## 红线

- 执行器外置（不内置 LLM）；server 保持被动不改造
- 默认不 push 不 merge（P2 的 git push 可配置关闭，默认留给 owner）
- 全程无窗；Marvis 未提交文件面不动
- 会话内拉起、随会话退出；重启从池子+状态文件恢复，不重复领取
