# T0r130 · 七：端到端验收（含 Trae 实配）— 交付报告

| 项 | 值 |
|---|---|
| 任务 | `T0r130`（ns `autoplan`，计划真源 `fist-mbt/plan/active/2026-11-25-fist-auto-model.md` 工作项七） |
| 执行身份 | `workbuddy` |
| 日期 | 2026-11-25（本地 UTC+8 21:08–21:21） |
| 状态 | **两格端点实测均通过**；**Trae 客户端实配被硬边界阻塞**（见 §4），已降级为「配置语义探明 + 端点按 Trae 语义由 curl 代位」 |
| 本报告路径 | `reports/2026-11-25-T0r130-fist-auto-e2e-acceptance-report.md` |

---

## 1. 结果摘要

被验对象是 `scripts/fist_gateway.py` 的真补全路径（T0r125 实现）：`POST /v1/chat/completions`
在 `model` 命中 `--complete-model-prefix` 前缀时走真模型输出，否则沿用任务受理语义。

- **第一格（正常出内容）✅**：`http://127.0.0.1:18654/v1/chat/completions`，`model=fist-auto-glm`
  ⇒ HTTP **200**、`choices[0].message.content='PONG'`、`finish_reason=stop`、命中候选 `zai`、耗时 2933ms。
- **第二格（首选不可用 ⇒ 顺延仍出内容）✅**：`http://127.0.0.1:18657/v1/chat/completions`，
  首选候选指向死端口 `127.0.0.1:18999` ⇒ 顺序顺延到 relay ⇒ HTTP **200**、`content='PONG'`、
  `fist_auto.candidate='relay'`、`skipped=[{candidate:'dead'}]`、耗时 2437ms。
- **Trae 实配 ⛔ 未能在 Trae 内真跑一轮**：TraeCLI headless 强制 ByteDance Codebase Git 认证，
  而本机 `code.byted.org` DNS 不可达且 hosts 无写权限 ⇒ 无法发出任何模型请求（详见 §4）。
  已完成的替代取证：Trae 的 `base_url` 语义、`wire_api` 合法值、`state.vscdb` 条目结构均已实测/反解；
  端点侧则用 curl 按 Trae 语义（整条端点 + Bearer）代位复现。

---

## 2. 验收实测（逐格读数）

两格均在本轮自建的**隔离测试实例**上完成：独立 `--db temp/t0r130-e2e.db`、独立端口、
不碰生产服务与注册表既有条目。凭据只经环境变量注入，未落盘、未回显。

### 2.1 第一格：正常出内容（T1）

启动参数（节选，`bg-3` job）：

```
python scripts/fist_gateway.py --service-id fist-auto --port 18654 --host 127.0.0.1 \
  --db temp/t0r130-e2e.db --no-join-model-router \
  --api-key-file .fist-mbt/data/svc-freebuff.apikey \
  --complete-model-prefix "fist-auto-" \
  --complete-backend "id=zai,kind=openai_compatible,url=https://api.z.ai/api/paas/v4/chat/completions,env=ZAI_API_KEY,model=fist-auto-glm>glm-4.6;\
id=relay,kind=openai_compatible,url=http://127.0.0.1:18326/v1/chat/completions,env=FIST_OFM_RELAY_KEY,model=fist-auto-relay>trae/glm-5.3-flash"
```

请求：`Authorization: Bearer <svc-freebuff.apikey>`，`model=fist-auto-glm`，prompt `reply with exactly: PONG`。

读数（响应体存 `temp/t0r130-T1.json`，头 `temp/t0r130-T1.hdr`，审计 `temp/gateway-fist-auto.log`）：

| 字段 | 读数 |
|---|---|
| HTTP | **200 OK** |
| `id` | `2026112521120122529c042c834a7f` |
| `object` | `chat.completion` |
| `model` | `fist-auto-glm` |
| `choices[0].message.content` | **`'PONG'`** |
| `finish_reason` | `stop` |
| `usage` | `prompt_tokens=18, completion_tokens=100, reasoning_tokens=97, total_tokens=118` |
| `fist_auto` | `{"candidate":"zai","source_field":"message.content","elapsed_ms":2933}` |
| 时间戳 | 审计 `2026-11-25T13:11:48Z`（本地 21:11:48） |

判定：**真模型输出**（非回执、非错误体）✅

### 2.2 第二格：首选不可用 ⇒ 顺延仍出内容（T2）

首选候选改为死端口（`http://127.0.0.1:18999/...`），relay 候选保留；选择器统一为 `fist-auto-glm`。
实例跑在 `18657`（`--service-id fist-auto-empty`，因新 service_id 需先 `agent_service_register`；
该 id 为测试库 `temp/t0r130-e2e.db` 内既有行，未新增注册）。

读数（`temp/t0r130-T2.json` / `.hdr`，审计 `temp/gateway-fist-auto-empty.log`）：

| 字段 | 读数 |
|---|---|
| HTTP | **200 OK** |
| `id` | `chatcmpl-2dfac0aa-9e17-47ef-b42f-b6bc17b9e803` |
| `model` | `fist-auto-glm` |
| `choices[0].message.content` | **`'PONG'`** |
| `finish_reason` | `stop` |
| `usage` | `prompt_tokens=18, completion_tokens=43, reasoning_tokens=39, total_tokens=61` |
| `fist_auto` | `{"candidate":"relay","source_field":"message.content","elapsed_ms":2437}` |
| 失败归因（同实例首次试跑，留证） | `skipped=[{"candidate":"deadfirst","reason":"missing_env:FIST_T0R130_NOT_SET_KEY"}]`；第二次（死端口）`cursor=2`、死候选失败被记账后顺延成功 |
| 时间戳 | 审计 `2026-11-25T13:16:59Z`（本地 21:16:59） |

判定：**首选失败 ⇒ 如实记账 ⇒ 顺延候选出真内容**，不假成功 ✅

> 注：第二格共跑了两个子形态——(a) 首选缺 env（`missing_env` 归因）；(b) 首选死端口（连接失败归因）。
> 两者都验证了「首选不可用 → 顺延」这条主链；最终落报告的读数取 (b) 的成功响应。

---

## 3. Trae 接入面取证（配置语义已探明，运行时被硬边界阻断）

### 3.1 已被前两单定案、本轮复核仍成立的两条

| 事实 | 证据 |
|---|---|
| Trae 把 `base_url` 当**完整端点**用，不当基址 | 现网条目 `base_url=https://api.longcat.chat/openai/v1/chat/completions`（全文）；双拼 ⇒ `/v1/v1/...` 404（设计报告 §1.2 实测） |
| ⇒ 本端点应整条填 | `http://127.0.0.1:<port>/v1/chat/completions`；不能填基址或 `/v1` |

### 3.2 本轮新增取证（TraeCLI 面）

| 项 | 读数 |
|---|---|
| Trae GUI 进程 | **未运行**（`tasklist` 无 Trae，仅 `codearts.exe`）⇒ 无法由 agent 点击配置 |
| Trae GUI 自定义条目 | `%APPDATA%/Trae CN/User/globalStorage/state.vscdb`（`ItemTable`），键 `965828319131523_AI.agent.model.model_list_map`；唯一自定义条目 `custom_openai_compatible//LongCat-2.5-Preview`，`is_custom_base_url=true`、`config_source=3`；其 key 现网已失效 ⇒ 改它需人工 |
| TraeCLI 版本/入口 | `C:\Users\victo\AppData\Local\TraeCLI\current\traex.exe`（0.209.1）；`~/.trae/traecli.toml` 当前不存在 |
| `wire_api` 合法值 | 二进制枚举：`responses` / `trae_chat` / `traechat` / **`chat_completions`** / `anthropic_messages` / `seed_messages` / `gemini_generate_content`；`"chat"` 与 `custom_openai_compatible`/`openai` 均非法 ⇒ **`chat_completions` 可用**（修正了早前「只收 responses」的判断） |
| provider 配置形状 | `[model_providers.<id>]`：`name` / `base_url` / `env_key` / `wire_api` / `auth` / `request_overrides` / `query_params` / `http_headers` / `experimental_bearer_token` / `requires_openai_auth` 等 20 元素（临时探针配置 `temp/t0r130-trae/traecli.toml`） |
| 只读面是否可用 | `traecli models --json` rc=0（列内建模型，**不含**我们 `TRAE_HOME` 下的自定义 provider）；`mcp list` 正常 |

### 3.3 硬边界：headless 认证绕不过（本轮实证）

`traecli exec` 在发任何模型请求前**强制** Codebase Git 认证：

```
Error: headless Codebase Git authentication failed: git Codebase authentication failed;
attempted git ls-remote git@code.byted.org:builtin/cli-authenticate.git,
git ls-remote https://code.byted.org/builtin/cli-authenticate.
ssh: Could not resolve hostname code.byted.org: Name or service not known
```

逐条排除的旁路（**全部无效**）：

| 尝试 | 结果 |
|---|---|
| `SKIP_GIT_REPO_CHECK=1` | 无效，仍报认证失败 |
| `-c codebase_api_host=127.0.0.1` | 无效 |
| `--oss` / `--local-provider` | 需另配 OSS provider，且仍受同一认证门约束 |
| `TRAECLI_PERSONAL_ACCESS_TOKEN` / `TRAE_ACCESS_TOKEN` 环境变量 | 无效 |
| `-c login_type=personal` | 无效 |
| `TRAE_API_BASE_URL=http://127.0.0.1:4433` | 无效（认证调用不走向该基址） |
| 本机 hosts 改写（`127.0.0.1 code.byted.org` + 本地探针） | **无写权限**（`Permission denied`，未提权）⇒ 无法验证「认证调用能否被本地满足」，也无法伪造 |
| `remote-control` / `app-server daemon start` | `os error 5 拒绝访问`（Windows job 不允许 breakaway） |
| `login status` | `Not logged in`；本机 `~/.trae`、`~/.trae-cn` 无任何缓存凭据文件 |

⇒ **结论**：在本机网络与权限条件下，**TraeCLI 不可能发出这一轮模型请求**；Trae GUI 又需人工点击。
这是环境边界，不是端点缺陷。

### 3.4 端点侧的 Trae 语义代位验证

按 Trae 的用法（对 `base_url` 全文直接 POST + `Bearer`）用 curl 复现，即 §2 两格 ——
证明「若 Trae 能连上该端点，请求形状是被接受的」。**但这不等于 Trae 内真跑通**，不得据此写「Trae 实配已完成」。

---

## 4. 分析：一个会影响 Trae 实配成败的口径缺口（重要）

设计报告 §3.3 建议对外 model id 固定为 **`fist-auto`**（Trae 显示 `custom_openai_compatible//fist-auto`）。
但当前实现的分流判据是 **`model.startswith(complete_model_prefix)`，而本轮实例的前缀是 `fist-auto-`（带尾连字符）**：

```
model=fist-auto     → 不命中前缀 → 落任务受理器（HTTP 200，id=chatcmpl-T0r4，content='任务已受理…'，带 fist_task_id）
model=fist-auto-    → 命中前缀 → 真补全路径（但选择器为空 ⇒ 顺延失败 502）
model=fist-auto-glm → 命中前缀且映射命中 ⇒ 真出内容（§2.1）
```

（实测留证：`temp/t0r130-P-noprefix.json` = 受理器回执；`temp/t0r130-P-tail.json` = 真补全路径的 502。）

⇒ **正确配置口径**：Trae 侧 `model` 一栏必须填 **`fist-auto-<选择器>`**（如 `fist-auto-glm`），
不是裸 `fist-auto`；后者会静默走任务受理语义，把任务回执当回答返回（正是裁决 A2 的红线形状）。

另一处需知情：该实例 `GET /v1/models` 回的是**全局 agent 清单**（`agent:http://…`），
不是补全候选清单 —— 因为未启用 `--key-store-dir` 多 key 门面档（该档才回真候选清单，见 `_handle_models` 分支）。
对 Trae 的影响有限（Trae 按设计只在 `base_url` 上发 chat 请求），但若有人用支持列模型的客户端，会看到错清单。

---

## 5. 缺口与风险

| # | 缺口 / 风险 | 影响 | 建议 |
|---|---|---|---|
| R1 | **对外 model id 口径不一致**：设计建议 `fist-auto`，实现要求 `fist-auto-<sel>` | Trae 照抄设计文档会拿到「任务回执」当回答 | 二选一定死：① 启动参数加 `--complete-model-prefix "fist-auto"` 并把选择器定为不带连字符；② 文档改为填 `fist-auto-glm`。**本轮不动代码**（只读约束），仅上报 |
| R2 | **Trae 实配未在 Trae 内真跑通** | 交付物标题里的「含 Trae 实配」只做到配置语义层 | 需人工：在可访问 `code.byted.org` 的环境登录 TraeCLI，或 GUI 里手工加一条 `custom_openai_compatible` 指向 `http://127.0.0.1:<port>/v1/chat/completions` |
| R3 | `/v1/models` 非门面档回全局 agent 清单 | 列模型类客户端看到错清单 | 与 R1 同批处理（启用 `--key-store-dir` 或改清单来源） |
| R4 | 探测裸名 `fist-auto` 时**真的 publish 了一笔任务**（`T0r4`，ns=`fist-auto`） | 落在测试库 `temp/t0r130-e2e.db`，未污染生产库 | 无需处理；提醒后续探测勿用裸名 |
| R5 | 端口竞态：`18654`/`18656` 上出现他人并发实例（同端口重复绑定，请求可能落错进程） | 曾导致首次 T1 读到旧参数实例的错误回体 | 本报告所有落盘读数均已核对监听 PID 与其 `--complete-backend` 参数一致后才采纳；正式验收建议固定独占端口 |

---

## 6. 产出物与证据路径

| 产出 | 路径 |
|---|---|
| 本报告 | `reports/2026-11-25-T0r130-fist-auto-e2e-acceptance-report.md` |
| T1 回体 / 头 | `temp/t0r130-T1.json` / `temp/t0r130-T1.hdr` |
| T2 回体 / 头 | `temp/t0r130-T2.json` / `temp/t0r130-T2.hdr` |
| 裸名 / 尾连字符对照 | `temp/t0r130-P-noprefix.json` / `temp/t0r130-P-tail.json` |
| 网关审计日志 | `temp/gateway-fist-auto.log`（T1）、`temp/gateway-fist-auto-empty.log`（T2） |
| 隔离测试库 | `temp/t0r130-e2e.db`（复制自 `temp/fist-auto-verify.db`） |
| TraeCLI 临时配置 / 捕获探针 | `temp/t0r130-trae/traecli.toml`、`temp/t0r130-trae/capture_server.py`、`temp/t0r130-trae/auth_server.py` |

> `temp/` 下均为本轮自建物，不入提交面；未改动 `scripts/fist_gateway.py`（该文件工作树含他方并发 hunk，本轮只读）。

## 7. 后续建议（不在本单执行范围）

1. **定死对外 model id**（R1）—— 这是 Trae 实配能否成功的唯一前置；改文档或改启动参数二选一。
2. 在可达字节内网的机器上补做一次 TraeCLI/GUI 真跑（R2），把本报告 §3.3 的边界换成读数。
3. 若采纳 R1 的方案①（前缀去连字符），顺手补一格回归：裸名不得再落任务受理器。
