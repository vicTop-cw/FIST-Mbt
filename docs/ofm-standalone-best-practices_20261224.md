# docs/ofm-standalone-best-practices_20261224.md — OFM standalone 稳定性最佳实践（联网搜索落档）

> 状态：**最佳实践落档**——owner 指令「多联网多搜索」产出。
> 来源：GitHub Ebony-Vinyl/dsh-our-free-model 官方文档 + mu-zi-lee/magpie vendor + swifthost 博客 + tau-home 评测 + look-back-lysj quickstart。
> 用途：OFM standalone 服务稳定性配置 + 事件驱动编排最佳实践 + vendor fallback 链设计参照。

## 1. OFM standalone 服务稳定性（官方文档 + 社区评测）

### 1.1 启动与端口（官方）

| 项 | 配置 | 来源 |
|---|---|---|
| 启动命令 | `npm run start:standalone` 或 `node packages/standalone/cli.mjs` | 官方 README_EN |
| 默认端口 | **18900**（冲突时自动选可用端口；`--port 0` 系统分配） | 官方 + swifthost |
| 数据目录 | `~/.our-free-model`（`OFM_HOME` 或 `--data-dir` 覆盖） | 官方 |
| 插件模式端口 | **18899**（插件内嵌 forward listener，非 standalone） | 官方 README_EN |
| FIST-Mbt 配置 | `.mcp.json` 写 18326——**与官方默认 18900/18899 不对齐**（需配置对齐） | 实测发现 |

**关键发现**：FIST-Mbt `.mcp.json` 的 `FIST_OFM_ENDPOINT=http://127.0.0.1:18326/v1` 与 OFM 官方默认端口（standalone 18900 / 插件 18899）**均不对齐**——18326 是历史遗留或自定义配置。actus ofm vendor 默认也写 18326。**需对齐到 standalone 实际端口**（18900 或 settings.json 持久化端口）。

### 1.2 API Key 与鉴权（官方）

| 密钥字段 | 用途 | 注意 |
|---|---|---|
| `forwardKey` | 模型 API 的 Bearer 密钥（推理 + /v1/models） | 保存在 `settings.json`；**不打印到终端** |
| `managementKey` | 管理登录令牌（管理页/特权接口） | 非推理 Key |
| `standaloneLanKey` | LAN 中继独立密钥（`--lan` 开启时） | 局域网客户端用，不含管理权 |

**接入示例**（官方 quickstart）：
```powershell
$env:OFM_API_KEY = "<forwardKey from settings.json>"
curl.exe "http://127.0.0.1:18900/v1/models" -H "Authorization: Bearer $env:OFM_API_KEY"
```
- `GET /health` 无需凭据（存活检查）；推理接口 + 模型清单需 Bearer Key。
- **FIST-Mbt actus ofm vendor 已正确**：`_build_ofm` 从 `FIST_OFM_KEY` env 读 Key 不进 argv（避免泄漏）——与官方「Key 不入命令行」实践一致。

### 1.3 稳定性最佳实践（社区评测 tau-home + swifthost）

| 实践 | 官方/社区依据 |
|---|---|
| **免费渠道仅供探索/轻实验** | tau-home：「免费限制由上游单方面提供，限流/转付费/关停随时可能——弱单一基础跑长期自动化」 |
| **自有账号渠道跑持续工作** | tau-home：「自由渠道探索 + 自有账号渠道持续工作」分割 |
| **启动先验模型可用性** | tau-home：「跳过检查易致"装了但没响应"，换匿名渠道是第一步恢复」 |
| **上游不可达保留缓存** | 官方：「`--no-refresh` 跳过核心刷新，手动刷新/探测/推理仍可用」 |
| **单实例锁** | 官方：「同一数据目录只能启一个实例；异常退出后锁仍在，先查 PID 确认旧进程停止再移除」 |
| **只监听回环** | 官方：「只监听回环地址，不提供局域网访问」——安全默认 |

**FIST-Mbt 粮草接力链设计参照**：
- deveco（免费额度）= 探索/轻实验（官方 tau-home「免费渠道探索」）
- OFM standalone（自有渠道）= 持续工作（tau-home「自有账号渠道持续工作」）
- effective_vendor fallback：deveco 配额尽→OFM（粮草接力）——与官方「免费探索+自有持续」分割一致
- **稳定性风险**：OFM 上游免费渠道可能限流/关停——FIST-Mbt 应保留 deveco 兜底（OFM 也尽时撞墙等重置，不无限切）

### 1.4 单实例锁与异常恢复（官方）

```
service.lock = {"pid": <pid>, "product": "our-free-model-standalone", "token": "<uuid>"}
- 正常退出清除锁
- 异常退出锁仍在 → 查 PID 确认旧进程停止 → 手动移除锁文件
- FIST-Mbt ~/.our-free-model/service.lock 实测：pid=65548 已死（standalone 曾跑现退）
  → 拉起前需确认锁文件 PID 已死再移除（或 --data-dir 新目录绕过）
```

**FIST-Mbt 行动**：OFM standalone 拉起前检查 `~/.our-free-model/service.lock` PID 活性——pid 65548 已死（实测），可安全移除锁或新 data-dir 拉起。

## 2. 事件驱动编排最佳实践（联网搜索落档）

### 2.1 SQLite 触发器 + 轮询兜底（Promptise + apalis-sqlite）

| 实践 | 来源 | FIST-Mbt 对应 |
|---|---|---|
| **poll_interval 1-5s**（空轮询间隔，最坏等待+空闲成本） | Promptise | FIST-Mbt --loop 500ms（0.5s，比推荐更激进——近实时） |
| **WAL 模式**（多 worker 读不等待写） | Promptise「PRAGMA journal_mode=WAL」 | FIST-Mbt DB 已 WAL（SQLite 默认，watchdog 监听 -wal 文件证实） |
| **幂等工作**（agent 工作须幂等，crash 返回队列不丢） | Promptise「acknowledge each item when run ends」 | FIST-Mbt event_log consumed 标记（幂等消费，重启不重消费） |
| **visibility_timeout > 最慢运行**（防重复认领） | Promptise | FIST-Mbt 无 visibility_timeout（消费即标记 consumed，无超时重认领——简化但安全） |
| **SQLite update hooks 事件驱动**（最小延迟） | apalis-sqlite「Event-Driven Worker (Hooked)」 | FIST-Mbt 用触发器（AFTER INSERT/UPDATE）+ watchdog 文件监听——双保险事件驱动 |
| **dead letter queue**（重试耗尽死信） | Promptise | FIST-Mbt 无死信（消费失败标记 consumed 不重投——简化；可补死信表） |

**FIST-Mbt 与最佳实践对齐度**：
- ✅ WAL 模式（SQLite 默认 + watchdog -wal 监听）
- ✅ 幂等消费（consumed 标记）
- ✅ 事件驱动（触发器 + watchdog 双保险）
- ✅ poll_interval 0.5s（比推荐 1-5s 更激进）
- ⚠️ 无 visibility_timeout（简化安全，可补）
- ⚠️ 无死信队列（可补——消费失败事件进死信表供人工复核）

### 2.2 长运行 agent 模式（Cloudflare Agents）

| 模式 | 来源 | FIST-Mbt 对应 |
|---|---|---|
| **hibernate + wake**（启动工作→持久 job ID→休眠→结果到达唤醒） | Cloudflare「agent should not stay alive」 | FIST-Mbt agent 退出→T4 事件→trigger_next_round 续轮（事件驱动唤醒，非 agent 常驻） |
| **poll with schedule**（无回调服务时定期查） | Cloudflare「schedule(nextDelay, pollExternalJob)」 | FIST-Mbt cron 2.5h 定时兜底（owner「轮询兜底」） |
| **exponential backoff**（重试退避） | Cloudflare「nextDelay = min(60*attempt, 600)」 | FIST-Mbt 无退避（trigger_next_round 单次拉起，不重试——可补退避） |

### 2.3 触发器网关防失控（makeyouragent.ai）

| 实践 | 来源 | FIST-Mbt 对应 |
|---|---|---|
| **trigger gateway**（事件源→网关校验→去重→持久 run→因果链） | makeyouragent「route accepted events through a trigger gateway first」 | FIST-Mbt event_log = 持久事件队列；consumed 标记 = 去重；缺因果链（可补 causation_id） |
| **bounded durable run**（显式状态 queued/running/completed/failed） | makeyouragent | FIST-Mbt tasks 表九态状态机（待领取/已领取/执行中/待验收/已完成/已归档/已打回/拆分中/待领取）——对齐 |
| **backpressure**（限流前先拒，防预算耗尽） | makeyouragent「enforce limits by tenant/trigger/event type」 | FIST-Mbt 无 backpressure（事件无限消费——可补 event_log 行数上限） |
| **durable queue + lag 暴露** | makeyouragent「expose lag, oldest-event age, acceptance rate」 | FIST-Mbt 无 lag 暴露（可补 event_log 最老未消费事件年龄监控） |

**FIST-Mbt 与触发器网关最佳实践对齐度**：
- ✅ 持久事件队列（event_log）
- ✅ 去重（consumed 标记）
- ✅ 显式状态机（tasks 九态）
- ⚠️ 缺因果链（causation_id——可补）
- ⚠️ 缺 backpressure（event_log 行数上限——可补）
- ⚠️ 缺 lag 暴露（最老未消费事件年龄——可补）

## 3. vendor fallback 链设计参照（OFM + deveco + actus）

### 3.1 粮草-衣服-武器隐喻落地

```
fist-models（粮草）= OFM standalone 服务（18900，自有渠道持续工作）
  → actus ofm vendor（衣服）= curl HTTP OpenAI 兼容适配（registry.py _build_ofm/_parse_ofm）
    → fist-mbt（武器）= 巡检编排 effective_vendor fallback 链（deveco→ofm 接力）

tau-home 官方实践：「免费渠道探索 + 自有账号渠道持续工作」
  → deveco 免费额度 = 探索/轻实验（巡检找虫轮）
  → OFM standalone = 持续工作（长周期任务/大 batch）
  → effective_vendor：deveco 配额尽→OFM（粮草接力，与官方分割一致）
```

### 3.2 fallback 链稳定性风险（官方 tau-home）

| 风险 | 官方依据 | FIST-Mbt 缓解 |
|---|---|---|
| OFM 上游免费渠道限流/关停 | tau-home「免费限制单方面，随时可能」 | 保留 deveco 兜底（OFM 也尽时撞墙等重置，不无限切） |
| 单实例锁冲突 | 官方「同一数据目录只能启一个实例」 | 拉起前查 service.lock PID 活性（pid 65548 已死可移除） |
| 端口配置不对齐 | 实测 FIST-Mbt 18326 vs 官方 18900/18899 | **需对齐**：actus ofm vendor endpoint 改 18900 或 settings.json 持久端口 |
| API Key 泄漏 | 官方「Key 不打印到终端」 | actus _build_ofm 从 FIST_OFM_KEY env 读不进 argv（已正确） |

### 3.3 端口对齐行动（关键缺口）

**FIST-Mbt 当前配置**：
- `.mcp.json`：`FIST_OFM_ENDPOINT=http://127.0.0.1:18326/v1`（历史遗留）
- actus registry `_build_ofm` 默认：`http://127.0.0.1:18326/v1`
- OFM 官方默认：standalone **18900** / 插件 **18899**

**对齐行动**（待 OFM standalone 拉起后）：
1. 确认 standalone 实际端口（18900 或 settings.json 持久化端口）
2. 更新 `.mcp.json` `FIST_OFM_ENDPOINT` → `http://127.0.0.1:18900/v1`（或实际端口）
3. 更新 actus registry `_build_ofm` 默认 endpoint → 18900（或 env 覆盖）
4. 更新 cron `OFM_ENDPOINT` 默认 → 18900

**注意**：端口对齐需 OFM standalone 真拉起后确认实际端口（18900 默认但冲突时会变）——bg-13 拉起后读 stdout 的实际端口。

## 4. 待补强项（FIST-Mbt 与最佳实践差距）

| 项 | 最佳实践 | FIST-Mbt 现状 | 补强优先级 |
|---|---|---|---|
| 死信队列 | Promptise dead letter | 无（消费失败标记 consumed 不重投） | 低（简化安全，可补） |
| visibility_timeout | Promptise 防重复认领 | 无（消费即 consumed） | 低（简化安全） |
| 因果链 causation_id | makeyouragent 触发器网关 | 无（event_log 无 causation） | 中（可补 event_log 加 causation_id） |
| backpressure | makeyouragent 限流 | 无（事件无限消费） | 中（可补 event_log 行数上限） |
| lag 暴露 | makeyouragent 监控 | 无（无最老未消费事件年龄） | 低（可补监控） |
| 端口对齐 | 官方 18900/18899 | FIST-Mbt 18326 不对齐 | **高**（OFM 拉起后必对齐） |
| 退避重试 | Cloudflare exponential backoff | 无（trigger_next_round 单次） | 低（可补退避） |

**结论**：FIST-Mbt 事件驱动编排与最佳实践对齐度高（WAL/幂等/事件驱动/状态机全对齐）；主要缺口是**端口对齐**（高优先，OFM 拉起后必做）+ 几个可选补强（死信/因果链/backpressure/lag——中低优先，非阻塞）。

---
*联网搜索落档（2026-12-24）：OFM standalone 稳定性 + 事件驱动编排 + vendor fallback 链设计参照。*
*来源：GitHub 官方文档 + Promptise + Cloudflare Agents + makeyouragent.ai + apalis-sqlite + tau-home + swifthost。*