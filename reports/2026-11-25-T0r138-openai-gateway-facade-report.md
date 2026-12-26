# T0r138 · 网关层「OpenAI + api-key」门面 — 交付报告

- **执行身份**：codeforce
- **namespace**：autoplan
- **日期**：2026-11-25
- **计划真源**：`fist-mbt/plan/active/2026-11-25-global-net-exit.md` 工作项二
- **设计真源**：`reports/2026-11-25-fist-auto-design-report.md`
- **实测实例**：`127.0.0.1:18655`（pid 28904，独立库 `.fist-mbt/data/fist-auto.db`）

---

## 一、结果摘要

在 `fist-auto` 前置了一层 OpenAI 形状的门面：`/v1/models` 回**真候选清单**，`/v1/chat/completions` 走**候选池轮转并返回真实 content**；key 由 `.fist-mbt/data` 注入、无硬编码。

**产出物（路径）**

| # | 产出物 | 路径 |
|---|---|---|
| 1 | key 签发/吊销/校验模块（B3 唯一实现） | `scripts/fist_auto_keys.py`（378 行） |
| 2 | 候选池单一真源（文件驱动） | `scripts/fist-auto-candidates.json`（26 行） |
| 3 | 网关门面挂点 | `scripts/fist_gateway.py`（挂点 + 三处缺陷修复 + 分流顺序修正） |
| 4 | 登记条目（防 `check_scripts_index` 漏面） | `scripts/README.md` 末尾「2026-11-25 补登记」小节 |
| 5 | 真 key（明文仅此处/签发当次可见） | `.fist-mbt/data/fist-auto-keys.json`（不入 git） |
| 6 | 机器绑定密钥 | `.fist-mbt/data/machine_secret`（不入 git） |
| 7 | 运行台账 + 审计 | `.fist-mbt/data/fist-auto.db`、`temp/gateway-fist-auto.log` |

**实测六格（全部通过，最后一次读数）**

| 格 | 场景 | 期望 | 实测 |
|---|---|---|---|
| 1 | 裸头 `GET /v1/models` | 401 | **401** |
| 2 | 带 key `GET /v1/models` | 200 + 真清单 | **200**，8 条 id |
| 3 | `model=fist-auto-glm` | 真内容 | **200**，`content='PONG'` |
| 4 | `model=fist-auto-longcat` | 真内容 | **200**，`content='PONG'` |
| 5 | 无前缀 `model=glm` | 真内容（非任务回执） | **200**，`message.content` 非空 |
| 6 | 未知名 `xyz-nope` / `fist-auto-not-registered` / 纯前缀 `fist-auto-` | 400 显式拒 | **400** ×3，「门面不接受未注册的 model」 |

清单 8 条 id：`fist-auto-glm-4.6, glm-4.6, fist-auto-glm, glm, fist-auto-LongCat-2.5-Preview, LongCat-2.5-Preview, fist-auto-longcat, longcat`（前缀形态 + 裸名形态各一，便于直填上游名）。

**红线核验**：未知名**不再**回落任务受理器（400 而非 502）；已核对 `autoplan.db` 最近任务，无任何因门面请求而发布的假任务（红线「补全路径必须真出内容，禁止把任务回执当补全结果」成立）。

## 二、资源消耗

| 项 | 读数 |
|---|---|
| 新增代码 | `fist_auto_keys.py` 378 行 + `fist-auto-candidates.json` 26 行 |
| 网关改动 | 挂点 + 过滤 + 分流顺序（详见「四」） |
| 上游实测调用 | z.ai glm-4.6 ×N、LongCat ×N（均为真实额度消耗，已计入服务方账户） |
| 本地工具链 | Python 3.13（WindowsApps）、curl、moon 未使用（本轮无 `.mbt` 改动） |
| 时间 | 单会话内完成，含 3 轮缺陷定位 |

## 三、任务分配记录

按 FIST 指挥官模式分流：

| 子项 | 承担者 | 结果 |
|---|---|---|
| 任务原文/设计真源研读 | codeforce | 完成 |
| key 模块设计与实现（B3） | codeforce | 完成，`--selftest` 10/10 绿 |
| 候选池实测与建池 | codeforce | 完成（relay 失效已排除） |
| 网关门面接线 | codeforce | 完成 |
| 六格端到端实测 | codeforce | 全绿 |
| 零回归实证（非门面档） | codeforce | 通过 |

## 四、分析：本轮修掉的四处真缺陷（均由实测暴露）

1. **`parse_complete_backends_file` 映射丢失**：同一候选写多个 `model=` 字段时，`parse_complete_backends` 的 dict 覆盖丢掉其余映射 ⇒ 选路名直发上游。修法：一个 `model=` 字段内用 `|` 连接。
2. **`resolve_upstream_model` 剥前缀后不再查映射**：`fist-auto-glm` → 剥成 `glm` → 直发上游 ⇒ z.ai 400 Unknown Model。修法：剥完**再查一次映射**命中即返回上游名。
3. **候选池不按 model 过滤**：请求 `glm` 时会把不支持它的 longcat 也轮进 ⇒ 必然 400 且污染归因。修法：`CompletionPool.pool_for(model)` 只保留声明了该选择器的候选，并把尝试次数收敛到池大小。
4. **分流顺序错误**：门面档的 `startswith(prefix)` 分支先于准入判据执行 ⇒ 纯前缀 `fist-auto-` 与 `fist-auto-<未知名>` 绕过准入、直落真补全拿到上游 502（报错码失真）。修法：门面档准入块**前置**，未知名一律 400。

另收敛 `/v1/models` 清单为**选择器口径单一真源**（`selector_names` / `CompletionPool.selectors()`），准入判据 `facade_accepts_model` 与清单同源 —— 实测清单内 8 条全部可用、清单外全拒，不出现「列出却用不了」的自相矛盾。

**零回归实证**：另起非门面档实例（`--api-key-file`、无 `--key-store-dir`，隔离库 `temp/t0r138-regress.db`），裸头 **401**、带 key **200** 且 `/v1/models` 回路由发现面（`agent:<endpoint>` 形态）——与改动前逐字一致。用完已停实例并删临时库。

**上游实况**：z.ai 曾出现一次瞬时 `SSL: UNEXPECTED_EOF_WHILE_READING`（elapsed 5102ms），重试即恢复；relay `127.0.0.1:18326/v1` 三种 key 全 401，不进池。9 个 svc-* + OFM-1..3 的 `/v1/chat/completions` 全是任务受理器，不可作真后端。

## 五、缺口与风险

| # | 风险 | 说明 | 缓解 |
|---|---|---|---|
| R1 | 端口漂移 | 文档定 18654，实测被并发任务 T0r130 e2e 实例占用 ⇒ 本轮实测用 **18655** | 已如实记录；正式部署需定稿端口并让 guardian 只拉一份 |
| R2 | 上游瞬时抖动 | z.ai SSL EOF 偶发 | 候选池按序顺延已兜住；如需更稳可加退避重试 |
| R3 | 并发实例同名 | `fist-auto-empty`(18656/18657) 等属他方任务，未动 | 不动他方进程；正式面须单实例锁 |
| R4 | 未纳入 guardian | `gateway_guardian.build_argv(port, sid)` 写死 argv，无门面参数 ⇒ 守护器会重拉成单 key 替身 | 已独立登记 `agent_service`（库 `.fist-mbt/data/fist-auto.db`，**不进** `agent-services.db`）规避 |
| R5 | 无速率/并发硬闸 | 按 B4 不设，仅保守超时兜底 | 如需限流须另立单 |
| R6 | 提交面 | `fist_gateway.py` 工作树含 928 行**他方**未提交 hunk ⇒ 本轮**不做 git commit**，避免带走并发 WIP | 交付摘要走本报告 + 接力棒提交信息 |

## 六、后续建议

1. 端口定稿：把 18655 或 18654 写进启动器并让 guardian 感知门面参数（需扩 `build_argv`）。
2. 上游池扩容：relay 若恢复（当前 401），可按同一 `candidates` 文件追加。
3. 迁移收尾：`fist_gateway.py` 的并发 WIP 收口后，单独一笔提交本轮挂点（`-- <明确路径>` 纪律）。
4. 可选：为门面加黑盒 e2e（`/v1/models` 形状 + 真内容断言），对齐 P1 既有 e2e 风格。

## 七、超额内容（计划外但同族必需）

- 三处缺陷修复（映射合并、剥前缀再查映射、model 级过滤）——**是门面对正确性的必需**，非镀金。
- 分流顺序修正——不修则红线格报错误码（502 冒充上游故障）。
- 零回归实证（另起实例）——确认既有 9 个 svc-* + OFM 零影响。

## 八、来源

- 计划：`fist-mbt/plan/active/2026-11-25-global-net-exit.md`
- 设计：`reports/2026-11-25-fist-auto-design-report.md`
- 代码：`scripts/fist_gateway.py`、`scripts/fist_auto_keys.py`、`scripts/fist-auto-candidates.json`
- 登记：`scripts/README.md`
- 数据：`.fist-mbt/data/fist-auto-keys.json`、`.fist-mbt/data/fist-auto.db`、`temp/gateway-fist-auto.log`
- 实测读数：本报告「结果摘要」六格表（2026-11-25 本机实测）
