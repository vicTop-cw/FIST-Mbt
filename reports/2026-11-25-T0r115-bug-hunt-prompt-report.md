# T0r115 三件套一：方法提示词固化 · 交付报告

> **任务**：把外源 BugHunter 方法论收敛为 fist-mbt 仓内可复用的猎虫方法提示词。
> **执行身份**：codeforce ｜ **命名空间**：autoplan ｜ **日期**：2026-11-25
> **约束**：只读盘点 / 最小改动；产出物写明路径。

---

## 结果摘要

新增常驻方法提示词 `_fist_meta_prompts/bug_hunt_prompt.md`（142 行 / 10,681 字节），
把 `bb-methodology` 五阶段、`triage-validation` 7-Q 门、`redteam-mindset` + `evidence-hygiene`
的纪律逐条改写为 fist 语境口径。**不复制技能全文**（沿用 `~/.atomcode/skills/`，对齐「引用不重造」纪律）。

| 计划要求 | 落地位置 | 状态 |
|---|---|---|
| ① `bb-methodology` 五阶段映射到 fist 任务池生命周期 | §1 映射表（Phase 0~5 × 本仓动作 × 本地产出物）+ 导航规则 | ✅ |
| ② `triage-validation` 7-Q 门改写成 fist 语境自查清单 | §2 逐条对照表（Q1 可复现 / Q2 真实影响 / Q3 目标仓内 / Q4 无需特权 / Q5 未入档 / Q6 已实证 / Q7 非已知无效类）+ Pre-Severity Gate + Retraction Discipline | ✅ |
| ③ `redteam-mindset` + `evidence-hygiene` 本地等价纪律 | §3 八条等价纪律表 / §4 取证脱敏四条 | ✅ |

另含 §0 角色边界、§5 本仓验证面读数取法、§6 回传格式与落盘约定、§7 红线。

---

## 证据

| 项 | 读数 |
|---|---|
| 产出路径 | `_fist_meta_prompts/bug_hunt_prompt.md` |
| 文件大小 / 行数 | 10,681 bytes / 142 lines |
| git 可跟踪性 | `git check-ignore -v` → NOT-IGNORED；`git status --porcelain` → `?? _fist_meta_prompts/`（新目录，需 add 才进版本面） |
| 引用技能可加载 | `bb-methodology` 513 行 / `triage-validation` 418 行 / `redteam-mindset` 401 行 / `evidence-hygiene` 376 行，四份 SKILL.md 均存在于 `~/.atomcode/skills/<name>/SKILL.md` |
| 内容齐备自检 | 四个技能名在正文命中 16 处（覆盖映射/清单/纪律三块） |

**口径来源**（均为只读引用，未改动技能本体）：

- `bb-methodology` PART 2「The 5-Phase Non-Linear Flow」、PART 3 导航/20 分钟轮换、PART 4 Marker/Body-Diff/Statistical-Sample/Shell-Loop 四纪律。
- `triage-validation` THE 7-QUESTION GATE（含 Pre-Severity Gate 与 Retraction Discipline 两条附加规则）。
- 上一轮实证 `reports/2026-11-24-bughunter-selfhunt-findings-report.md`：§2 Q5/Q7 的「已知无效类」「已入档」判定直接复用其假阳性丢弃表形状。

---

## 分析

**为什么用映射而不复制全文**：本仓 AGENTS.md 有 65,244 字节注入预算硬约束，且判例「同一规则多份实现」明确禁止把
外部材料抄成第二份实现（将来两处漂移）。因此本文件只保留**指针 + 判定口径 + 本地语境**，
细节留在原技能按需加载——这与 `AGENTS.md`「同族一源库」的「优先复用、不重造」一致。

**为什么新目录取 `_` 前缀**：仓库既有惯例 `_archive/` `_build/` `_scratch/` `_proj_lang-zone/` `_release/`，
`_` 前缀表示「仓内非包元数据区」；且已实证该路径不被 `.gitignore` 命中（不会被静默吞掉）。
对照 `scripts/` 下的 prompt 文件（`explore_watchdog_prompt.md` / `pol_keeper_prompt.md`）属于**工具配套件**、
登记在 `scripts/README.md`；本文件是**会话上下文件**，由探索/管家会话直接读取，故不进 `scripts/`、
也不触发 `check_scripts_index` 的登记要求（该判据扫的是工具类辅助代码索引，`.md` 仅个别点名豁免）。

**7-Q 本仓化的取舍**：Q5「未入档」加了一条本地锚——规范面（`AI-DEVELOPMENT-STANDARD.md` / AGENTS.md）
明文写成设计的即视为已接受。这是上一轮 BUG-656「challenges 两端都不清可能是设计」被丢弃的同款形状，
写进清单可防止下一轮把它重新报上来。

---

## 缺口与风险

1. **本文件尚未提交**：`??` 未跟踪状态。本机并发 WIP 极多（session 快照 100+ 修改文件），
   任何 `git add` 都必须走 `-- <明确路径>` 逐个列文件；本轮未自行提交（提交权留给人类指挥官过闸，
   符合「只产 draft 不自动 finalize」红线）。
2. **无机器判据钉住本文件**：目前没有任何 `check_*` 读它，内容漂移不会自动报警。
   若后续要硬约束，可挂一条轻量判据（存在性 + 四技能名齐 + 7-Q 七行齐），属**下一轮**范围。
3. **覆盖台账尚未建立**：§6 指向 `reports/bughunter-coverage.md`，该文件归「三件套二：覆盖台账」，
   本轮只约定其路径与回写责任，未创建（避免跨工作项越界）。
4. **`_fist_meta_prompts/实验/...`** 在 `.qoder/worktrees/` 副本里出现过同名前缀用法，但那是 qoder 工作树的历史件，
   与本目录无冲突（本仓主树 `git ls-files _fist_meta_prompts` = 0，磁盘此前不存在）。

---

## 建议入档位置

- 本提示词：`_fist_meta_prompts/bug_hunt_prompt.md`（已在位）。
- 本报告：`reports/2026-11-25-T0r115-bug-hunt-prompt-report.md`。
- 缺陷账本：本任务**不产生** `memory/bugs.md` 条目（不是缺陷发现），故不涉及插件态重投影。

---

## 来源

- 计划唯一权威口径：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md` L18-25（三件套一）+ 红线段。
- 方法论原文：`~/.atomcode/skills/{bb-methodology,triage-validation,redteam-mindset,evidence-hygiene}/SKILL.md`。
- 上一轮实证：`reports/2026-11-24-bughunter-selfhunt-findings-report.md`。
- 体例参照：`scripts/explore_watchdog_prompt.md`（仓内 prompt 文件形态）。
