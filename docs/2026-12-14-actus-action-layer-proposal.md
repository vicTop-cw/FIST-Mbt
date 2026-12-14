# 提案：以 actus 动作层统一分发 fist-mbt 能力（免各家宿主逐份绑定）

> 日期：2026-12-14 · 状态：**已裁决并落地 S0（全量 199）+ 端到端验收**
> 关联：`docs/2026-10-12-fist-mbt-multilang-sdk-plan.md` §6（此前已立"用户确认必做"）、
> `AGENTS.md` 一源四态节、`docs/proposal-process.md`

## 0. owner 三点裁决（2026-12-14，已落地）

1. **全量上 199**——不做核心子集，注册表实测的每个 MCP 工具都生成一个动作。
2. **数据源分离**：动作版 fist-mbt 的 db 数据源分发在**各个目标项目仓库**
   （`<project>/.fist-mbt/data/fist-mbt.db`，runner 显式 `FIST_DB_PATH` 改道），
   不在 fist-mbt 开发仓、也不在 actus 动作仓。开发仓的 `fist-mbt.db` 只服务
   fist-mbt 自身开发；开发 fist-mbt 动作时的任务表在 actus 动作项目夹下；
   其它项目的任务不得进开发仓。
3. **插件态冻结**：`plugins/` 停在 0.3.17 不再迭代，分发面收敛为
   **MCP + skill + CLI + actus 动作层**。

## 0.5 S0 落地实证（2026-12-14）

- 生成器：`scripts/gen_actus_actions.py`（电池豁免面已登记：需 node+bundle 活体环境）；
  从**活体 `tools/list`** 投影（零第二份清单），`--selftest` 9 格含两处变异对照。
- 动作包：`actus 仓 actions/fist-mbt/` 199 个 `.actus.md`（mcpcf.* 点号名净化映射）。
- actus 官方校验：`python -m actus validate` → `valid: true`；索引 322 动作中 fist_mbt.* 199。
- 动作包回归网：`actus/tests/test_fist_mbt_pack.py`（audit 绑定锚点，4 测全绿）。
- **端到端**：`actus run fist_mbt.status_summary` → `status: ok`、回执 `version: 0.3.17`，
  **db 落目标项目仓** `/tmp/fist-proj-e2e/.fist-mbt/data/`（开发仓零污染）。
- 运行时 bundle 解析：`FIST_MBT_BUNDLE` 环境变量优先 → `%LOCALAPPDATA%\FIST-Mbt\fist-mbt.js`
  （**发布安装版**；注意其随 fist-mbt 升级而更新，别拿开发仓构建当常驻默认）。

## 1. 痛点（本案要消灭的东西）

fist-mbt 每次更新（工具增删/参数变更/skill 演进），atomcode、Loomy、Trae、WorkBuddy
四家宿主都要各自更新一份 MCP 配置 + skill。本仓"一源四态"已把**生成**收敛
（`gen_plugins.py` 单真源投影四宿主），但**分发**仍是四份拷贝、四次手工——
而且新增第 5 家宿主就要第 5 份，绑定越深越重。

## 2. actus 已具备的机制（实证自 ../actus 仓，非假设）

| 机制 | 真源 | 对本案的意义 |
|---|---|---|
| 动作 = `.actus.md` / `.actus.schema.md`（YAML front-matter + args JSON Schema） | `docs/03-动作规范.md` + `contracts/action.schema.json` | fist-mbt 能力可打包成 Git 分发的动作集，Markdown 即代码 |
| 三层动作边界（wheel 种子 / 用户项目 / 社区仓 curator 发现） | `docs/03-动作规范.md` §1 | 动作包放社区仓即被自动发现，"新增动作及时发现"有现成机制 |
| **聚合 MCP server：动作→MCP tools 动态映射** | `docs/06-MCP与AI集成.md`：tool 名=动作 id、inputSchema 直取动作 args 契约、**增删改实时刷新无需重启** | 任何 AI 宿主只要连上 actus 这一个 MCP server，就得到全部动作；更新即生效 |
| trust 分级 + 审计 + 成本账本 | `docs/07-信任与安全.md` | 正好补 fist-mbt 的 S1"自报身份"安全边界（BUG-430 族） |
| 五维分类（kind/purpose/industry/trigger/context） | `docs/03-动作规范.md` §2 | 动作可检索可治理，与 tool_search 思路同构 |

## 3. 架构（一次封装，处处使用）

```
src/server/server.mbt 注册表（单一真源，199 工具）
        │  gen_actus_actions.py（新生成器，沿用"零第二份清单"原则）
        ▼
actions/fist-mbt/*.actus.md 动作包（actus 仓 · Git 分发）
        ▼
actus 聚合 MCP server（动作 → MCP tools 动态映射）
        ▼
atomcode / Loomy / Trae / WorkBuddy / 任何新宿主
（各家只连 actus 这一个 server —— 一次性接入，此后免维护）
```

**"打入灵魂"的一次性成本**：每家宿主只需做一次 actus 接入
（MCP 配置加 actus server 一行 + 一份 actus 使用 skill）。
此后 fist-mbt 及后续任何 MCP（mcp-watcher、rx-mbt 等）升级，
经动作包 git 更新即可全家生效，不再有第二份拷贝。

## 4. 与现状的关系

- **四宿主 fist-mbt 专属插件态**（`plugins/`）可退役为"act us 安装引导页"，
  投影机制本身保留（动作包也走生成器，原则不变：单一真源零漂移）。
- **tool_search 思路延续**：动作包按组分册（生命周期/查询/自驱/审计…），
  避免聚合 tools 列表一次性 199 个淹没有效上下文。
- **执行链路多一跳**（宿主 → actus → fist-mbt）：动作 target 支持直连
  fist-mbt stdio/HTTP；重活走 fist-mbt 原生流水线，actus 负责编排与治理。

## 5. 分期与验收

| 期 | 内容 | 验收 |
|---|---|---|
| S0 | `gen_actus_actions.py`：从注册表投影核心动作集（生命周期 14 + 查询 5 + tool_search 等 ≈25 动作） | actus 索引动作包成功，schema 校验过 |
| S1 | actus 聚合 MCP server 联调：一家宿主（atomcode）经 actus 跑通 publish→claim→execute→submit | 任一 agent 经 actus 完成一次任务闭环 |
| S2 | 动作集扩全量 199 + 四宿主接入 + 社区仓分发 | 新增/更新动作后，四家无需改配置即生效 |
| S3 | 四宿主 fist-mbt 专属插件退役，plugins/ 收敛为 actus 引导 | 一源四态守卫族相应改版 |

## 6. 风险与边界

1. **双仓联动**：动作包在 actus 仓、生成器真源在 fist-mbt 仓 ⇒ 需约定版本锚
   （动作包 front-matter 带 fist-mbt 版本号，`check_tools_sync` 同族守卫对表）。
2. **认证边界**：fist-mbt 的 `FIST_AUTH_MODE`（soft 档）与 actus trust 分级需映射，
   否则治理面出现第二套口径。
3. **回滚成本**：四宿主插件退役前，双轨（插件态 + 动作包）并存一个版本窗口。
4. **tool_search 已是同理产物**：本版 0.3.17 的 tool_search 解决"agent 在 MCP 层找工具"，
   actus 动作层解决"跨平台分发与升级"——两层互补，不互相替代。
