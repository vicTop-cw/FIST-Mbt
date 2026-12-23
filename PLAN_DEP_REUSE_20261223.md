# PLAN_DEP_REUSE_20261223.md — 上层依赖库充分利用完善计划

> 状态：**活跃计划**——按优先级逐条推进，每完成一条回写「已完成」标记。
> 依据：owner 指令（2026-12-23）「这些上层依赖的库 fist-mbt 都没有好好利用起来，
> 如 mcp-watcher 没有好好利用 rx-mbt 也没有好好利用，全部展开为循环，代码不优雅，
> mcpconftest 也没有，你计划一下该怎么完善」。
> 审计基线：2026-12-23 实测读数（本文 §0）。

## 0. 审计现状（2026-12-23 实测读数）

### 0.1 rx-mbt（RX-MBT@0.5.1）——利用率极低

| 维度 | 读数 |
|---|---|
| 库能力面 | **60+ 原语**（Itor 30+ / Observable 20+ / Subject / Scheduler / circuit_breaker / retry_with_backoff / debounce / throttle / rate_limit …） |
| FIST-Mbt 实际用 | **仅 5 个**：`@rx.Clock`、`@rx.Observer`、`@rx.PublishSubject`、`@rx.rate_limit`、`@rx.throttle`（且 rate_limit/throttle 在 model_router.mbt:704 **被显式拒用**——注释锁证据：语义表达不了「每模型窗口 N 次配额」+ 虚拟时钟换不上墙钟） |
| 手写重复 | `engine_circuit.mbt` 手写熔断三态状态机（circuit_fail/succeed/status 3 函数）——**rx-mbt 有 `Observable::circuit_breaker`/`circuit_breaker_on`**（ops_error.mbt:407/417）；`model_router.mbt` 手写 5h 滚动窗口门（window_elapsed_secs 等，原五处各写一遍已收敛）；`ofm_failure.mbt` 手写 RateLimit 分类 |
| 根因 | ① rx-mbt 的 Clock 是虚拟时钟（从 0 起、只能 advance）——FIST-Mbt 服务端盖章时间戳（BUG-33 政策）换不上；② throttle/rate_limit 语义 = 「每 ms 最多 1 值 + 静默丢弃」——表达不了配额窗口；③ 熔断是**引擎 store 持久化**（cb_get/cb_set 落库）——rx 的 circuit_breaker 是**流内状态**不落库 |

### 0.2 mcp-watcher（mcp-watcher@0.2.7）——索引库只读面窄

| 维度 | 读数 |
|---|---|
| 库能力面 | index 包（batch/db/embed/events/exclude…）+ action 包（fs_list/crypto/mcp_stdio…）+ cmd/cron/config |
| FIST-Mbt 实际用 | **仅只读 SQL 访问**：`store_watch_index.mbt` 4 函数（watch_index_db_open/has_nodes/files_under/meta）——直接开 `.mcp-watch-index.db` 读 SQLite，**绕过 mcp-watcher 库 API** |
| 根因 | mcp-watcher 的 `index` 包是 `supported_targets = "native"`——**JS 权威轨不能库内 import**（watch_index.mbt:4 + store_watch_index.mbt:4 双注释锁证据）；故 FIST-Mbt 自写只读 SQL 访问面 + `norm_dir`/`index_covers` 对齐语义（normalize_slash 内部未导出） |
| 缺口 | ① 索引**写入/更新/事件订阅**面完全没用（events.mbt 的事件流、batch.mbt 的批量索引）；② action 包（fs_list/crypto）没用；③ native-only 限制使 JS 轨永远只能只读——**库侧需导出可跨轨 API 或 FIST-Mbt 侧需 native 子进程桥** |

### 0.3 vsql-mbt（vsql-mbt@0.1.4）——spike 孤立未接入

| 维度 | 读数 |
|---|---|
| 库能力面 | preflight/emit-plan/emit-plan-db/lint/deps/graph/dialect 全链（0.1.4 已发布） |
| FIST-Mbt 实际用 | **仅 spike/vsql_preflight**（scan_task/preflight_gate/GateResult 3 函数 + 5 测试）——**src/ 零 import**，publish 主流程（engine.mbt:77 publish 等 5 个 publish 函数）**未调 preflight** |
| 根因 | spike 是 W3 验收探针（「fist-mbt 能拦住一个非法注解任务」）——验收过后**未接进 publish 门禁**；spike 包无人 import（grep 零命中） |
| 缺口 | ① publish/publish_parallel/publish_with_deps 等 5 个发布入口未挂 vsql preflight 门；② SQL 任务（description 含 annotated-SQL）发布时无编译期校验；③ 0.1.4 的 emit-plan-db/severity/credential_refs 新能力未消费 |

### 0.4 mcpconftest——嵌入层有、独立测试面缺

| 维度 | 读数 |
|---|---|
| 现状 | `mcpcf_embed.mbt` = mcpconftest 嵌入层内置版（vendored from vicTop-cw/mcpconftest@e474d8c src/lib/fist_ops.mbt）；数据隔离 `%LOCALAPPDATA%\mcpconftest\data\mcpconftest-ops.db` |
| 测试面 | mcpcf_embed_bug583_wbtest + mcpcf_embed_t0r783_wbtest（2 个 wbtest）；mcp_config_scaffold_wbtest（14）+ mcp_config_scaffold_contracts_wbtest（4） |
| 缺口 | ① mcpconftest 作为**上游库**（vicTop-cw/mcpconftest）的集成测试面薄——嵌入层只测了 bug583/t0r783 两个点；② mcp_config_scaffold 与 mcpconftest 嵌入层的**契约对账测试**缺（scaffold 产出的配置 → 嵌入层消费的闭环）；③ 无 e2e「scaffold 生成配置 → mcpconftest 加载 → fist_ops 执行」链路测试 |

## 1. 完善方向（按优先级，守「不重造」纪律）

### D1 · rx-mbt 原语复用扩展（高优先，「全部展开为循环」的直接对症）

- **D1-1 熔断器落库桥接**：engine_circuit 的手写三态状态机 → 评估能否用 rx `circuit_breaker` + **store 持久化适配器**（rx 管流内状态机，store 管落库——桥接而非替换）。若 rx API 表达不了落库语义，**给 rx-mbt 提 issue/PR 加 `circuit_breaker_with_store`**（兄弟仓一等复用面，改库要同步）。
  - **评估结论（2026-12-23）：不可桥接，维持手写——裁定有证据，非偷懒**。
    - **rx `circuit_breaker` 语义**（ops_error.mbt:407）：内存态 `Observable[T,E]` 错误流原语——`Ref::Ref(0)` 计数 + `Ref::Ref(-1L)` open_at + `clock.now()` 虚拟时钟；错误流过 `error` 回调时计数，达 `max_failures` 置 open_at，`reset_ms` 后放行探测。**无持久化、无 ns 维度、无命令式查询 API**。
    - **FIST-Mbt `engine_circuit` 语义**（engine_circuit.mbt，R104）：**持久化命令式三态状态机**——`store.cb_get/cb_save` 落库（双后端 js/native）、`ns` 隔离、`circuit_fail/circuit_succeed/circuit_status` 命令式查询、`now_secs` 墙钟注入（BUG-33 政策，服务端盖章）。Closed→Open（窗口失败达阈值）→Half-Open（恢复定时器到期探测）→Closed/Open。
    - **三处不可调和**：① **持久化 vs 内存态**——rx 的 Ref 是闭包内内存计数，FIST-Mbt 要落库跨进程/跨会话恢复；② **命令式查询 vs 流式回调**——rx 是「错误流过时顺带计数」，FIST-Mbt 是「显式调 circuit_fail 推进 + circuit_status 查询」；③ **墙钟 vs 虚拟时钟**——rx `clock.now()` 是虚拟时钟（从 0 起 advance），FIST-Mbt `now_secs` 是墙钟（同 model_router rate_limit 拒用根因，rx_rate_limit_wbtest 证据锁）。
    - **桥接适配器不可行**：理论上可写「rx circuit_breaker + 每次状态变更回调落库」适配器，但 rx 无「状态变更回调」钩子（只有 error/next 流），且内存计数与库状态会漂移（跨进程恢复时 rx 的 Ref 归零、库里有历史）——**适配器的复杂度 > 手写状态机**，违背「简单高效」衡量标准（少一份要维护的实现，非代码行数少）。
    - **rx-mbt issue 草稿（若上游愿加持久化熔断原语）**：`circuit_breaker_persisted(state_store, ns, circuit, threshold, window_ms, reset_ms, clock)` —— 状态机逻辑同 rx 现有，但 state 读写走注入的 store 接口（非 Ref 内存），clock 走注入墙钟。**这是 rx-mbt 的功能扩展诉求，非 FIST-Mbt 侧能桥接**——留作 rx-mbt 未来候选（本期不推，engine_circuit 手写已稳定且带回归锁）。
  - **裁定**：engine_circuit 维持手写（R104 蒸馏落地，Nygard/Fowler/Azure/AWS 三态标准，带回归锁）；rx-mbt 持久化熔断原语列为未来候选（issue 草稿已备，本期不推）。**「不重造」纪律的边界**：rx 无对应能力时，FIST-Mbt 自写是「复用优先」的正当例外（先查库→查完发现表达不了→自写+证据锁，同 model_router rate_limit 拒用先例）。
- **D1-2 限速/窗口门**：model_router 5h 滚动窗口门——rx `rate_limit`/`throttle` 语义不匹配（每 ms 1 值 + 虚拟时钟）已锁证据。**行动**：给 rx-mbt 提需求「配额窗口原语」（`rate_limit_window(n, window_ms, clock)` 支持 N 次配额 + 墙钟注入 + 剩余配额读回）；FIST-Mbt 侧待 rx 落地后切换。短期：window_elapsed_secs 等已收敛函数保持（单点实现，不重造）。
- **D1-3 retry/backoff 复用**：FIST-Mbt 的重试逻辑（若有手写 sleep 循环）→ 评估 rx `retry_with_backoff`/`retry_when`（ops_error.mbt:10-237）。需先审计 FIST-Mbt 重试点（engine/store 的网络重试）。
  - **评估结论（2026-12-23）：rx retry 不可复用——FIST-Mbt「重试点」全是任务状态机/策略判定，非 Observable 错误流重试**。
    - **FIST-Mbt 重试点真实形态**（审计 8 文件，非 sleep 循环重试）：
      - `engine.mbt::retry_task`（1465）：**任务状态机**「已打回→执行中」——是 FIST 生命周期迁移（claim/execute/submit/verify 链的一环），非「操作失败后重试同一操作」。
      - `executor/cli_argv.mbt::cli_retry_policy`（249）：**策略判定纯函数**——CLI 失败分类后返回 `(should_retry, reason)`，决策权在调用方，非自动重试循环。
      - `router/ofm_chat.mbt::should_retry_on_invalid_json`（101）：**响应判定纯函数**——OFM 响应 JSON 非法时判「该不该重试」，同上是判定非执行。
      - `longrun/longrun.mbt::resume`：**快照续接裁决**（纯函数 resume_target_status）——任务从快照恢复的合法态判定，非错误流重试。
      - 其余（core_task/engine_contract/model_router_ops/server）：同族——状态机迁移或策略判定，**无一是「订阅 Observable → 错误时自动退避重试」**。
    - **rx `retry_with_backoff` 语义**（ops_error.mbt:156）：`Observable[T,E]` 的**错误流自动重试**——订阅源Observable，error 回调时按 `initial_ms` 指数退避重订阅，虚拟时钟（`retry_with_backoff_on` 可注入但仍是虚拟）。是「流式错误恢复」原语。
    - **不可复用根因**：FIST-Mbt 的重试是**命令式状态机迁移 + 策略判定纯函数**（决策权在调用方/人类指挥官），rx 是**声明式错误流自动重试**（Observable 订阅语义）。两者范式不同——把 retry_task 改成 Observable 重试是范畴错误（任务状态机不是数据流）。
    - **裁定**：FIST-Mbt 重试点维持现状（状态机/策略判定，带回归锁）；rx retry_with_backoff 留作未来「真·网络重试」候选（若 FIST-Mbt 将来加 HTTP 客户端自动重试，可用 rx——本期无此需求）。**「不重造」纪律边界同 D1-1**：rx 无对应范式能力时，FIST-Mbt 自写是正当例外。
- **D1-4 Itor/Observable 管线化**：「全部展开为循环」的对症——FIST-Mbt 中手写 for/while 处理集合/事件流处（如 issue_scan 文件遍历、事件分发）→ 评估 rx Itor 链式原语（filter/map/fold/chunks_of）替代手写循环。**注意**：MoonBit 的 for 循环是基础语法，非全部该换——只换「可管线化的集合处理/事件流」，保留简单计数循环。

### D2 · mcp-watcher 索引面扩展（中优先，native-only 限制下的桥接）

- **D2-1 索引写入/更新/事件面**：当前只读 SQL 访问 → 评估 mcp-watcher `index/events.mbt`（事件订阅）+ `index/batch.mbt`（批量索引）能否在 **native 轨**接入（FIST-Mbt 有 native 测试臂）；JS 轨保持只读（native-only 限制不可越）。
- **D2-2 native 子进程桥**：JS 权威轨要消费索引写入/事件 → 评估 native 子进程桥（FIST-Mbt 已有 run_check 的 js spawn 原语先例）调 mcp-watcher native 能力。
- **D2-3 库侧导出诉求**：mcp-watcher `normalize_slash` 内部未导出（FIST-Mbt 自写对齐）→ **给 mcp-watcher 提 PR 导出**（兄弟仓一等复用面）。

### D3 · vsql-mbt preflight 接入 publish 门禁（高优先，spike 孤立对症）

- **D3-1 publish 挂 preflight 门**：engine.mbt 的 5 个 publish 入口（publish/publish_next_round/cold_publish/publish_parallel/publish_with_deps）→ SQL 任务（description 含 annotated-SQL 标记）发布前调 vsql `preflight`（spike 的 preflight_gate 提升为正式包，或 src/ 直接 import vsql-mbt）。
- **D3-2 spike 转正**：spike/vsql_preflight → src/ops/ 或 src/engine/ 正式包（spike 是验收探针，验收过后转正接入主流程）。
- **D3-3 0.1.4 新能力消费**：emit-plan-db（plan.db 物化）/ severity 配置 / credential_refs 在 FIST-Mbt 任务发布链的消费点评估。

### D4 · mcpconftest 测试面补强（中优先，契约对账闭环）

- **D4-1 scaffold→嵌入层契约对账测试**：mcp_config_scaffold 产出的配置 → mcpconftest 嵌入层（mcpcf_embed）消费的闭环 e2e 测试（scaffold 生成 → 嵌入层加载 → fist_ops 执行）。
- **D4-2 嵌入层集成测试扩展**：mcpcf_embed 当前只测 bug583/t0r783 两点 → 补 mcpconftest@e474d8c 上游能力的集成测试面（fist_ops 全函数对账）。
- **D4-3 上游版本对账**：mcpcf_embed vendored from e474d8c → 对账上游 mcpconftest 是否有新版（漂移检测）。

## 2. 范围纪律（防漂移，守 AGENTS.md「优先复用不重造」）

- ❌ **不重造 rx-mbt 原语**——D1 是「复用扩展 + 给兄弟仓提需求」，不是 FIST-Mbt 自写第二份熔断/限速。
- ❌ **不越 mcp-watcher native-only 边界**——D2 的 JS 轨保持只读，写入/事件走 native 桥或库侧导出。
- ❌ **不把 for 循环全换 Itor**——D1-4 只换「可管线化的集合处理/事件流」，简单计数循环保留（MoonBit 基础语法）。
- ✅ **改兄弟仓要同步**——D1-2/D2-3 给 rx-mbt/mcp-watcher 提 issue/PR，FIST-Mbt 拿到新版后 `moon update` + 全量测试（AGENTS.md rx-mbt 节纪律）。
- ✅ **spike 转正不丢验收**——D3-2 spike 转正式包时保留 spike 的 5 测试为回归锁。

## 3. 推进节奏（分批委派）

| 批次 | 内容 | 验收 | 委派 |
|---|---|---|---|
| 第 1 批 | D3（vsql preflight 接入 publish）——最高优先，spike 孤立且 0.1.4 能力现成 | publish 5 入口挂 preflight + spike 转正 + 测试 + 双后端全绿 | deveco 经 actus 通道 |
| 第 2 批 | D1-1/D1-3（熔断落库桥接评估 + retry 复用审计）——「展开为循环」对症 | 桥接可行性结论 + rx-mbt issue/PR（若需库侧改）+ FIST-Mbt 侧切换评估 | deveco + 监工终审 |
| 第 3 批 | D2（mcp-watcher 索引面扩展）——native 桥 + 库侧导出诉求 | native 轨事件/批量索引接入评估 + mcp-watcher PR（normalize_slash 导出） | deveco |
| 第 4 批 | D4（mcpconftest 测试面补强）——契约对账闭环 | scaffold→嵌入层 e2e 测试 + 上游版本对账 | deveco |
| 第 5 批 | D1-2/D1-4（配额窗口原语需求 + Itor 管线化）——依赖 rx-mbt 库侧落地 | rx-mbt 配额窗口原语 PR + FIST-Mbt 切换 + Itor 管线化评估 | 监工 + deveco |

**每批完成回写本文件**（勾选 + 读数），不一次铺开。
委派形态：任务池建单 → deveco 经 actus 通道逐批认领（P5 已打通，T0r28 G1 先例）。

## 4. 与既有计划/纪律的关系

- **AGENTS.md「同族一源库（rx-mbt）· 一等复用面」**：本计划 D1 是其落地——「先查库再写」「复用≠无脑拷贝」「改库要同步」三纪律贯穿。
- **AGENTS.md「已知边界」**：mcp-watcher native-only（D2 守）、JS 权威轨（D2 JS 只读）。
- **PLAN_CLIP_FEATURE_GAP_20261223.md**：vsql-mbt 侧差距计划（G1-G5）——本计划 D3 是 FIST-Mbt 侧消费 vsql 能力，互补不重叠。
- **ROADMAP（vsql-mbt/moon-acceptance）**：各自仓的计划；本计划是 FIST-Mbt 主仓的依赖复用计划。