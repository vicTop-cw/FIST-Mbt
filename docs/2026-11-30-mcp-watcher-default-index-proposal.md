# 提案：fist-mbt 默认 mcp-watcher 文件索引服务（父子复用）· 架构草案

> 状态：**draft（提案，待 owner 定案）** ｜ 日期：2026-11-30 ｜ 来源：owner 指令（同日会话）
> 注册面：`BACKLOG.md` P2 行（2026-11-30 追加）。本文为方案骨架，不是执行单。

## 一、现状审计（2026-11-30 现读）

| 依赖 | moon.mod 声明 | 库级利用（src/ import） | 实际利用形态 |
|---|---|---|---|
| rx-mbt | `vicTop-cw/RX-MBT@0.5.1` | **有**：`src/ops/ops_commissar.mbt`（rhop 政委消息池）、`src/router/model_router.mbt`（`@rx` 限速）、`src/server/server.mbt` | 真依赖（import + 走接口），172 格 rhop 套件 |
| mcp-watcher | `vicTop-cw/mcp-watcher@0.2.5` | **无**（src/ 零 import） | 仅外部进程/脚本侧：`scripts/git_pool_bridge.py`（msg/inbox 的 fs watch 责任区）、`scripts/_msg_archive.py`（镜像其 webhook 退避口径） |
| vsql-mbt | `vicTop-cw/vsql-mbt@0.1.0` | spike only（`spike/vsql_preflight`，任务发布前 preflight 门） | W3 spike，见 reports/vsql-w3-spike |

结论：**rx-mbt 已深度利用；mcp-watcher 声明了但库级零利用**——owner 提的「默认索引服务」是它的第一个库级/服务级集成计划。

## 二、目标（owner 原话 → 方案目标）

> 「使用 fist-mbt 的项目默认开启一个 mcp-watcher 文件索引服务；父文件夹若开启了索引服务且递归时其子文件夹就复用父文件夹的」

1. **默认开启**：fist-mbt MCP server（`node cli.js serve`）启动时确保项目（及其父链）有一个 mcp-watcher 索引服务在跑。
2. **父子复用**：子项目启动时先探测父文件夹（逐级向上）已有索引覆盖范围，命中即复用，不重复建索引。
3. **性能目的**：issue_scan / 文件搜索类工具从「全盘遍历」改为「查索引」，多项目分层时共享一份索引。

## 三、架构草案

### 3.1 服务发现与父子复用（核心）

```
ensure_index(project_dir):
  1) 探活：本机已有 watcher 索引服务？（守护端口/状态文件，mcp-watcher 侧已知形如 seekmoon-patrol-state.json 的状态面）
  2) 覆盖判定：现存索引的 root 是否为 project_dir 的祖先目录？
     · 是 → 复用（记 project_dir 为该索引的成员目录，零新索引）
     · 否 → 在「最近已服务祖先」与「本目录」之间取最大覆盖者新建
  3) 默认策略可关：FIST_INDEX_MODE=auto|off（非法值回退默认 auto，同 FIST_AUTH_MODE 口径）
```

- **复用判定是纯函数**（判例-29）：`reuse_or_create(project_dir, existing_roots) -> {reuse, root, reason}`，独立可测。
- 祖先探测**逐级向上**（walk-up），不递归扫全盘——与现有「先查索引，别全盘遍历」的 AGENTS 约定同向。

### 3.2 fist-mbt 侧接入点

- **启动面**：`cli.js serve` 启动序列（js 轨）注入 ensure_index（失败不阻断 server 启动——降级链）。
- **工具面**：`issue_scan` 增加索引优先路径（索引命中 → 直接读结果；未命中 → 现行遍历兜底），回执带 `source: index|walk` 便于观测。
- **安全边界**：索引服务与 fist-mbt 的 DB 隔离口径沿用（watcher 侧有自己的 `.fist-mbt/` 责任区约定）；不把索引服务暴露为 MCP 工具（不新增工具面，避免 197 计数扰动——check_tools_sync 同批）。

### 3.3 降级链（照 laya 口径）

| 状态 | 行为 |
|---|---|
| watcher 服务可用 | 索引优先，回执 `source:index` |
| 服务不可用/超时 | 现行遍历兜底，回执 `source:walk` + `available:false`（不报错、不阻断） |
| `FIST_INDEX_MODE=off` | 直接走现行路径，零回归 |

### 3.4 验收标准（草案）

1. 同根多项目：父索引存在时子项目启动**不新建**索引（纯函数格 + 端到端格）。
2. 无 watcher 环境：issue_scan 照旧出结果（降级格）。
3. 全量 `moon test --target js` 绿 + `mcp_smoke.py` PASS（工具面零回归）。
4. 判据侧：`check_entry_paths` / `check_store_tables_wired` 等守卫族不因新启动逻辑红。

## 四、开放问题（owner 定案点）

> **定案（2026-12-19 统帅轮，owner 授权按序推进）**：

1. 索引服务的**宿主形态**：随 fist-mbt server 拉起子进程，还是复用本机常驻守护（如 mcp-watcher 的既有守护）？
   **→ 复用本机常驻守护，fist-mbt 不拉子进程。** 理由：mcp-watcher 守护已登录自启、实时增量同步（E:\IDEProjects\AI 与 D:\work\clip 已建库），fist-mbt 自建索引/管进程 = 第二份实现（违反「少一份要维护的实现」）；现有 `index_boot_note` 探测 + `issue_scan` 索引优先 + `available:false` 降级链已覆盖全链路，进程管理复杂度归零。
2. `FIST_INDEX_MODE` 默认值：`auto`（默认开）还是首版 `off`（opt-in）——56 调用方规模下建议首版 off 观测一轮再 flip。
   **→ auto（维持现状已实现默认）。** 观测期实质已过：issue_scan 索引优先 R7-R10 端到端落地、回执带 `source:index|walk` 可观测、双层防护（path_exists 预检 + sqlite_master 门）、`walk_state != done` 不完整索引跳过（BUG-660 后续）；off 仅作退出阀（`FIST_INDEX_MODE=off` 零回归回 walk）。
3. 跨盘/网络路径（UNC）是否纳入覆盖判定。
   **→ 不纳入。** `ancestor_dirs` 逐级向上天然止于盘符根；网络/UNC 路径建索引代价高、守护不覆盖 UNC，纳入会让判定面为罕见形状背复杂度。UNC 项目走现行 walk 兜底。
