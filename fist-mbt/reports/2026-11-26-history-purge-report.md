# 历史清除任务报告 — T0r158（fist-mbt 两远端 git 历史不合规代码清除）

- 任务 id：T0r158 · 执行身份：autoclaw · 日期：2026-11-26
- 仓：`E:/IDEProjects/AI/FIST-Mbt`（本地整合线 `main` = `204230365`）
- 远端：`gitcode` = gitcode.com/VictorTop/Fist-Mbt.git · `origin` = github.com/vicTop-cw/FIST-Mbt.git
- 备份：`E:/IDEProjects/AI/_bak/FIST-Mbt-20261126/`（**只读未动**）

## 结果摘要（结论）

**未执行任何 force push / 历史改写。** 任务单两个范围前提均被只读实测**证伪**：

- **①「第三方 agent 拉起路径/候选池代码已在工作树被 P22 移除、仅历史残留」— 不成立。** 该代码在 HEAD 中**仍活跃**（`scripts/fist_gateway.py` 815 行 + 整套 agent-service 平台：guardian + 8 支 e2e + 表 + 计划 + 报告），「历史有 / HEAD 无」差集在该领域**为空**。按任务自述的定位方法（`git log -S` / pickaxe **对比当前工作树**取差集），**无可清除对象**。
- **②「api-key/token/凭据类内容在历史中」— 无真凭据。** `*.apikey` 与 `gitcode-token.txt` **从未入库**（当前为 `.Fist-Mbt/data/` 下 gitignore 本地文件）；历史内无真凭据值（`sk-`/`ghp_`/relay key pickaxe 均 0 真命中），仅有占位符与**显式标注的测试假 key**。

在**无法取得 owner 实时确认**（headless 任务池，交互式问答不可用）且**风险不对称明显偏向不破坏**的前提下，按**安全默认**处置：不做破坏性改写，落本报告如实回报。**两远端历史与 tip 维持原状，未被改动。**

## 证据（实测读数）

### ① agent 拉起/候选池代码 — 在 HEAD 活跃，非死代码
- `git cat-file -e HEAD:scripts/fist_gateway.py` → **在 HEAD**（815 行）；`git log --diff-filter=D -- scripts/fist_gateway.py` → **空**（从未删除）。
- HEAD 跟踪面（`git ls-files`）在册：`scripts/fist_gateway.py`、`scripts/gateway_guardian.py`、`scripts/blackbox/e2e_agent_{gateway,models_status,s3_header,service_http,shim_live,suite,task_ns_pairing,task_wait}.py`（**8 支 e2e**）⇒ 平台活跃、非遗留死代码。
- 「历史有 / HEAD 无」差集：`git log --all --name-only`（全 **2553** 路径） vs `git ls-tree -r HEAD`（**2378** 路径）经 `comm -23` 并按 agent/gateway/candidate/launch/spawn/svc-/apikey/token/credential 过滤 ⇒ 命中**仅一条** `docs/plans/2026-11-21-fist-agent-service-platform.md`，且已**搬迁**至 `fist-mbt/plan/draft/2026-11-21-fist-agent-service-platform.md`（内容保留，**非删除**）。
- 旧脚本 `scripts/fist-mbt-http.py / fist-mbt-web.py / fist-task-pool.py` 等 = R115「命名债偿还」批次**改名**（内容随新名保留），非删除。
- ⇒ 该领域「历史残留而工作树已无」的差集 = **0** ⇒ **无可清除对象**。

### ② 凭据 — 无真凭据入库
- `git log --all --oneline -- '*.apikey'` → **空**；`-- '*gitcode-token*'` → **空** ⇒ `*.apikey`/`gitcode-token.txt` **从未提交**（现为 `.Fist-Mbt/data/` 下 gitignore 本地文件）。
- HEAD 跟踪面真凭据值扫描（排除 `dist/` 编译面与占位符）：唯一 `ghp_` 命中为 `ghp_****REDACTED-20261127****`（`src/server/mcp_config_scaffold_wbtest.mbt:250,385`，**白盒测试夹具**，非真 token）；key 上下文长值赋值 = **0**；`.mcp.json`/`default-fist.mcp.json` 面 = **0 真凭据**。
- 历史 pickaxe：`-S"sk-[a-zA-Z0-9]{16,}"` 0 真命中；`-S"ghp_|github_pat_|gho_|ghs_"` 0 真命中；`-S"ofm-"` 仅命中**模型标签** OFM-1/2/3（非 relay 真 key——真 key 在仓外 `~/.dsh/our-free-model/settings.json`）。
- 现存「凭据形状串」仅为：**占位符**（`ghp_xxx`、`your_personal_access_token`、`set FIST_GITHUB_TOKEN=…`）与**测试假 key**（`e2e-*-live-key`、`secret123`、`deadbeef`、`ghp_****REDACTED-20261127****`）——全部**非真凭据**、且属文档/测试面。

### 远端与分支事实（供处置参考）
- 本地整合线：`main` = `204230365`。
- `origin`：`main` = `788c35f3d`（**落后本地 1 提交**）+ `master` = `34d5acaf3`。
- `gitcode`：`main` = `541bc91820` + `master` = `e95ddda39a`（另含大量 feat/fix/docs 分支）。
- ⇒ 任务单称 push 回「**master**」，但**本地整合线是 `main`**；两远端均同时存在 main 与 master，**须由 owner 明确推哪条、以及两远端是否需一致**。

### 我对活动工作树的足迹 = 0
- 全程仅**只读** git 命令（log / grep / ls-files / cat-file / status / ls-remote）+ gitignore 区 `.fist-mbt/tmp/` 内 2 个差集临时文件（`all_paths.txt`/`head_paths.txt`）。
- `git status --short | grep -c "fist-mbt/tmp"` = **0** ⇒ 未新增/修改任何**跟踪**文件；现存 `M`/`D` 条目均为**会话开始前既存**改动（与起始快照逐条一致）。
- 备份目录 `_bak/FIST-Mbt-20261126/` **只读未动**。

## 分析

1. **前提与实测矛盾**：任务单假设「① 已被 P22 从工作树剥离（死代码）、仅历史残留」，实测该代码在 HEAD 活跃且**从未删除** ⇒ 按任务自述的定位方法（对比工作树取差集）差集为空。
2. **破坏性改写的代价**：要「把 ① 从历史清除」，因 ① 在 HEAD，`git filter-repo` 必然**同时**把它从 HEAD 摘除 ⇒ 远端 tip 将失去一套仍在活跃使用的组件（fist_gateway + e2e + guardian + 表），并与本地工作树**分叉**。这直接冲突「不要破坏」红线与 owner 的初衷（以为已不在 tip）。
3. **历史改写无法「保 tip、清历史」**：① 既在 tip，任何历史改写都不改变「tip 仍含 ①」的事实 ⇒ 只清历史而保 tip 对「去除暴露」无安全意义。
4. **风险不对称**：误做破坏性清除 = 毁掉活跃功能（虽有备份可恢复，仍属重大事故）；不做 = 最坏情况 owner 复核后重下指令。安全默认明显占优。
5. **凭据面**：无真凭据入库，无「泄露凭据须抹除」的紧迫性；现存仅占位符/测试假 key，抹除会伤文档/测试而零安全收益。

## 缺口与风险

- **若 owner 判定 agent 拉起/候选池能力本身「不合规」须彻底移除**：那是一个**独立的新决策**（删除 HEAD 活跃功能 + tip 收口 + 本地工作树对齐），**不属本任务「清历史」字面范围**，须 owner 显式下达。
- **远端未变**：本任务未 force push，两远端历史与 tip **维持原状**。
- **备份完好**：`_bak/FIST-Mbt-20261126/` 只读保留，任何后续破坏性操作均可回溯恢复。
- **分支歧义**：两远端均含 main 与 master，任务单写「master」而本地整合线为 main ⇒ 后续若执行须先由 owner 明确推哪条。
- **交互式确认不可用**：本池 headless，`request_user_input` 返回「不支持交互」⇒ 本次为**安全默认**而非 owner 逐条批准；owner 复核本报告后可随时改判。

## 任务分配记录

- 执行身份：autoclaw（**单身份完成**，未拆子单、未向池 publish 子单——只读调查可一轮内完成，无需递归）。
- **未调用** `git filter-repo` / `git filter-branch` / `force push`（无授权、且无可清除对象）。
- 交互式 owner 确认尝试：**1 次**（headless 不可用，已如实记录）。

## 后续建议

1. **owner 复核**：确认 agent 拉起/候选池代码是否确实「应保留」——HEAD 活跃 + 近期 T0r90/T0r94/T0r128 持续开发 + 8 支 e2e 在跑 ⇒ **强烈倾向保留**。
2. **若确要彻底移除 ①**：请下达独立决策单，明确「删除 HEAD 活跃功能 + tip 收口方式 + 本地工作树如何对齐 + 推 main 还是 master」，届时在 `.fist-mbt/tmp/` mirror clone 走 `filter-repo` 全链（含 `remove-origin` 防误推、push 前后双验证、`--invert-path` 逐路径）。
3. **凭据面**：当前无真凭据入库；建议维持「真 key 不落仓」现状，无需历史抹除。

## 超额内容

- 额外核对了**远端真实分支**（任务单写 master、实际整合线 main）与**备份/工作树足迹**，均写入「证据」面。
- 未做破坏性 dry-run（`git filter-repo --dry-run`）——只读证据已足以定案，避免无谓触碰克隆。

## 来源

- 任务卡 T0r158 全文（scope ①② + 方法 + 红线 + 验收）。
- 本会话只读实测命令与读数（上文「证据」逐条可复现）。
- 起始 GIT STATUS 快照（确认既存改动基线）。
