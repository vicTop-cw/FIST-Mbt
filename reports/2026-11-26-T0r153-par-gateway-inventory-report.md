# T0r153 回执：三 · par-gateway 网关（五级路由链）· 只读盘点

- 任务：T0r153（namespace=autoplan，执行身份 codeforce）
- 约束遵守：**只读盘点**——fist-models 仓与 fist-mbt 仓本轮零改动；产出物仅本报告。
- 盘点对象：`E:/IDEProjects/AI/fist-models/`（par-gateway 本体）

## 一、现状面（实测）

### 1. 仓与提交态
- 首提交 `232b810` 仅含 `.gitignore` + `README.md`（33 行）；**`par_gateway/` 与 `providers/` 共 17 个文件仍是 untracked**（T0r152 移植产物尚未收编进 git）。
- `data/`、`tests/` 目录为空（无 key、无 db、无测试）。

### 2. 已具备的模块（文件路径实测）
| 文件 | 行数 | 对五级链的作用 | 现状 |
|---|---|---|---|
| `par_gateway/cache.py` | 142 | ① 结果缓存 | `get_cached/set_cached/clear_cache/cache_stats` 已齐，SQLite 落 `_get_conn` |
| `par_gateway/task_splitter.py` | 315 | ② 任务分级 | 移植原样，未见 chat/code/deep-think/长文四档对接面 |
| `par_gateway/router.py` | 174 | ③④ 路由+冷却 | `route()/mark_success/mark_failure/_health/_is_in_cooldown` 已有（SQLite health/cooldown） |
| `par_gateway/context_compressor.py` | 122 | 长文压缩 | 移植原样，未接线 |
| `par_gateway/providers/`（11 文件） | — | ③ 免费通道 | registry 可导入（T0r152 实测），Playwright 双后端保留；**单人单号串行/限流冷却 wrappers 未见** |
| `par_gateway/http_skeleton.py` | 176 | HTTP 底座 | `/health` + api-key（X-API-Key/Bearer，sha256）+ chat 503 分支；`--selftest` 5 格 |
| ⑤ 审计账本 | — | **缺失** | 无任何 ledger 实现或文件 |

### 3. 阻塞面
- **端口 18660 双 PID 未收口**：`netstat` 实测 `LISTENING 49636` 与 `58920` 双监听（与 T0r152 报告一致，未变化）。任务三起网关前必须先 `tasklist` 定归属，决定复用或回收。
- `data/` 无 `api.key`、无付费兜底配置文件——④ 级（自有 api-key 官方端点）与鉴权强制档的输入都缺。
- 免费通道「真实出活一轮」验收需要 Playwright 浏览器环境（③ 级联调前提）。

## 二、五级链逐级差距（最小改动方案）

实现底座按 T0r152 建议以 `par_gateway.http_skeleton.serve()` 为准，把 chat handler 的 503 分支替换为链式分派：

| 级 | 内容 | 依赖（已有/缺） | 最小改动建议 |
|---|---|---|---|
| ① 缓存 | 命中即返 | cache.py 已齐 | handler 先 `get_cached(question)`，命中直接 200 回包 |
| ② 分级 | chat/code/deep-think/长文 | task_splitter.py 原样 | 新增一个薄分类函数（关键词/长度启发式即可），选档位喂 route() |
| ③ 免费通道 | provider 层串行调用 | providers/ 已移植；**缺串行锁+冷却 wrapper** | `router.mark_failure` 已有冷却语义，包一层 `threading.Lock`（单人单号） |
| ④ 付费兜底 | 自有 api-key 官方端点 | **缺配置文件**（建议 `data/paid.json`：url+key，gitignore 已盖） | 免费失败/冷却时读配置直连官方 `/v1/chat/completions` |
| ⑤ 账本 | 每次调用记：通道/命中/降级/token 花费与节省 | **缺** | 新增 `par_gateway/ledger.py`（SQLite 单表 append），handler 每请求写一行 |
| CLI | `par ask/run/log --selftest` | **缺** | 新增 `par_gateway/cli.py` 或 `par.py`，三子命令分别走链/常驻/读账本 |

实现顺序建议：⑤ ledger → ①缓存接线 → ②分级 → ④付费（纯 HTTP，无需浏览器，先通）→ ③免费通道联调（Playwright 环境另轮）→ CLI。这样除 ③ 外全链可先 `--selftest` 绿。

## 三、验收对照（任务卡要求 vs 当前可达成）

- `--selftest` 全绿：骨架 5 格已绿；链化后需扩展格子（缓存命中/降级/账本写入变异对照）。
- 免费通道真实出活一轮：**本轮未做**（只读约束 + 浏览器环境未备）。
- 拔免费通道自动降级到付费：需 ④ 配置文件先落。
- 账本可对表：需 ⑤ 实现后手工对表。

## 四、遗留风险

1. 18660 双 PID 未收口（49636/58920）——起服务必冲突。
2. par_gateway/ + providers/ 17 文件 untracked——任务三动工前应先收编进 git，否则改动无版本保护。
3. 鉴权「无 key 本机免认证档」需在任务三一并收紧为强制档（key 存 data/）。

## 五、产出物路径

- 本报告：`reports/2026-11-26-T0r153-par-gateway-inventory-report.md`
- 盘点对象：`E:/IDEProjects/AI/fist-models/par_gateway/`（7 文件）、`providers/`（11 文件）
- 依据：`fist-mbt/plan/active/2026-11-26-fist-models-dispatch.md` 工作项三、`fist-mbt/plan/draft/2026-11-26-personal-auto-router.md`、`reports/2026-11-26-T0r152-asset-porting-report.md`
- fist-mbt 仓与 fist-models 仓本轮**零代码改动**。
