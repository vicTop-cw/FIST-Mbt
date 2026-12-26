---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 9f2a11add43fbf12a546606fb2b962ab_f325039ee66511f184bd52540072b1e8
    ReservedCode1: aXF2GJxzYtmbqky8MqznIM5tu5+oYNDCaZs+9pIFrIv7s7uf/KRJ2Dl1PFXJsqZiBKyNoE1jWLxQ3P6k3znUCTuJa00plQd33OmXqnpkgLSYMDxOmzONt6LXFsEmr3EyNGWwOLO3qu+PlW9mXKI/wrAqETeWY23GsNJ/Atmd2LFL87XDkoJPJ+tGo3o=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 9f2a11add43fbf12a546606fb2b962ab_f325039ee66511f184bd52540072b1e8
    ReservedCode2: aXF2GJxzYtmbqky8MqznIM5tu5+oYNDCaZs+9pIFrIv7s7uf/KRJ2Dl1PFXJsqZiBKyNoE1jWLxQ3P6k3znUCTuJa00plQd33OmXqnpkgLSYMDxOmzONt6LXFsEmr3EyNGWwOLO3qu+PlW9mXKI/wrAqETeWY23GsNJ/Atmd2LFL87XDkoJPJ+tGo3o=
---



# 提案 —— FIST-Mbt 长程任务升级（longrun 命名空间）

> **文件命名**：`2026-11-22-longrun-upgrade-proposal.md`
> **放置目录**：`docs/proposals/`
> **状态**：`draft` / `under-review` / `approved` / `rejected` / `deferred` / `archived`（闭环，`check_plan_location` 守卫按这张表判断）
> **替代**：无旧版提案，本提案为首次提出

---

## 1. 背景与问题

FIST-Mbt 现有 watch-dog 两段式轮询（`watchdog_tick_cron.py` 每 45 分钟推单任务 + `execute_cron.py` claim→run→verify 一步一闭环）只能支撑「单步任务」：任务一旦跨会话、跨执行者、或需要多轮接力，池内没有可恢复的执行上下文，中途掉电/超时/换模型即丢失进度。用户痛点：长程任务（多天构建、多轮调研、计划驱动执行）无法被可靠续接，且无预算护栏，Loop 一旦失控会烧大量 token。已确认：autoplan（计划四区生命周期）与本次升级正交，不冲突（见 §2 方案 C 与 §8）。

## 2. 方案对比

| 方案 | 做法 | 改动量 | 适合 | 不适合 |
|---|---|---|---|---|
| A. 重写 watch-dog 为全自动编排引擎 | 引入 LangGraph 级运行时，重做调度层 | 高（重构调度 + 迁移 170 工具） | 从零新建系统 | 现有 170 工具 + 九态任务池 + autoplan 已闭环，重写破坏既有资产 |
| B. 纯文件接力，不加工具 | 仅靠 `next-prompt.md` 约定 + 现有 execute 工具续接 | 低 | 快速验证接力语义 | 无状态机约束、无预算熔断、无幂等键，失控风险高 |
| C. 心跳化 watch-dog + 新增 longrun 最小工具集（推荐） | 保留 watch-dog 但降级为心跳：扫 RUNNING 长程任务→唤醒→resume→执行一步→checkpoint；新增 `fist_longrun_*` 六工具做跨会话状态恢复/契约化交接/预算护栏 | 中（增量：6 工具 + 4 字段 + 心跳语义） | 在既有闭环上做增量长程能力，与 autoplan 正交共存 | 需要任务级全自动编排（那是另一层） |

**推荐路径**：选 C。先做 baton + checkpoint/resume（接力最小闭环），再上 guard（护栏），最后 start/handoff（入口与交接）；watch-dog 语义同步降级为心跳。

## 3. 推荐路径

必须先做 C 的 P0（baton + checkpoint/resume）→ 按需做 P1（guard）→ P2（start/handoff + 心跳化完成）。不允许「全都要」并行铺开。与 autoplan 的关系：autoplan 管「计划」四区生命周期（初稿/定案/归档/终止 + 裁决/反馈），只决定计划何时入池；本提案管「任务」跨会话如何执行完。两者分层正交：autoplan 定案后任务入池，长程执行由 longrun 承接；autoplan 的 drop/初稿区天然是本提案任务的草稿入口，无任何状态机冲突。

## 4. 四态对齐

| cl | 判据 | 本功能动作 |
|---|---|---|
| cl1 | MCP 工具存在 | 新增 `fist_longrun_start` / `fist_longrun_checkpoint` / `fist_longrun_resume` / `fist_longrun_baton` / `fist_longrun_handoff` / `fist_longrun_guard`（6 个，longrun 命名空间；复用 `server.mbt` 工具注册，不改 170 工具既有语义） |
| cl2 | CLI 封装 | `scripts/` 下新增 `longrun_cli.py`（checkpoint/resume/baton/handoff/guard 五个子命令），复用现有 `_cron_executor.py` 的 claim 闭环 |
| cl3 | skill 文档 | `docs/plans/2026-11-22-longrun-upgrade.md`：接力协议（交接包格式）、checkpoint 布局、护栏默认阈值、与 autoplan 边界说明 |
| cl4 | 测试 | `src` 下新增 wbtest：checkpoint 写读回环、resume 状态机迁移合法、baton 交接包生成/消费、guard 预算熔断与幂等键去重、失败比例阈值触发 |
| cl5 | L4 证据 | `output_validate` 验：checkpoint 文件可被 resume 恢复且上下文完整；交接包字段齐全；guard 熔断日志有预算/幂等键记录 |
| cl6 | 文档同步 | 改 `README.md`（长程任务能力说明）、`CHANGELOG.md`（版本记录） |
| cl7 | 插件投影 | 不涉及插件机制；新增工具走既有 MCP 注册，无独立插件投影 |

## 5. 待用户拍板的决策点

| 决策点 | 选项 | 建议 |
|---|---|---|
| D1 · checkpoint 恢复粒度 | A) 按任务粒度整包快照；B) 按节点粒度细粒度快照；C) 仅 checkpoint 交接包（不含中间产物） | 默认 A（整包快照），中间产物靠 git 交换，与 Niuma 数据交换语义一致 |
| D2 · 预算熔断默认值 | A) token 预算硬上限；B) 失败比例阈值（如 30%）；C) 双阈值 AND | 默认 C（双阈值，任一超限即 guard 拦截） |
| D3 · 幂等键作用域 | A) 仅 longrun 任务内；B) 全局（含既有 170 工具调用）；C) longrun 内 + 显式 opt-in 全局 | 默认 A（最小侵入；全局需另行提案） |
| D4 · watchdog 心跳频率 | A) 维持 45 分钟；B) 降到 15 分钟；C) 按任务到期时间动态唤醒 | 默认 A（45 分钟，改动最小；动态唤醒放 P2 优化） |
| D5 · longrun 工具命名 | A) `fist_longrun_*`；B) `fist_*_longrun`；C) 复用 `fist_*` 加参数 flag | 默认 A（命名空间清晰，与既有 fist_ 前缀统一） |

## 6. 落地顺序

| 阶段 | 内容 | 涉及文件 | 依赖 | 交付 |
|---|---|---|---|---|
| P0 | baton + checkpoint/resume：交接包生成/消费、checkpoint 写读回环、resume 状态机 | `src/longrun_baton.mbt`、`src/longrun_checkpoint.mbt`、`server.mbt`（注册 3 工具）、`scripts/longrun_cli.py`（3 子命令） | 无 | 接力最小闭环：任务可跨会话续接 |
| P1 | guard：预算熔断 + 幂等键 + 失败比例阈值 | `src/longrun_guard.mbt`、`server.mbt`（注册 guard）、`scripts/longrun_cli.py`（guard 子命令） | P0 | 长程任务护栏：失控可熔断 |
| P2 | start/handoff + watchdog 心跳化：任务入口、agent_service 路由交接、watchdog 语义降级 | `src/longrun_start.mbt`、`src/longrun_handoff.mbt`、`watchdog_tick_cron.py`（心跳化）、`execute_cron.py`（认领长程任务） | P1 | 完整长程链路：start→心跳执行→handoff→sweep 归档 |

## 7. 已知边界与风险

- 测不到：真实多天跨会话压力、多 Loop 并发碰撞（借鉴 Loop Engineering：同一时间一条分支只允许一个会改代码的 Loop 负责；本提案 P0 不并发，P2 心跳化时需显式串行约束）。
- 依赖外部：codearts CLI 不变（执行交接包「下一步」）；模型 API 为外部依赖，超时/掉电需靠 checkpoint 恢复兜底。
- 已知债务：watchdog 轮询 45 分钟延迟不改（D4 默认 A）；中间产物完整快照（选项 C）不做时，恢复后需靠 git 重放补齐。
- 护栏教训：执行者与检查者必须分离（复用 engine+supervisor 验收分离）；规则先于授权（guard 阈值在 P1 定义、P2 心跳化之前必须就位）。

## 8. 参考

- `docs/plans/2026-11-22-autoplan.md`（autoplan 四区协议，本提案分层边界依据）
- `docs/proposal-process.md`（提案→评审→定案→执行→归档五阶段）
- Niuma 设计文档（git 数据交换 + 强/弱模型分工）：`https://github.com/ai-dev-dot/niuma/blob/main/docs/design-20260505.md`
- Loop Engineering（护栏教训、L1-L3 分级）：网易转载 GitHub 7500 星项目文章
- Digital Elliptical（分布式状态机 checkpointing/幂等键）：`https://digitalelliptical.com/blog/building-reliable-long-running-agent-tasks`
- 腾讯云 Skill 工程方法论（接力棒模式 `next-prompt.md`）
*（内容由AI生成，仅供参考）*
