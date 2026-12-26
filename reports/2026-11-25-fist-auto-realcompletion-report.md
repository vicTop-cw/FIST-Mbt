# fist-auto 真补全端点 · 实现与实测（T0r125 · 工作项二）

| 项 | 值 |
|---|---|
| 任务 | T0r125 · 二：真补全端点（OpenAI 形状 → 真模型输出） |
| 执行 | freebuff（autoplan ns）· 2026-11-25 |
| 约束 | 只读盘点 + 最小改动；产出物写明路径 |
| 计划真源 | `fist-mbt/plan/active/2026-11-25-fist-auto-model.md`（裁决 A1–A4 已定案） |
| 本单改动面 | `scripts/fist_gateway.py`（**共享文件**，见 §5 撞车记录） |
| 验收读数时间 | 2026-11-25 20:44–20:45（本机，UTC 戳见各格） |

## 结论摘要（先给答案）

1. **真补全已落地并实测通**：`POST /v1/chat/completions` 现在有**两条并存路径**——
   `model` 命中 `--complete-model-prefix`（前缀 `fist-auto-`）⇒ **同步真补全**，回真实
   `choices[0].message.content`；未命中 ⇒ 既有**任务受理器逐字不变**。分流靠 model 名，不靠新端口、
   不靠改端点名，因此**零回归面**。
2. **实测拿到的是模型真输出，不是回执**：`{"model":"fist-auto-glm"}` →
   `content='PONG'`、`finish_reason=stop`、真实 `usage.total_tokens=33`、上游 `id=20261125…`
   （z.ai `glm-4.6`）。
3. **缺候选时回明确错误体，不是假成功**：空候选实例 ⇒ HTTP **502** +
   `{"error":{"message":"无可用补全候选（未配置 --complete-backend）", …}}` + `fist_auto_status.candidates=[]`。
4. **一条实测抓到的真缺陷已修**：选择器前缀一度**原样发给上游** ⇒ z.ai 回 `400 Unknown Model`、
   LongCat 回 `400 Unsupported model (model=fist-auto-glm)`。修法是给候选加 **model 映射**
   （`fist-auto-glm>glm-4.6`），解析后的上游真名才进请求体。
5. **OFM relay 现行 key 已失效（401 实测）** ⇒ 本单候选**改用直连 OpenAI 兼容上游**，
   不复用 relay 鉴权面。relay 恢复后可再加为候选（配置驱动，无需改代码）。

## 1. 落点与形态

### 1.1 为什么落在 `scripts/fist_gateway.py`

计划 A1=A「独立新端口、复用 `fist_gateway.py` HTTP 骨架」在本单收敛为**同进程内加一路 handler**：
骨架（HTTP server、`/v1/chat/completions` 路由、鉴权、审计、心跳）全部复用，新增的只是
「真补全」这一条处理分支 + 一个候选池对象。**不动 `src/**`**，符合红线。

- 分流点：`_handle_chat_completions` 入口（现 :1069-1072）——
  `model.startswith(gateway.complete_model_prefix)` ⇒ `_handle_real_completion(...)` 后 return；
  否则继续走原受理逻辑（含 publish、`chatcmpl-<task_id>` 回执）。
- 新增实现（真源同文件）：
  - `parse_complete_backends()`：解析 `--complete-backend`（`;` 分条、`,` 分字段、`=` 分键值），
    条目缺 `id`/`url` ⇒ **丢弃并记 error**，不当可用候选。
  - `resolve_upstream_model()`：选择器名 → 上游真名（精确命中 → 前缀命中 → 去 `fist-auto-` 兜底）。
  - `extract_completion_content()`：双读 `choices[0].message.content` 与 `choices[0].text`
    （与 `src/router/ofm_response.mbt` 同口径），空白内容判为未取到。
  - `CompletionPool`：顺序游标取候选 → POST → 抽内容；失败记账并顺延，上限 `max_attempts`
    （默认 3，且被夹到 `≤ len(backends)`）；返回 `describe()` 状态面（`cursor` / `skipped` /
    `candidates` / `stamped_at` / `warnings`）。
  - `_handle_real_completion()`：成功回 OpenAI 形状（`id` / `choices[0].message.content` /
    `finish_reason` / `usage` / `fist_auto{candidate,source_field,elapsed_ms}`）；
    失败回 **502 + 明确 error 体**（含 `attempts[]` 逐候选归因）。

### 1.2 凭据面（不新增泄面）

- 上游 key **只从环境变量读**（`--complete-backend` 里的 `env=ZAI_API_KEY`），
  不落盘、不回显、不进日志（日志只打 `sha256=…` 前缀的面是网关自身 API-key）。
- 端点自身的客户端鉴权沿用既有 §4.1 口径（`--api-key-file`），实测未认证 ⇒ **401**。
- 本单所有启动参数里**没有出现任何密钥字面量**。

## 2. 验收实测（四格 · 时间戳读数）

验证实例：`python scripts/fist_gateway.py --service-id fist-auto --port 18654 --host 127.0.0.1
--db temp/fist-auto-verify.db --no-join-model-router --api-key-file .fist-mbt/data/svc-freebuff.apikey
--complete-model-prefix "fist-auto-" --complete-backend "id=zai,…,fist-auto-glm>glm-4.6;
id=lc,…,fist-auto-lc>LongCat-2.5-Preview"`

| 格 | 输入 | 读数 | 判定 |
|---|---|---|---|
| **T1 真内容** | `model=fist-auto-glm`，prompt `reply with exactly: PONG` | HTTP **200**；`content='PONG'`；`finish_reason=stop`；上游 `id=202611252044489fe81224c720496d`；`usage.total_tokens=33`；`fist_auto={"candidate":"zai","source_field":"message.content","elapsed_ms":1887}` | ✅ 真模型输出，非回执 |
| **T2 失败顺延 + 如实归因** | `model=fist-auto-nomap`（两候选都没映射） | HTTP 502；`attempts=[{lc, HTTP 400, "Unsupported model (model=nomap)"}, {zai, HTTP 400, "Unknown Model"}]`；`cursor=3`；`used=1` | ✅ 顺序轮转、失败记账、**不假成功** |
| **T3 受理语义未变** | `model=plain`（不命中前缀） | HTTP **200**；`id=chatcmpl-T0r2`；`content='任务已受理：T0r2（fist-auto）…'`；带 `fist_task_id` | ✅ 原路径逐字保留（注意它真发了一笔任务，见 §4） |
| **T4 缺候选错误体** | 空候选实例（仅 `--complete-model-prefix`），`model=fist-auto-glm` | HTTP **502**；`error.message="无可用补全候选（未配置 --complete-backend）"`；`candidates=[]` | ✅ 明确错误体 |
| **T4b 认证边界** | 同上，不带 `Authorization` | HTTP **401** | ✅ 鉴权未被绕开 |

补充读数（离线单测，非 HTTP）：`parse_complete_backends` 对缺 `id/url` 条目**丢弃并计 error**；
`extract_completion_content` 三格分别得 `('PONG','message.content')` / `('TXT','text')` /
`('','empty_content')`。

## 3. 上游可用性实测（候选取舍依据）

| 上游 | 读数 | 结论 |
|---|---|---|
| OFM relay `127.0.0.1:18326` | `FIST_OFM_KEY` / OFM-1 / OFM-2 三种 key 全 **401**「missing or invalid relay key」 | **已轮换失效** ⇒ 不作候选 |
| z.ai `https://api.z.ai/api/paas/v4/chat/completions` | `glm-4.6` → `content='PONG'`，`usage.total_tokens=34`；`/v1/models` 列 13 个 id | ✅ 可用（T1 实际使用） |
| LongCat `https://api.longcat.chat/openai/v1/chat/completions` | `LongCat-2.5-Preview` → `content='OK'` | ✅ 可用（第二候选） |
| deepseek / openrouter / groq / turbao | 402 余额不足 / 额度不足 / 403 / 模型不存在 | ❌ 本轮不可用 |

⚠️ 两条实测细节写进代码注释与本节，避免下一轮重踩：
- **`max_tokens` 必须给足**：`max_tokens=1/32` 时推理吃掉预算 ⇒ `content=''` + `finish_reason=length`
  ⇒ 会被 `extract_completion_content` 正确判为「未取到内容」（这是特性不是 bug）。
- **上游模型名不接受选择器前缀**（§摘要第 4 条的缺陷根因）。

## 4. 资源消耗

| 项 | 读数 |
|---|---|
| 新增代码 | `scripts/fist_gateway.py` +约 200 行（该文件工作树总差 595 insertions，**含他方并发 hunk**，见 §5） |
| 依赖 | 零新增（Python stdlib：`urllib.request` / `json` / `threading`） |
| 构建产物 | 无（纯 Python 脚本，未动 MoonBit 源码 ⇒ 不需要 `moon fmt` / `moon info`） |
| 验证实例 | 临时库 `temp/fist-auto-verify.db`（gitignore 内，未进提交面）、端口 18654/18655（已释放） |
| 外部调用 | 上游真补全 3 次（T1×2 + T2 两候选各 1 次，另 T3 未调上游） |

## 5. 缺口与风险

1. **共享文件并发编辑（本轮实测发生的撞车）**：`scripts/fist_gateway.py` 在 20:41:22 被
   **另一 agent 同时扩展**（新增 `skip_reason_of` / `stamped_at` / `skipped` / 记账字段，
   文件 1034 → 1408 行，工作树 diff +595）。我的分流接线（:1069-1072）与 handler（:1122）
   **仍在且编译通过**，并已按**当前文件版本**复跑四格（读数见 §2）。
   ⇒ **提交时必须只提交自己那几段**，不能整文件落盘（`git add scripts/fist_gateway.py` 会带走他方 WIP）。
2. **T3 会真发任务**：走受理路径会 `publish` 一笔真任务（实测产生 `T0r2`）。验收调用应控制频次，
   且该笔任务需按仓库既有流程处理，不要留孤儿。
3. **顺延上限的语义**：`max_attempts` 默认 3，但被夹到候选数；候选少于 3 时不会重复试同一候选
   （这是有意的，避免对同一死候选空转）。若要「允许重试同一候选」，需另议。
4. **未做流式**：本单是同步补全；`stream:true` 未实现，当前按非流式处理（回完整 content）。
5. **`used` 计数只作准入辅助**：按裁决 A4，本地计数**不作计费真源**，不据此宣称「省积分」。
6. **接力棒契约**：按实测，`submit` schema 只有 `task_id/namespace/agent`，交付摘要落本报告；
   `verify` 须先有一条新鲜 passed 的 `run_check`（`created_at >= 任务 updated_at`）。

## 6. 后续建议

1. 把 §5.1 的并发段拆分干净：本单的候选池/handler 段建议后续**抽成 `scripts/_complete_pool.py`**
   （`_` 前缀自动命中电池豁免规则），既减少共享文件冲突面，也符合「共享模块以 `_` 开头」惯例。
2. 若 relay 恢复，加一条候选即可（`env=FIST_OFM_KEY`），无需改码。
3. 长期看，`resolve_upstream_model` 的「去前缀兜底」是软约定；建议候选表**显式写全**所有模型映射，
   让状态面的 `skipped` 能解释每一名的归属。
4. 建议给真补全面补一条常驻判据（HTTP 起停 + 真内容断言 + 空池错误体断言），
   否则这一格目前只有本报告的实测读数，没有 CI 锁。

## 来源

- 计划：`fist-mbt/plan/active/2026-11-25-fist-auto-model.md`
- 设计先案：`reports/2026-11-25-fist-auto-design-report.md`（T0r124）
- 实现：`scripts/fist_gateway.py`（`parse_complete_backends` / `resolve_upstream_model` /
  `extract_completion_content` / `CompletionPool` / `_handle_real_completion` / 两个 CLI 旗标）
- 对照口径：`src/router/ofm_response.mbt`、`src/router/ofm_chat.mbt`（同族协议解析，未改动）
- 凭据面：`.fist-mbt/data/svc-freebuff.apikey`（仅用于端点鉴权，未入任何产出文件）
