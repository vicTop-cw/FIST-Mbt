# T0r157 布局迁移（plan/ → plans/ 按标准 §2.1/§2.2）报告

- 任务：T0r157（ns=autoplan）· 执行身份：xiaoquan · 日期：2026-11-26
- 依据：`fist-mbt/plan/draft/2026-11-23-fist-project-dev-standards.md` §2.1/§2.2（该标准文档本身已随本迁移落至 `fist-mbt/plans/`）
- 红线遵守：只动 `fist-mbt/` 公开侧与 `.fist-mbt/` 私有侧结构，未碰 `src/`；未做 git 提交（留给 owner 复核）。

## 一、结论

1. **plan/ → plans/ 迁移完成且内容零丢失**：旧树 25 个跟踪文件逐条映射（11 条 git rename R100 + 14 条删后重放 hash 全同），`plan/` 旧目录零残留；`plan/active/` 区本仓从未存在（0 文件，无需映射，T0r42 当年即记其缺位）。
2. **templates/ 已补建**：`fist-mbt/templates/`（含 README）；`memory/`、`docs/`、`reports/`、`scripts/` 归位核对 = 仓根（本仓既定内容面，全部守卫/AGENTS 引用均为根级路径），与 §2.1 骨架的差异见「三、分析 ③」。
3. **私有侧 `.fist-mbt/` 八目录（tmp/data/logs/cache/state/pool/lock/db）8/8 在位，0 新建**。
4. **守卫三格**：`check_plan_location` 两格绿（真跑 rc=1 = 电池登记 known-red 精确命中，selftest 58/58 rc=0；plans 面 36 份 0 违例、P10 新散落 0）；`check_fist_layout` **无执行面**（无脚本/无电池格/无 CI 步）⇒ 差异说明 + 本轮人工核其预期覆盖；`check_doc_surface` 两格红（真跑 rc=1、selftest rc=2）⇒ 全部为**存量红**（T0r59 前一日同款读数），违例面均非本任务触碰文件，见「三、分析 ②」。
5. **验收**：映射清单落本文件（§2.4）；标准文档 `2026-11-23-fist-project-dev-standards.md` 仍 `status: 提案中`，待 human_steward 定案。

## 二、证据（实测读数）

### 2.1 内容一致性核验（2026-11-26 实跑）

- 11 条 staged rename：`git diff --cached --find-renames --stat -- fist-mbt/` = 11 files changed, **0 insertions(+), 0 deletions(-)**（R100）。
- 14 条删后重放：`git rev-parse HEAD:<旧路径>` 与 `git hash-object <新路径>` 逐条比对 = **14/14 SAME**（逐条结果见 §2.4 表注「验」列）。
- 残留检查：`fist-mbt/` 下现仅 `plans/`、`reports/`、`templates/`（本轮新建），`plan/` 目录已不存在。

### 2.2 守卫读数（2026-11-26 实跑）

> 说明：`run_guards.py` 无按格过滤旗标（仅 `--selftest`/`--list`/`--case-timeout`），本轮直接真跑两把既有判据脚本（与电池格等价），电池登记对表如下。

| 电池格 | 真跑 rc | 电池登记 | 判定 |
|---|---|---|---|
| `check_plan_location.py`（真跑） | 1 | `expected(..., 1)` known-red（longrun 车道债） | **绿**（known-red 命中：唯一违例与登记逐字一致） |
| `check_plan_location.py --selftest` | 0（58/58） | `case()` expect 0 | **绿** |
| `check_doc_surface.py`（真跑） | 1 | `case()` expect 0 | 红（**存量**，见分析②） |
| `check_doc_surface.py --selftest` | 2 | `case()` expect 0 | 红（**存量**，见分析②） |
| `check_fist_layout` | —（脚本不存在） | 无电池格、无 CI 步 | **无执行面** ⇒ 差异说明，见分析① |

- `check_plan_location` 真跑细节：plans 面 36 份（按名跳过 README.md 1 份）0 违例；proposals 面 3 份 1 违例（`[P9] docs/proposals/2026-11-22-longrun-upgrade-proposal.md` 缺 `status` —— 存量 longrun 车道债）；P10 散落对表：全仓扫 1412 份日期前缀文档、基线 28 条、**新散落 0**。
- `check_doc_surface` 真跑违例面（全部为 188→197 工具计数漂移 + 他车道 WIP）：J3 `README.md`（「19 组」vs 实测 21 个分组标题）、J7 `docs/项目申报书.md:127`（「三形态」旧口径）、J14 ×8（`cmd/cli/help_topics.mbt`×3、`ARCHITECTURE.md:93`、`templates/tool_use_rubric.md:13`、`docs/agent-map.md`×3，均自述 188 vs 真源 197）、J14 分组和=188、J16 help_topics 分组表漏列 9 工具。

### 2.3 私有侧八目录

```
for d in tmp data logs cache state pool lock db; do [ -d ".fist-mbt/$d" ] && echo "OK $d" || echo "MISSING $d"; done
→ OK tmp / OK data / OK logs / OK cache / OK state / OK pool / OK lock / OK db   （8/8）
```

注：磁盘目录名为 `.Fist-Mbt`（NTFS 大小写不敏感，与 `.fist-mbt` 同一路径）；`.gitignore` 小写 `/.fist-mbt/` 条目本机生效。未改名（活库 + 运行中进程，改名收益零、风险实）。

### 2.4 迁移映射清单（旧路径 → 新路径，逐条）

**A. 在流计划：`plan/draft/` → `plans/` 根**（16 条：11 条 staged rename「验=R100」+ 5 条删后重放「验=hash 同」）

| # | 旧路径 | 新路径 | 验 |
|---|---|---|---|
| 1 | fist-mbt/plan/draft/2026-10-22-fist-dir-layout-governance-proposal.md | fist-mbt/plans/2026-10-22-fist-dir-layout-governance-proposal.md | R100 |
| 2 | fist-mbt/plan/draft/2026-10-22-rx-mbt-lightweight-proposal.md | fist-mbt/plans/2026-10-22-rx-mbt-lightweight-proposal.md | R100 |
| 3 | fist-mbt/plan/draft/2026-10-28-bug470-owner-decision.md | fist-mbt/plans/2026-10-28-bug470-owner-decision.md | R100 |
| 4 | fist-mbt/plan/draft/2026-10-29-commissar-poll-proposal.md | fist-mbt/plans/2026-10-29-commissar-poll-proposal.md | R100 |
| 5 | fist-mbt/plan/draft/2026-10-29-wt03-verdict.md | fist-mbt/plans/2026-10-29-wt03-verdict.md | R100 |
| 6 | fist-mbt/plan/draft/2026-11-18-quartermaster-role-plan.md | fist-mbt/plans/2026-11-18-quartermaster-role-plan.md | R100 |
| 7 | fist-mbt/plan/draft/2026-11-20-f094-multibutler-phase1.md | fist-mbt/plans/2026-11-20-f094-multibutler-phase1.md | R100 |
| 8 | fist-mbt/plan/draft/2026-11-20-f094-phase3-worktree-dispatch.md | fist-mbt/plans/2026-11-20-f094-phase3-worktree-dispatch.md | R100 |
| 9 | fist-mbt/plan/draft/2026-11-21-fist-agent-service-platform.md | fist-mbt/plans/2026-11-21-fist-agent-service-platform.md | R100 |
| 10 | fist-mbt/plan/draft/2026-11-21-tokensaver-integration.md | fist-mbt/plans/2026-11-21-tokensaver-integration.md | R100 |
| 11 | fist-mbt/plan/draft/2026-11-21-web-model-agent-service.md | fist-mbt/plans/2026-11-21-web-model-agent-service.md | R100 |
| 12 | fist-mbt/plan/draft/2026-11-18-quartermaster-default-rules.json | fist-mbt/plans/2026-11-18-quartermaster-default-rules.json | hash 同 |
| 13 | fist-mbt/plan/draft/2026-11-22-autoplan.md | fist-mbt/plans/2026-11-22-autoplan.md | hash 同 |
| 14 | fist-mbt/plan/draft/2026-11-22-chatgroup-gui.md | fist-mbt/plans/2026-11-22-chatgroup-gui.md | hash 同 |
| 15 | fist-mbt/plan/draft/2026-11-23-fist-project-dev-standards.md | fist-mbt/plans/2026-11-23-fist-project-dev-standards.md | hash 同 |
| 16 | fist-mbt/plan/draft/2026-11-23-test-boundary-hardening.md | fist-mbt/plans/2026-11-23-test-boundary-hardening.md | hash 同 |

**B. 终态计划：`plan/done/` → `plans/archived/`**（3 条，hash 同）

| # | 旧路径 | 新路径 | 验 |
|---|---|---|---|
| 17 | fist-mbt/plan/done/2026-10-24-wt03-sparse-scripts-proposal.md | fist-mbt/plans/archived/2026-10-24-wt03-sparse-scripts-proposal.md | hash 同 |
| 18 | fist-mbt/plan/done/2026-10-26-4pools-rhop-roadmap-proposal.md | fist-mbt/plans/archived/2026-10-26-4pools-rhop-roadmap-proposal.md | hash 同 |
| 19 | fist-mbt/plan/done/2026-11-25-tnr-standard-alignment-report.md | fist-mbt/plans/archived/2026-11-25-tnr-standard-alignment-report.md | hash 同 |

**C. 定案记录：`plan/decisions/` → `plans/decisions/`**（5 条，hash 同，目录名沿用）

| # | 旧路径 | 新路径 | 验 |
|---|---|---|---|
| 20 | fist-mbt/plan/decisions/2026-10-22-001-dir-layout-governance.md | fist-mbt/plans/decisions/2026-10-22-001-dir-layout-governance.md | hash 同 |
| 21 | fist-mbt/plan/decisions/2026-10-22-002-rx-mbt-lightweight.md | fist-mbt/plans/decisions/2026-10-22-002-rx-mbt-lightweight.md | hash 同 |
| 22 | fist-mbt/plan/decisions/2026-10-28-bug470.md | fist-mbt/plans/decisions/2026-10-28-bug470.md | hash 同 |
| 23 | fist-mbt/plan/decisions/2026-10-29-challenge-level.md | fist-mbt/plans/decisions/2026-10-29-challenge-level.md | hash 同 |
| 24 | fist-mbt/plan/decisions/2026-10-29-wt03.md | fist-mbt/plans/decisions/2026-10-29-wt03.md | hash 同 |

**D. 目录说明文件**（1 条）

| # | 旧路径 | 新路径 | 验 |
|---|---|---|---|
| 25 | fist-mbt/plan/README.md | fist-mbt/plans/README.md | hash 同（本轮另做口径同步，见分析④，追加式修订） |

**目录级映射**：`plan/`（整目录，25 文件）→ `plans/`（根=在流 36 .md + 1 .json + README）；`plan/done/` → `plans/archived/`；`plan/decisions/` → `plans/decisions/`；`plan/active/` **本仓从未存在**（git 跟踪树与磁盘均 0 文件），无映射。

**非迁移面（plans/ 下新增在位，无旧路径）**：21 份计划（2026-11-22~11-26 近几轮 autoplan 直接在 `plans/` 新建，未跟踪）+ `plans/meta/`（5 件：README/_schema.example.yaml/cross-machine-pools.yaml/fistcode-rebuild-closed-source.yaml/upstream-elimination.yaml）+ 本轮新建 `fist-mbt/templates/README.md` + 本报告。

## 三、分析（含三格差异说明）

1. **check_fist_layout 无执行面（差异说明一）**：标准 §6 与任务卡均点名此判据（管「双骨架目录在位、根目录无机器独有工件散落」），但仓内 `scripts/` 105 把 `check_*.py` 枚举无 `check_fist_layout.py`、`run_guards.py` 电池无此格、`.github/workflows/` 9 份 0 命中、`scripts/` 全文无「双骨架/skeleton」串 ⇒ 判据**有名义、无实现**。其预期覆盖本轮人工核验代替：私有侧 8/8 在位（§2.3）；公开侧 `plans/`（根 36+1、archived/3、decisions/5、meta/5）、`reports/`（4 份）、`templates/`（本轮建）在位；`pool/` 按标准 §2.1「已推迟，等 owner 信号，暂不建」**不建**（合规）。
2. **check_doc_surface 两格红为存量（差异说明二）**：全部违例面（README.md / docs/项目申报书.md / cmd/cli/help_topics.mbt / ARCHITECTURE.md / templates/tool_use_rubric.md / docs/agent-map.md）均非本任务触碰文件；T0r59（2026-11-25）deliverable 已实读同款「全量 rc=1、selftest rc=2（J14 188 残留 + J16 漏列 9 工具）」⇒ 成因为 188→197 工具计数漂移 + 他车道 WIP，与本迁移无因果（本任务只动 `fist-mbt/` 内文件，上述表面零触碰）。
3. **§2.1 骨架与本仓实际布局的差异（差异说明三）**：骨架把 `docs/`、`memory/`、`scripts/` 列在 `fist-mbt/` 下，但本仓这些目录的内容面在**仓根**（`memory/bugs.md`、`scripts/*.py`、`docs/*.md` 全部为跟踪内容，AGENTS 与守卫引用均为根级路径）。本任务红线只允许动 `fist-mbt/` + `.fist-mbt/` ⇒ 根级目录**不迁移**，只做归位核对（四目录在位：`ls -d reports memory docs scripts templates` 仓根全命中；`fist-mbt/reports/` 为治理车道报告面，与根级历史 `reports/` 并存）+ 按字面要求补建 `fist-mbt/templates/`。骨架是否物理并拢（把根级 docs/memory/scripts 收进 `fist-mbt/`）是重迁移、涉及全仓引用改写，超出本任务边界，留 owner 裁决。
4. **plans/README.md 口径同步（追加式修订）**：旧 README 标题/硬规则/子目录表指向已退役的 `plan/{draft,active,done}` 三区（留旧口径 = BUG-514 族「自述滞后于现状」）⇒ 本轮同步标题、追加一条修订记录（历史小节逐字保留）、硬规则 1 与子目录表改指 `plans/` 新形状；未改写任何历史引用。

## 四、缺口与风险

1. **check_fist_layout 无实现**：三格之一无尺。建议单独立守卫任务（双骨架在位 + 根目录机器独有工件散落检测，rc 契约 0/1/2 + `--selftest` 含变异对照），并登记 `run_guards.py` 电池；落地前本轮人工核验是唯一在位证明。
2. **check_doc_surface 两格红会持续红进电池**（登记 expect 0）：根因 188→197 计数漂移（`help_topics.mbt` 分组表漏 9 工具 + 4 面「188」字面量 + J3 组数 + J7 三形态）。本任务红线不碰根级文件，建议单独立计数同步任务（同 T0r59 所指）。
3. **git 树态混合，待 owner 收口**：11 条 rename 已 staged、14 条删除未 staged、新文件（21 份新计划 + meta/ + templates/ + 本报告等）全部未跟踪。红线禁止提交 ⇒ owner 复核时建议 `scripts/commit_scoped.sh` + 逐文件 `--` 明确路径（AGENTS 提交纪律）。
4. **`.fist-mbt/` 磁盘目录名为 `.Fist-Mbt`**（NTFS 大小写不敏感，等效）：活库 + 常驻 server 进程持有该路径，未改名；如 owner 要统一大小写，需在停 server 窗口做。
5. **标准文档本身仍 `status: 提案中`**：本任务按其 §2.1/§2.2 先行落地归档（文档自述「定案前本基准先行生效用于归档」），定案权在 human_steward，定案后回填头部三字段。
6. **21 份新计划 + meta/ 未跟踪**：其中若含他车道在流工作项，owner 提交面核认时注意不要与本迁移混批（并发索引事故判例-11）。
