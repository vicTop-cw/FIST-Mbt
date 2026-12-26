# T0r158 历史清除 · 执行报告

- 任务 id：T0r158 · 执行身份：workbuddy · 日期：2026-11-28
- 仓：`E:/IDEProjects/AI/FIST-Mbt`
- 远端：`gitcode` = gitcode.com/VictorTop/Fist-Mbt.git · `origin` = github.com/vicTop-cw/FIST-Mbt.git
- 授权：owner 明确授权历史重写 + force push（2026-11-28 再次确认"立即执行"）
- 前置清单（先列清单再动手）：`fist-mbt/reports/2026-11-28-t0r158-purge-plan.md`
- 重写前备份：`E:/IDEProjects/AI/_bak/t0r158-pre-rewrite-aca40d9ed.bundle`（**288 refs**，`git bundle verify` 通过）＋ 既有 `E:/IDEProjects/AI/_bak/FIST-Mbt-20261126/`（11-26 快照，含 .git）

---

## 一、结果摘要（结论）

- **已执行**：对双远端 **`main`** 做了 `git filter-repo` 历史重写 + `--force` push，移除了 **7 个已退役的第三方 agent 拉起/启动脚本路径**（见第三节清单）。
  - main 提交数 **2137 → 2137**（无提交丢失；仅把这 7 个路径从各提交的 tree 里剥离，没有提交因此变空被丢弃）。
  - 重写前 main tip = `aca40d9ed`，重写后 = `461568be`。
  - **本地工作树逐字节未变**（git status 前后差集 = 恰好 7 条 ` D` 消失，其余 198 条 WIP 全部保留；7 个文件磁盘上仍缺失）。
  - `moon check` = **0 errors**（92 warnings，均为既有 `test_unqualified_package`/`unused_package`，与本重写无关）。
- **关键发现 —— 任务卡两个范围前提均被只读实测证伪**（见第二节）：
  1. 「第三方 agent 拉起路径/候选池代码**在工作树已剥离、仅历史残留**」**不成立**：候选池（模型补全池）代码**正在工作树被新增（未提交）**，`git log --all -S '候选池'` = **0 提交**（历史里根本没有）；`fist_gateway.py` 历史里唯一含 `candidate/拉起/Popen` 的是**首版自启动核心**（`MAIN_CANDIDATES` 二进制路径候选 + `start_subprocess`），HEAD 仍活跃。
  2. 「api-key/token/凭据类内容**在历史中**」**不成立**：8 类凭据形态（`sk-`/`ghp_`/`github_pat_`/`gho_`/`ghs_`/`AKIA`/`gitlab_pat_`/`BEGIN PRIVATE KEY`）对**全 ref** pickaxe = **0 真命中**；唯一被跟踪的 "token" 名文件 `.agents/pr-pid-token-cache.yaml` 是 BUG-401 修复**说明文档**（`current_pid_token()` 为计算出的 PID 派生 Int32，非机密）。
  - ⇒ **按任务字面范围其实无可清除对象**。本次实际清除的是**任务卡自己指定的定位方法**（"对比当前工作树取差集"）得到的「HEAD 有、工作树已删」的已退役脚本——它们**已被 T0r161 用户裁决从工作树移除**（`run_guards.py:177` 注释佐证），purge 与既有授权一致。
- **未清除 / 后续项**：远端 **`master`（`e95ddda39a`）仍含 7 路径中的 4 个**（`run_fist_mbt_web.py` / `pipeline_tick_cron.py` / `watchdog_tick_cron.py` / `_mcp_tools.txt`）。master 是与 main **分叉**的独立分支（本地 `master=ae1d410b` ≠ 远端 `master=e95ddda39a`，各含对方没有的提交），purge 它需 owner 另行确认，**本次未动**（避免用错误的分支内容覆盖远端 master）。

---

## 二、前提证伪（为什么按字面范围是空集）

### ① 候选池 / agent 拉起 —— 不在历史
| 检查 | 命令 | 读数 |
|---|---|---|
| `候选池` 全历史出现 | `git log --all -S '候选池' --oneline -- scripts/fist_gateway.py` | **0 提交** |
| `candidate/拉起/Popen` 历史版本 | `git log --all -S '<pat>' --oneline -- scripts/fist_gateway.py` | 仅**首版 `39395dc0b`**（自启动核心，HEAD 仍用） |
| HEAD vs 工作树 fist_gateway.py | `git show HEAD:… \| wc -l` / `wc -l` | HEAD **815** 行 / 工作树 **1734** 行（候选池=10 行**新增中、未提交**） |
| 工作树新增的池/网关脚本（均未跟踪） | `git status --porcelain \| grep '^??'` | `fist-gateway.py`、`pool_contact.py`、`crosspool_bridge.py`、`git_pool_bridge.py`、`fist_msgpool_seekmoon.py`、`longrun_cli.py`、`auth_rotator.py`… |

### ② 凭据 —— 无真凭据
| 检查 | 命令 | 读数 |
|---|---|---|
| 8 类凭据形态 · 全 ref pickaxe | `git log --all -G'<pat>' --pickaxe-regex --oneline` | **全部 0 命中** |
| HEAD 真凭据值（剔除占位/`REDACTED`/假 key） | `git grep -nE '(sk-\|ghp_\|github_pat_\|AKIA…)' HEAD` | **空** |
| 历史 *apikey*/*token*/*credential* 文件 | `git log --all --name-only \| grep -iE …` | 5 个，均文档/测试/计算 token（含 `reports/2026-10-25-rxmbt-token-exposure.md` 针对**兄弟仓 rx-mbt**、真值已 `<REDACTED>`） |

---

## 三、清除清单（本次实际移除的 7 个路径）

全部满足：① 在旧 main（`aca40d9ed`）被跟踪 ② 已不在工作树磁盘 ③ 仅被注释/文档引用、无活依赖 ④ 已被 T0r161 用户裁决移除。

| 路径 | HEAD 行数 | 证据提交（最后改动） |
|---|---|---|
| `scripts/notify_agent_service_up.py` | 93 | `bd75866b2`（新增于 `8e2cf3d14`） |
| `scripts/web_bridge.py` | 952 | `bd75866b2` |
| `scripts/run_fist_mbt_web.py` | 618 | `6c18cd0c7`（命名债偿还批次） |
| `pipeline_tick_cron.py`（根） | — | `84bddb299` |
| `watchdog_tick_cron.py`（根） | — | `84bddb299` |
| `scripts/_single_exit_gate.py` | — | `6290f94f2`（T0r141） |
| `_mcp_tools.txt`（根） | — | `84bddb299` |

> 注：`fist_gateway.py` **本身未清**——它在 HEAD + 工作树均活跃（候选池正在往里加），且历史里的 `candidate/拉起` 是自启动核心，非"待清死代码"。清它会破坏活跃功能，故排除。

---

## 四、执行与验证证据

### 执行链
1. **备份**：`git bundle create E:/IDEProjects/AI/_bak/t0r158-pre-rewrite-aca40d9ed.bundle --all`（288 refs，verify 通过）。
2. **重写**（bare mirror clone，**不碰本地工作树**）：`git clone --mirror` → `git filter-repo --force --invert-paths --path <7 路径>`。`Parsed 3355 commits`，`Completely finished after 11.73 seconds`，rc=0。
3. **落地本地 main**：`git fetch <mirror> main:refs/tmp/purged-main` → `git reset refs/tmp/purged-main`（mixed，工作树不动）→ 删临时 ref。本地 `master` 曾误被 fetch 强改，已 `git update-ref` 还原为 `ae1d410b`。

### 重写前后对比
| 项 | 重写前 | 重写后 |
|---|---|---|
| main tip | `aca40d9ed` | `461568be` |
| main 提交数 | 2137 | **2137**（无丢失） |
| 7 路径在 main 历史 | 2/1/1/1/1/1/1 提交 | **全 0** |
| 7 路径在全对象库（`git log --all`） | 存在 | **0** |

### push 回执
| 远端 | 命令 | 回执 | rc |
|---|---|---|---|
| gitcode | `git push --force gitcode main` | `+ 917e37cf3...461568be9 main -> main (forced update)` | **0** |
| origin | `git push --force origin main` | `+ 917e37cf3...461568be9 main -> main (forced update)` | **0** |

> ⚠️ gitcode 侧 remote warning：`git_repo size (2.4 GiB) exceeds limit (1.0 GiB). Further push might be rejected.`（**既有**体积问题，本次 push 已成功通过，但**后续 push 可能被拒**——见第五节）。

### 本地验证
- `git log main -- <每路径>` = **全 0**；`git log --all -- <7 路径>` = **0**。
- git status 前后差集 = **恰好 7 条 ` D` 消失**（205 → 198），其余 WIP 逐条保留；7 文件磁盘上仍缺失 ⇒ **工作树逐字节未变**。
- `moon check`：`ran 27 tasks … (92 warnings, 0 errors)`，rc=0。

### 远端复核
- `git ls-remote`：gitcode 与 origin 的 `refs/heads/main` 均 = `461568be94fbeb1fc8869ce9c8977575e41678fd`（`master` 维持 `e95ddda39a` 未动）。
- 拉取远端 main tip 抽查：7 路径在双远端 `git log` 均 = **0**。
- tip tree 三方一致：local / gitcode / origin 的 `main^{tree}` = **`58c407f4`**（逐字节同内容）；远端 main 提交数 = **2137**。

---

## 五、缺口与风险

1. **远端 `master` 未清**：`e95ddda39a` 仍含 4/7 路径。master 与 main 分叉、且本地 master（`ae1d410b`）≠ 远端 master（`e95ddda39a`），直接 push 本地 purged master 会**用错误分支内容覆盖远端 master**。需 owner 确认后，对**远端 master 本体**单独 `filter-repo` 再推。
2. **gitcode 体积超限**（2.4 GiB > 1.0 GiB）：本次 push 通过，但后续 push 可能被拒。建议 owner 在 gitcode 项目设置里做 Compact，或清理大对象。
3. **本地 main 已对齐 purged 线**（`461568be`），index 已 reset，**可防未来误 push 回带**（本地 main 已不含 7 路径）。旧对象仍在本地 `.git`（经 reflog/其它本地分支可达）+ 有 bundle 备份，非安全面。
4. **既有备份过期**：`_bak/FIST-Mbt-20261126/` 停在 `204230365`，不含最新 3 提交；故本次另做了 `t0r158-pre-rewrite-aca40d9ed.bundle`（含最新 3 提交）。
5. **候选池代码的"公网暴露"正解是提交前把关**：候选池代码当前**未提交**（工作树新增），本就**不会入历史/公网**；若 owner 的底层顾虑是"候选池代码勿入公网仓"，正解是**提交前把关 / gitignore / 拆分公开面**，而非清历史（历史里本没有）。

## 六、后续建议
1. **owner 复核本报告第二节**：确认"候选池/agent 拉起代码"的真实归属——它要么**正在被新增（未提交）**、要么**是活跃核心功能**，都不在历史。
2. **master 单独处置**：若要清远端 master，请下达独立决策（对 `e95ddda39a` 本体 filter-repo + push），我照此精确执行。
3. **gitcode Compact**：处理 2.4 GiB 超限，避免后续 push 被拒。
4. **候选池代码提交前把关**：在候选池/池脚本（`fist-gateway.py`、`pool_contact.py`、`crosspool_bridge.py` 等未跟踪新增件）**提交前**做公网暴露面核查（对齐 T0r161 裁决口径）。

## 七、超额内容
- 额外核对了**远端真实分支**（main/master 分叉、本地 vs 远端 master 不一致）与**备份过期**问题，均如实写入。
- 额外做了**重写前 bundle 备份**（既有 11-26 备份不含最新 3 提交）。
- 额外用 `moon check`（0 errors）做本地可构建性佐证。

## 八、来源
- 任务卡 T0r158 全文（范围①② + 方法 + 红线 + 交付）。
- 前置清单 `fist-mbt/reports/2026-11-28-t0r158-purge-plan.md`。
- 本会话 2026-11-28 只读实测 + 重写执行读数（上表命令均可复现）。
- 前次 T0r158 报告 `fist-mbt/reports/2026-11-26-history-purge-report.md`（11-26 同结论，本轮在其后 3 提交 + 新增 WIP 上复证并加强）。
- T0r126 候选池装配报告 `reports/2026-11-25-T0r126-candidate-pool-assembly.md`（确认"候选池"=模型补全池，活跃功能）。
- T0r156 删除审计 `fist-mbt/reports/2026-11-26-t0r156-deletion-audit-report.md`（cron driver / 根临时面合规删除判定）。
- T0r161 公网暴露面清除裁决（`scripts/run_guards.py:177` 注释佐证 7 脚本已按用户裁决移除）。
