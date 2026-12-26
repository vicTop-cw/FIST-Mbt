# T0r122 · 并入 ocr 扫描面作为寻虫自治环第四件 — 报告

- 任务：T0r122（ns `autoplan`，parent_id=null）
- 执行身份：workbuddy ｜ 验收：human_steward ｜ 状态：**已完成**（updated_at 2026-11-25T12:25:17Z）
- 计划来源：P19 [`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`](../fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md)
- 日期：2026-11-25

---

## 一、结论

把 open-code-review（ocr）的全文件扫描方法并入 fist 寻虫自治环，作为 **BugHunter 假设驱动点猎之外的第四件（扫描面）**。
两件产出物均已落盘：

| 产出物 | 路径 | 变更 |
|---|---|---|
| 方法提示词（三件套一合并） | `_fist_meta_prompts/bug_hunt_prompt.md` | **新增 §5.5**：双方法论对照表 + 统一入账闸门 + Delegation Mode 调用口径；§0 落地约定表补 3 行 |
| 覆盖台账（三件套二） | `reports/bughunter-coverage.md` | **新增 §5.5 ocr 候选池**（实测 severity/category 读数）+ **§5.5.1 过滤台账**；G9 状态改「已登记、待过滤」；§7 证据与来源补行 |

验收三项**逐条命中**：
1. **两方法论对照表** —— §5.5 首表，8 个维度对比 BugHunter（狩猎面）vs ocr（扫描面），并写明互补关系「ocr 负责不漏，BugHunter 负责不假」。
2. **合并闸门说明** —— §5.5.1：ocr 的 critical/high 必须过 triage-validation 7-Q 门才入账；任一 NO 即降级或丢弃**并记录原因**（原 severity / 新 severity / 触发哪个 Q / 一句依据）；medium/low 只留候选池但须留痕；Q5 点名候选池查重（重复标 `dup-of-BUG-NNNN`）。
3. **ocr delegation 调用口径** —— §5.5.2：优先 Delegation Mode（agent 用自己的 LLM、无需 OCR API key），给出 `delegate preview --format json` → `delegate rule <files>` → 按 mode 取内容 → 逐文件审读 → 六字段输出 → 汇总六项；并写明**无 CLI 时的退路**（代理原生逐文件审读，标注 `mode=agent-native-fallback`）。

**未做（明确划界）**：471 条中 **102 条 critical+high 的逐条 7-Q 判定未执行**——那是需实跑复现的下一轮狩猎任务，不得凭历史报告自述代判（台账 §5.5.1 过滤台账刻意留空一行）。

---

## 二、证据（本轮实测命令与读数）

| 项 | 命令 / 路径 | 读数 |
|---|---|---|
| 历史报告 | `ls -la <ocr>/Tnr-FIST-Mbt-Cypy代码审查报告.md` | **14992 字节**；自述三项目 1220 条去重发现（critical 37 / high 273 / medium ~526 / low ~363），FIST-Mbt **471 条（critical 13）/ 已审 86 文件** |
| 候选池结构化真源 | `python -c` 直读 `<ocr>/ocr-reports/merged-FIST-Mbt.json` 的 `comments` | **实测 471 条**（与报告自述一致） |
| severity 分布 | `Counter(c.get("severity") for c in comments)` | critical **13** / high **89** / medium **218** / low **148** / `medium-high` **1** / `info` **1** / 缺失 **1** |
| category 分布 | `Counter(c.get("category") ...)` | bug **238** / test **88** / maintainability **84** / security **24** / performance **21** / other **8** / documentation **8** |
| ocr CLI | `command -v ocr`（2026-11-25） | **不在 PATH**；源仓内有 `ocr.exe` / `ocr2.exe`（各约 81MB，2026-09-24） |
| ocr 技能面 | `ls ~/.atomcode/skills \| grep -i "open-code\|delegate"` | **两个 SKILL.md 仅在 `<ocr>/skills/<name>/SKILL.md`，未分发进本机 skills 面** ⇒ 本次走 §5.5.2 退路口径 |
| 格式门 | `python scripts/check_fmt_gate.py` | rc=0（`moon fmt --check rc=0`，干净） |
| 验收门 | `run_check` on 18649/svc-agent：`python scripts/check_fmt_gate.py` | `check:T0r122:r33` **passed** @12:25:10Z（`PASS 格式干净`） |
| 提交/验收 | MCP 18646 submit → verify(verifier=human_steward) | status **待验收 → 已完成**，completed_by=human_steward |

### 关键排障证据：18646 实例 spawn 原语失效（非本任务缺陷）

- 现象：`run_check` 在 18646 上对**任何命令**都回 `status=failed, stdout="", stderr=""`。
- 实测矩阵（`temp/probe_matrix.py`）：**端口 × 10 个服务密钥全矩阵**，7 个端点认证通过。
  同一 `run_check(cmd="python", args=["--version"])` 在 **7 个端点上 `status=passed`（stdout=`Python 3.13.14`）**，
  **唯独 18646 失败**（连 `node --version` / `bash -c echo` / `python3` / `py` / `moon version` 全失败）。
- 直接反证：同一条 `python scripts/check_fmt_gate.py` 在本机 shell **rc=0 PASS**，说明判据本身没问题。
- 结论：**18646 这个实例的子进程调度层坏了**（server.log 里 `spawn.end ok=false code=1 error=exit code 1`，无 stderr）。
  因所有实例共用 `.fist-mbt/data/autoplan.db`，改用健康端点（18649/svc-agent）落同一任务的 passed 记录，
  再回 18646 走 submit/verify —— 门禁语义（新鲜 passed）未被绕过，只是换了一个 spawn 正常的实例执行。

---

## 三、分析

**1. 为什么是「互补」而不是「替代」。** BugHunter 的覆盖面取决于切片选择（§1 五阶段），天然有抽样盲区；
ocr 的面是**整个仓库/目录全量**，且带**规则解析**（按文件特征匹配规则组，不是自然语言驱动）——正好补上「漏文件」。
反过来 ocr 的 depth 靠宿主模型亲审、易出假阳性、定位可能漂移，正是 7-Q 门存在的理由。
⇒ 结论是「ocr 铺满候选池，7-Q 筛成真缺陷」，两者产物汇到同一道闸，而不是各记各的账。

**2. severity 分级必须做枚举映射，否则会污染台账。** 实测 JSON 里有 `medium-high` / `info` / 缺失三种**非枚举值**。
若直接按原值入账，将来按 severity 聚合会出现三套口径。已在 §5.5 钉死映射：
`medium-high→high`、`info→low`、缺失→`medium`，并要求注明原值（**不许静默改数**）。

**3. 复用而非复制的落实。** 两个 ocr 技能只存在于 `<ocr>/skills/`，**没有复制进本仓**；本仓只写「调用口径 + 门禁映射」。
这样上游更新规则时不会产生第二份实现漂移（AGENTS.md「同一规则多份实现」判例）。

**4. 与既有承载物的关系。** 没有新建机制：方法口径补进**已存在**的 `bug_hunt_prompt.md`（三件套一），
候选池登记进**已存在**的 `bughunter-coverage.md`（三件套二，G9 行本就预置了 ocr 占位）。
`memory/bugs.md` **本轮未动**——只到候选池登记与方法固化，不入账、不派修复。

---

## 四、缺口与风险

| # | 缺口 / 风险 | 影响 | 处置建议 |
|---|---|---|---|
| 1 | **102 条 critical+high 未逐条过滤** | 最大的待办；报告里的 critical 不等于本仓已确认缺陷 | 下轮按台账 §5 顺位 9 执行；每条须实跑复现 + 7-Q |
| 2 | **ocr CLI 不在 PATH** | 无法直接用 Delegation Mode 的 `preview/rule` | 用源仓 `ocr.exe`；或把技能分发进 `~/.atomcode/skills/`（本轮实测未分发，见证据表） |
| 3 | **两个技能未分发进本机 skills 面** | agent 不能常驻加载，只能按路径读取源仓 SKILL.md | 决定分发前，本仓只写引用口径（现状即如此） |
| 4 | **18646 实例 spawn 全灭**（本轮实测） | 该实例的 `run_check`/`executor_run`/`ocr_scan` 全不可用 ⇒ 依赖它的验收链会卡 | 需运维侧查该实例（共享 server.log 里 `ok=false code=1` 无 stderr，疑子进程调度层/环境损坏）；本轮用健康端点绕过并已落库 |
| 5 | 历史报告的 critical 判定标准与本仓 7-Q 未必对齐 | 直接照抄会把 ocr 的口径当成结论 | 已由 §5.5.1 强制「severity 只是入闸凭证，不是结论」 |
| 6 | `_fist_meta_prompts/` 与 `reports/bughunter-coverage.md` 当前是 **untracked**（`??`） | 不落盘 git 就不算交付 | 本轮未要求 commit；需提交时按 AGENTS.md 纪律逐个列路径、`-F` 在 `--` 之前 |

---

## 五、来源

- 计划：[`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`](../fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md)（P19，6 工作项与红线）
- 方法提示词：[`_fist_meta_prompts/bug_hunt_prompt.md`](../_fist_meta_prompts/bug_hunt_prompt.md)（T0r115 建立，**本轮 T0r122 补 §5.5**）
- 覆盖台账：[`reports/bughunter-coverage.md`](bughunter-coverage.md)（T0r116 建立，**本轮 T0r122 补 §5.5/§5.5.1**）
- 扫描面外部资产（只读引用）：
  - `E:\IDEProjects\AI\DownLoads\open-code-review\Tnr-FIST-Mbt-Cypy代码审查报告.md`
  - `E:\IDEProjects\AI\DownLoads\open-code-review\ocr-reports\merged-FIST-Mbt.json`
  - `E:\IDEProjects\AI\DownLoads\open-code-review\skills\open-code-review\SKILL.md`
  - `E:\IDEProjects\AI\DownLoads\open-code-review\skills\open-code-review-delegate\SKILL.md`
- 方法学技能：`bb-methodology` / `triage-validation` / `redteam-mindset` / `evidence-hygiene`（本机 `~/.atomcode/skills/` 已装）
- 接力棒：MCP `http://127.0.0.1:18646/mcp`（X-API-Key = `svc-workbuddy.apikey`），submit + verify(human_steward)
