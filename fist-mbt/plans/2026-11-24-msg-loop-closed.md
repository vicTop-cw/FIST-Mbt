# fist-agent 消息闭环设计（消息池落盘 → mcp-watcher 触发转发）

> 背景决议（用户 2026-11-24）：本仓已是 git 仓库，不需要独立消息伴生仓——消息池目录就长在仓内，
> 跨机同步走 git pull/push；消息落盘后的「触发什么命令、转发给谁」归 mcp-watcher 职责。

## 拓扑

```
跨机 agent ──git push──► fist-mbt 仓 .fist-mbt/msg/inbox/*.json（消息落盘）
                              │
                              ▼ mcp-watcher fs watch（已有能力）
                        规则命中 → webhook action POST
                              ▼
              目标 agent 网关 http://127.0.0.1:<port>/mcp
                （tools/call execute，交给该 agent 执行）
                              ▼
              处理完成 → 移动 .fist-mbt/msg/processed/（防重触发）
                              ▼
              git commit+push processed/ → 跨机可见回执（闭环）
```

## 消息池分区决议（用户 2026-11-24 补充）

| 项目形态 | 消息池位置 | 同步方式 |
|----------|-----------|----------|
| **git 项目**（fist-mbt/mcp-watcher/rx-mbt…） | **本仓自身** `.fist-mbt/msg/{inbox,processed,.failed}/` | 本仓 git pull/push，无需任何伴生仓 |
| **非 git 项目** | **伴生仓 `VictorTop/fist-msg-pool`**（已建，private） | `<项目名>/{inbox,processed}/` 分项目区，git 同步 |

- 伴生仓已锚定：`https://gitcode.com/VictorTop/fist-msg-pool.git`（GITCODE_TOKEN 鉴权）
- 每个非 git 项目在伴生仓占一个独立区：`<项目名>/inbox/*.json` 投递、`<项目名>/processed/` 回执
- git_pool_bridge 的 --watch 扩展（T0r70）按此分区约定实现

## 消息格式（inbox/*.json）

```json
{ "task_id": "T0r66", "action": "execute", "target": "svc-codearts",
  "endpoint": "http://127.0.0.1:18641/mcp", "payload": { ... } }
```

## 分工判定（是否要加功能）

| 组件 | 判定 | 依据 |
|------|------|------|
| mcp-watcher | **无需加核心功能**，只加规则配置 | fs watch + webhook action（带 backoff）+ 归档移动全部现成（action/webhook.mbt、trash_native.mbt） |
| rx-mbt | **无需改动** | fs watch 原语（watch_folder_native/debounce）已满足 |
| fist-mbt | 加一个 msg/ 目录约定 + git 同步复用 T0r66 桥节奏 | T0r66 git_pool_bridge.py 已交付 |

- [ ] 消息目录约定：.fist-mbt/msg/{inbox,processed}/ + 消息 JSON schema（上形）写入 USAGE §11
- [ ] mcp-watcher 规则文件：watch .fist-mbt/msg/inbox，命中 *.json → webhook POST endpoint（tools/call execute 载荷）
- [ ] 归档动作：转发成功后消息移 processed/；失败重试 3 次后移 .failed/（复用 webhook backoff）
- [ ] 跨机同步：T0r66 git_pool_bridge --watch 扩展为同时同步 msg/ 目录（pull→落盘→watcher 触发→push 回执）
- [ ] 验收：本机落一条消息 → watcher 触发 → 目标网关收到 execute → processed/ 出现归档 → git 提交回执
