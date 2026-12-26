# T0r68 报告 · mcp-watcher 规则：watch .fist-mbt/msg/inbox → webhook POST execute

- 执行：atomcode · 2026-11-25 · 只读盘点 + 最小改动
- 对应真源：`fist-mbt/plan/draft/2026-11-24-msg-loop-closed.md` §落地清单第 2 条（G4）

## 结果摘要

1. **规则落盘**：`E:\IDEProjects\AI\FIST-Mbt\.mcp-watch.json` 追加规则 `msg_inbox_forward`
   - `events=["create"]`，`patterns=["**/msg/inbox/*.json"]`（按 r27 L3 教训用 `**/` 前缀 glob，规避 `./` 前缀 × 首段精确锚定失配）
   - action `kind=webhook`：POST `http://127.0.0.1:18640/mcp`（本仓 HTTP MCP 网关）
   - body = JSON-RPC `tools/call execute` 载荷，`arguments` 携带占位符 `{file.path}` / `{file.name}`（§7 占位符无法内嵌文件内容，只能引用路径——网关侧需读文件取 endpoint/payload）
   - `timeout_ms=5000`（schema 缺省）
2. **三态目录补建**（真源 G3 缺口）：`.fist-mbt/msg/{inbox,processed,.failed}/` 已建
3. **校验**：`node main.js validate --rules .mcp-watch.json` = `✓ 规则校验通过，规则数 6`
   （含本规则摘要行；⚠️ 输出的「fist_stale_dispatch 与 fist_chain_dispatch 重叠」为既存旧冲突，非本轮引入）

## 关键发现（诚实边界，写入交付）

- **backoff 现状**：mcp-watcher `action/webhook.mbt` 的 `webhook_backoff_delay_ms`（base 500ms / cap 8000ms / 翻倍封顶）**只计算调度、v1 无重试循环**（源码红线注释）。规则文件无法配置出「重试 3 次」——重试归上层（`scripts/_msg_archive.py` 已逐字镜像该阶梯）。本轮按 watcher �有能力如实单发 + timeout，不伪装已带重试。
- **watcher 校验器的硬约束**：`acceptance` 字段仅 command 动作可用，webhook 动作带了会被 validate 拒（实测第一版即被拒，已去掉）。
- **已知上游缺口不因本规则消除**（T0r71 验收 / r27 四层死链）：watcher 事件投递静默（G1，需按当前源码重建 js 产物复测）、start 假启动（L1）、processed/ 自动归档缺失（G2）。本规则是**配置面就位**，端到端触发仍待 G1 修复。

## 资源消耗 / 任务分配

- 单 agent（atomcode）自办，无子代理；改动 2 处（`.mcp-watch.json` + 本报告）+ 3 个空目录。

## 遗留风险 / 后续建议

1. endpoint 写死为 18640 网关；消息 JSON 内的 `endpoint` 字段（按消息路由）需网关/execute 侧解析——规则面做不到按内容路由。
2. 建议后续在 G1 修复轮：重建产物 → 落一条测试消息 → 复跑 T0r71 四格探针 → 接 processed/ 归档（桥侧 `_msg_archive.py`）。

## 来源

- 真源 draft `2026-11-24-msg-loop-closed.md:49`；字段契约 `mcp-watcher/action/webhook.mbt`（头注释 + run_webhook_action）与 `USAGE.md` §3.5 占位符表；先例报告 `reports/2026-11-25-T0r71-msg-loop-acceptance-report.md` G4。
