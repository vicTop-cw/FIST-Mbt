# T0r152 回执：二 · 资产移植

- 任务：T0r152（namespace=autoplan，assignee=workbuddy）
- 依据：`fist-mbt/plan/active/2026-11-26-fist-models-dispatch.md` 工作项「二」
- 约束遵守：归档原件零改动（只读）；fist-mbt 仓内零改动（骨架经由暂存落至 fist-models）。

## 结果摘要

三路资产全部移植到 `E:/IDEProjects/AI/fist-models/`（本机落点，git init/首推归任务一，由 xiaoquan 并行进行中）：

1. **provider 层**（Save-Token → `providers/`）：
   `_web.py`/`base.py`/`deepseek.py`/`doubao.py`/`kimi.py`/`yuanbao.py`/`local.py`/`registry.py`
   + 直接依赖 `errors.py`/`logging.py`/`playwright_bridge.py`。Playwright 双后端保留。
   导入调整仅两形：`..playwright_bridge`→`.playwright_bridge`（×4）、`..errors`→`.errors`（×1）。
   归档 sha：`9ed2e04b`。
2. **四模块**（TokenSaver → `par_gateway/`）：`cache.py`/`context_compressor.py`/`router.py`/`task_splitter.py`
   + 依赖 `logging.py`。`router.py` 的 `from .providers.registry`→`from providers.registry`（绝对导入，指顶层 providers 包）。
   归档 sha：`d151f9b3`。原逻辑逐字未改。
3. **HTTP 骨架**（fist_gateway.py → `par_gateway/http_skeleton.py`）：
   仅抽 OpenAI 兼容 `/v1/chat/completions` 形状 + api-key 鉴权（X-API-Key/Bearer，sha256 存储）+ `/health`；
   **不含第三方候选池、不含 /contact 面**；路由链留工作项三。

## 验证命令与退出码

| 验证 | 命令 | 结果 |
|---|---|---|
| 可导入 | `cd fist-models && python -c "import providers…; import par_gateway.{cache,context_compressor,router,task_splitter}"` | 全部导入 OK，`registry.list_available()` 正常返回 |
| 骨架自检 | `python par_gateway/http_skeleton.py --selftest` | `SELFTEST OK`，rc=0（5 格：/health 200、无 key 401、带 key 503、Bearer 等价、错 key 401 变异对照） |
| 真起 /health | `python par_gateway/http_skeleton.py --port 18661` | `/health`→200 `{"status":"ok"}`；chat→503（如实报未配路由） |

## 改动文件清单（全部在 fist-models/，fist-mbt 仓零改动）

- 新增：`providers/`（11 文件）、`par_gateway/`（cache/context_compressor/router/task_splitter/logging/http_skeleton.py）
- 每个移植文件头部带「出处：归档仓路径 @ 提交 sha」注释；归档原件未删。

## 遗留风险 / 现状

1. **端口 18660 已被占用**（LISTENING PID 58920 与 49636 双重监听）——任务三起网关前须先收口；本次探测用 18661 旁证。
2. `fist-models` 尚未 git init/首推（任务一进行中）；本次移植文件待任务一收编进首次提交。
3. 骨架默认绑定 127.0.0.1:18660、无 key 时本机免认证档——与派工单「api-key 鉴权（key 存 data/）」的强制档由任务三路由链一并收紧。

## 后续建议

- 任务三实现路由链时直接以 `par_gateway.http_skeleton.serve()` 为 HTTP 底座，替换 503 分支为五级链。
- 18660 双 PID 建议在任务三开工时先 `netstat`+`tasklist` 确认归属再决定复用或回收。

## 来源

- 任务卡：`fist-mbt/plan/active/2026-11-26-fist-models-dispatch.md`
- 方案：`fist-mbt/plan/draft/2026-11-26-personal-auto-router.md`
- 归档：`E:/IDEProjects/AI/_archive/Save-Token` @ 9ed2e04b、`E:/IDEProjects/AI/_archive/TokenSaver` @ d151f9b3
- 骨架源：`FIST-Mbt/scripts/fist_gateway.py` @ HEAD 204230365
