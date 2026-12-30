# 决策单：BUG-527 落地回执 + BUG-430c 迁移 + 分支保全（2026-12-30）

> 三项一并备料交 owner。本文档为新增文件（不触碰他人脏面）；bugs.md 本轮在他人脏面，URL 记录于本文。

## 一、BUG-527 上游 issue 已落地（无需决策，回执备案）

- **moonbitlang/moon#2859**：`moon 0.1.20261021+ treats library packages with cc-link-flags as executable link targets — full-project native build fails with undefined reference to main`
- 正文取自 `docs/upstream-issue-moon-native-lib-link.md`（环境/复现/根因/期望/影响五节，1307 字符）
- 账本追记待 bugs.md 脏面归属会话代录；上游回复后按其节奏回填

## 二、BUG-430c：默认认证迁移（owner 决策）

现状：`FIST_AUTH_MODE` 默认 **soft**（2026-11-13 flip），strict 未启用。
strict 前置实证（`docs/known-boundaries.md` §2.1）：

- 硬拒范围仅覆盖 `reserve_scope` / `lock_acquire` / `claim` 等已接线门；**execute / verify / submit / archive 未接 challenge**
- 身份仍是自报为主；strict ≠ 零信任边界（仍需网络隔离/网关/宿主注入）
- strict 会让 56 个调用方失败

| 选项 | 内容 | 代价 |
|---|---|---|
| **A 维持 soft** | strict 只作显式部署选项；等 execute/verify/submit 接 challenge 后再议 | 零 |
| **B 迁移 strict** | 先做开发项：execute/verify/submit 接 challenge + 56 调用方带 key 清单 | 一个功能轮 + 调用方迁移 |
| **C 关闭 430c** | 「默认 strict」从目标移除，soft 为终态，430 系列全关 | 零（目标收缩）|

## 三、分支保全（owner 决策，15 支实读）

**证据**：`git branch --merged main` 与 `--merged master` 均为空——**13 支非主干分支全部带独有提交**（main 自身 ahead 124）。直接删除会丢工作。

| 分支 | 性质 | 建议 |
|---|---|---|
| main / master | 双主干 | 必保 |
| tmp/remote-master + tmp/remote-master-backup | 同 commit e95ddda39 的镜像对 | 候删其一或全删（备份重复）|
| backup/2026-10-21-bad-merge | 10 月合并事故备份 | 备份性质，owner 裁 |
| docs/native-green-report / docs/remote-drift-remediation-plan | 文档支线（内容疑已进主干，未证实）| 逐支核对后裁 |
| fix/* 7 支（R40~R48 时代修复线）| 均带独有提交 | 逐支核对差异后裁 |
| lightwt/delta-branch-audit | 重构支线 | 逐支核对后裁 |

| 选项 | 内容 |
|---|---|
| **P 全保全** | 一律不动（现状延续，零风险）|
| **T 归档为 tag** | 每支打 `archive/<分支名>` tag 后删分支（历史可溯，工作树干净）|
| **R 逐支人工核对** | 下一轮逐支 diff 主干、列差异清单后再裁（最稳，最慢）|

## 四、owner 裁决（2026-12-30）

1. **BUG-430c → 选项 A（维持 soft）**：strict 只作显式部署选项，零改动；待 execute/verify/submit 接 challenge 后再议迁移。
2. **分支保全 → 选项 R（逐支人工核对）**：下一轮逐支 diff 双主干、列差异清单后再裁；本轮不删任何分支。

## 五、本轮无代码改动声明

BUG-527 issue 为外部动作；本决策单为新增文档。FIST-Mbt 源码零变更（工作树 95 脏面仍属并发会话）。

## 六、逐支核对表（裁决 R 执行，2026-12-30 第二批备料）

证据口径：`ahead/behind=main 侧 rev-list 计数`；**独有 patch = `git cherry main <b>` 计 `+` 行**
（patch 等价判定，比 ahead 数真实——各支 ahead 数百是旧共同祖先的距离，真实独有工作量见此列）；
远端=本地同名分支在 origin/gitcode 的存在数。

| 分支 | ahead | behind | 独有patch | 远端 | 末次 | 建议 |
|---|---|---|---|---|---|---|
| backup/2026-10-21-bad-merge | 1094 | 2262 | **1049** | 0 | 10-21 | **必保**（合并事故备份带千级独有内容）→ 归档 tag |
| docs/native-green-report | 443 | 2262 | 5 | 0 | 10-23 | 归档 tag 后删 |
| docs/remote-drift-remediation-plan | 450 | 2262 | 5 | 0 | 10-23 | 归档 tag 后删 |
| fix/diff-scope-detached-recover | 519 | 2262 | 6 | **1** | 10-24 | **候删**（远端已有副本，本地删零损失）|
| fix/display-rank-boundary | 239 | 2262 | 6 | **1** | 10-23 | **候删**（同上）|
| fix/e2e-upgrade-mirror-escape | 504 | 2262 | 5 | **1** | 10-24 | **候删**（同上）|
| fix/guard-dedupe-and-orphan-naming-r47 | 530 | 2262 | 5 | **1** | 10-24 | **候删**（同上）|
| fix/pr-automator-windows-json | 449 | 2262 | 5 | 0 | 10-24 | 归档 tag 后删 |
| fix/three-trunk-reds-r48 | 534 | 2262 | 5 | **1** | 10-24 | **候删**（远端已有副本）|
| fix/whisperer-selftest-offline | 448 | 2262 | 5 | 0 | 10-23 | 归档 tag 后删 |
| lightwt/delta-branch-audit | 545 | 2262 | 5 | 0 | 10-24 | 归档 tag 后删 |
| tmp/remote-master | 1 | 2262 | 1 | 0 | 11-26 | 留 1 支（对双支同 commit e95ddda39，删 backup 支零损失）|
| tmp/remote-master-backup | 1 | 2262 | 1 | 0 | 11-26 | **候删**（与 tmp/remote-master 逐字节同 commit）|

**汇总**：候删零损失批 6 支（5 支远端已存 + tmp-backup 重复对）；归档 tag 后删批 6 支；必保 1 支（backup bad-merge）。
## 七、执行回执（owner 批准「删 6 支候删批」，同日执行）

已删 6 支（tip SHA 留档）：fix/diff-scope-detached-recover@666f5cc36 / fix/display-rank-boundary@08c5e9e6d /
fix/e2e-upgrade-mirror-escape@88c7ffabd / fix/guard-dedupe-and-orphan-naming-r47@f52831660 /
fix/three-trunk-reds-r48@6dbb7addc / tmp/remote-master-backup@e95ddda39（与 tmp/remote-master 同 commit）。
其中 5 支 fix/* 远端仍有副本（零损失口径成立）；删后分支面 15→9：
主干 main/master + backup bad-merge + docs×2 + fix×2（pr-automator/whisperer）+ lightwt + tmp/remote-master。
剩余 6 支（归档 tag 批 + backup 必保）待 owner 后续裁决。

## 八、归档批执行回执（owner 裁决「全归档 tag 后删 7 支」，同日执行）

- **7 支附注 tag 已建**（tag 名扁平化 `/`→`-`，理由入 tag message）：
  archive/backup-2026-10-21-bad-merge（独有 1049 patch）/ archive/docs-native-green-report /
  archive/docs-remote-drift-remediation-plan / archive/fix-pr-automator-windows-json /
  archive/fix-whisperer-selftest-offline / archive/lightwt-delta-branch-audit / archive/tmp-remote-master
- **7 支分支已删**（tip SHA 见第六节表），分支面 **15→2**（main / master）
- **tag 推送**：gitcode（VictorTop/Fist-Mbt）**rc=0 七枚全落**；github 三连败（认证提示形态 1 次 + 连接超时/重置 2 次，token 经 API 200 实证有效）——**github 侧 tag 推送挂起**，网络恢复后补推同批 refs/tags
- 教训复钉：管道 `| tail` 吞 git 退出码产假绿（本轮首推假报 PUSH_GITHUB_OK），已改 rc 直采 + 日志落盘复核；上游 #2859 仍 open 零回复
