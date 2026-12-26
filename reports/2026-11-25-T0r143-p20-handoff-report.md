# T0r143 · 七：与 P20 的衔接 —— 衔接说明 + 复测记录

| 项 | 值 |
|---|---|
| 任务 | T0r143（ns `autoplan`）· 计划 `fist-mbt/plan/active/2026-11-25-global-net-exit.md` 条目七（:36-37） |
| 执行身份 | codeforce |
| 日期 | 2026-11-25 |
| 约束 | 只读盘点 / 最小改动；产出物写明路径 |

---

## 一、结论摘要

条目七的两条明文要求**均已在位，并经真 HTTP 实测复检**（非离线推演）：

1. **「首选不可用时落到下一候选」——已生效。**
   出口 `CompletionPool` 以 `max_attempts`（夹到候选数）做环形顺延。实测 G1：首选候选返回 HTTP 400 后自动顺延到下一候选，并**返回真实模型正文**（`content='PONG'`）。
2. **`used` 计数只作准入辅助（A4）、不宣称省积分——口径成立。**
   实测 G2：全部候选失败时，失败候选 `used` 保持 0、只累加 `fail_count`；成功过一次者 `used=1`。出口源码注释（`scripts/fist_gateway.py:219`）已写明「本地 `used` 不作计费真源」；`2026-11-25-global-net-exit.md` 全文仅 :37 一处出现「省积分」，且是否定式（「不在本计划宣称省积分」）⇒ **无违规宣称**。

**同时定位到一处真实未回填项（本轮不改代码，见 §五）**：
P20 的轮转**真源模块** `scripts/_laya_rota.py`（T0r127 交付，自带 23 格单测全绿）在**全仓范围内零 import**——没有任何出口消费它。出口侧另有一套自写的简化 `CompletionPool`，其 `_pick_next()` **不做任何过滤**，状态字段 `cooldown_until` 只初始化、**从不写入也从不读取**（死字段）。即 P20 结论里的**「连续失败进冷却 / 额度耗尽 / busy / dead 过滤」这一半没有回填到出口**，只有「顺延」这一半在。

---

## 二、口径真源（本单据以判定）

| 口径 | 位置 |
|---|---|
| 条目七正文与产出物要求 | `fist-mbt/plan/active/2026-11-25-global-net-exit.md:36-37` |
| 裁决 A1–A4（A4 = `used` 只作准入辅助） | `fist-mbt/plan/active/2026-11-25-fist-auto-model.md:82-85`（A4 在 :85） |
| 红线「不做『省积分』宣称；本地计数只作准入辅助」 | `fist-mbt/plan/active/2026-11-25-fist-auto-model.md:91` |
| 工作项四「laya 轮转策略落地」（**未勾选**） | `fist-mbt/plan/active/2026-11-25-fist-auto-model.md:52-55` |
| 出口实现 | `scripts/fist_gateway.py:209-393`（`CompletionPool`） |
| P20 轮转真源 | `scripts/_laya_rota.py:155-296`（`CandidatePool`） |
| 其单测（23 格 + 变异对照） | `scripts/test_laya_rota.py` |
| 候选池清单（model 级可用性分裂实证） | `reports/2026-11-25-T0r126-candidate-pool-assembly.md` §2.1 |
| 记账可观测面（条目六交付） | `reports/2026-11-25-T0r129-accounting-observability-report.md` |

---

## 三、实测复测记录（真 HTTP，非离线）

**方法**：起两个受控网关实例（临时库副本 + 临时端口，结束后已关停、临时库已删），
用**真实上游**（智谱 `api.z.ai` / LongCat `api.longcat.chat`）实打 `/v1/chat/completions`。
命令形态（要点：候选表用 `;` 分隔，model 选择器支持 `选择器>上游名`）：

```
python scripts/fist_gateway.py --service-id <id> --port <p> --db <临时库副本> \
  --no-join-model-router --api-key-file .fist-mbt/data/svc-freebuff.apikey \
  --complete-model-prefix "fist-auto-" \
  --complete-backend "id=zai,kind=openai_compatible,url=<zai>/chat/completions,env=ZAI_API_KEY,model=fist-auto-glm>glm-4.6;id=lc,kind=openai_compatible,url=<lc>/chat/completions,env=LONGCAT_API_KEY,model=fist-auto-lc>LongCat-2.5-Preview"
```

| 格 | 场景 | 实测读数 | 判定 |
|---|---|---|---|
| **G1** | 首选不可用 → 落下一候选 | 请求 `model=fist-auto-lc`；`zai` 候选因选择器未命中回 HTTP 400 → 顺延 `lc` → `content='PONG'`，`fist_auto={'candidate':'lc','source_field':'message.content','elapsed_ms':1983}` | ✅ 出真内容，非任务回执 |
| **G2** | 全部候选失败 | HTTP=502，`error.message='所有候选均未返回正文'`，`attempts=[('zai','HTTP 400',…),('lc','HTTP 400',…)]`；状态面 `cursor=4, max_attempts=2`；`zai used=0 fail_count=2`、`lc used=1 fail_count=1` | ✅ 如实归因；**失败不计 `used`** |
| **G3** | 候选凭据缺失（`env -u ZAI_API_KEY -u LONGCAT_API_KEY`） | `skipped=[{candidate:'zai',reason:'missing_env:ZAI_API_KEY'},{candidate:'lc',reason:'missing_env:LONGCAT_API_KEY'}]`；两候选 `skip_reason='missing_env:*'`；`warnings` 同步点名 | ✅ 跳过可见、原因不空 |
| **G4** | 端点鉴权边界 | 不带 key → HTTP 401 | ✅ 门面不裸奔 |

> G1 的失败形态本身是 P20 结论的实证：**同一端点内 model 级可用性分裂**——`zai` 候选只映射 `fist-auto-glm`，请求 `fist-auto-lc` 时上游报 Unknown Model。出口因此落到下一候选并出真内容，正是条目七要的语义。

**清理**：两个受控进程已 kill（18657 复测 `000` 不可达），临时库 `temp/t0r143-verify.db` / `temp/t0r143-b.db` 已删除；仓库跟踪面零改动。

---

## 四、任务分配记录

本单按 FIST 分流决策树判定为**轻任务**（只读盘点 + 文档产出，无代码改动需求）⇒ 未派子代理，由执行 agent 直接完成并终审。

| 环节 | 执行者 | 结果 |
|---|---|---|
| 口径真源定位（条目七 / A4 / 工作项四） | codeforce | 完成，见 §二 |
| 出口实现读取与全仓引用核查 | codeforce | 完成，定位 `_laya_rota` 零 import |
| 真 HTTP 复测 G1–G4 | codeforce | 完成，见 §三 |
| 终审 | codeforce | 通过（§五缺口如实登记，未粉饰） |

---

## 五、缺口与风险

| # | 缺口 / 风险 | 证据 | 影响面 | 处置 |
|---|---|---|---|---|
| R1 | **P20 轮转真源零消费**：`scripts/_laya_rota.py`（T0r127 交付）全仓无任何 import 点（`grep -rn _laya_rota` 仅命中自身与其单测） | `scripts/_laya_rota.py:31-33` 自述「内部共享模块、被 `test_laya_rota.py` 导入」；但单测之外零消费者 | 「连续失败进冷却 / `limit` 耗尽 / busy / dead / unhealthy 过滤」这一半 P20 结论**未落到出口选路**；该模块目前只有测试、没有运行时价值 | 建议另立最小改动单（见 §六 M1）。本轮按约束未改 |
| R2 | 出口 `CompletionPool.cooldown_until` 是**死字段**：只初始化（`fist_gateway.py:225`）、无写入点、无读取点 | `grep cooldown_until scripts/fist_gateway.py` 仅命中 :225 初始化与 :246 docstring | 状态面声明了冷却位却不兑现 ⇒ 未来若有人据该字段推断行为会被误导（自述滞后于现状的漂移形状） | 随 M1 一并接线或删字段 |
| R3 | `skip_reason_of()` docstring 把 busy/cooldown 推给「T0r127 落过滤」，但 T0r127 交付的是**纯规则模块**、未接出口 | `scripts/fist_gateway.py:241-252` vs `_laya_rota.py:204-228` | 注释里的指向与真实接线不符（判例「改名不是接线」同族） | 随 M1 收口该注释 |
| R4 | 并发编辑面：`scripts/fist_gateway.py` 工作树 diff `603/6` 行，非本单内容 | `git diff --numstat -- scripts/fist_gateway.py` | 任何整文件提交会带走他方 WIP | M1 若动此文件须按段精确提交（禁止裸 `git add` 目录） |
| R5 | 计划勾选态未更新：`2026-11-25-fist-auto-model.md` 工作项一~八全部仍为 `[ ]`，但 T0r124/125/126/129 已交付 | 计划 :32-76 逐条核 | 进度自述滞后于现状 | 建议由 P20 侧统一回勾，本单不改（避免跨单改计划） |

---

## 六、后续建议（方案 + 预案，不含执行）

### M1（主建议）：把出口选路接到 `_laya_rota.CandidatePool`

- **目标**：让条目七「候选池/轮转结论回填出口」真正闭合——出口选路消费 P20 真源，消除 R1/R2/R3。
- **落点**：`scripts/fist_gateway.py` 的 `CompletionPool._pick_next()` 改为委托 `_laya_rota.CandidatePool.pick()`（importlib 方式已有先例，同文件 :72-73 加载 `pool_contact`）；成功/失败记账改用 `on_success()` / `on_failure()`；`_pick_next` 与状态面的 `cooldown_until` 随之成为活字段。
- **边界**：只动 `scripts/fist_gateway.py` 单文件；不改 `_laya_rota.py`（它是 P20 真源，改了要单独验收）。
- **前置校验**：接入后必须跑 `python scripts/test_laya_rota.py --selftest`（应保持 23 格 + 变异对照全绿）+ 一次 G1/G2 形态的真 HTTP 复测，证明冷却对选路真的生效（把某候选 `fail_count` 打满后必须跳它）。
- **回滚**：单文件 revert 即可（无 schema / 无数据迁移）；`_laya_rota` 是纯内存态、进程重启即归零，回滚零残留。
- **风险**：R4 并发编辑面 ⇒ 提交必须带 `-- <明确路径>`，且提交前先看 `git diff --cached --name-only`。

### M2（可选）：状态面口径收敛

- `describe()` 里 `cooldown_until` 与 `skip_reason` 的语义一旦由 `_laya_rota.admitted()` 统一给出，`skip_reason_of()` 那段「实时判定」应改为读 `state`，避免出现「说跳过却没跳」的两头空（该形状已被 `test_laya_rota.py` V7 格钉过）。

---

## 七、资源消耗

| 项 | 读数 |
|---|---|
| 代码改动 | **0**（本单只读盘点 + 文档产出） |
| 新增文件 | 1（本报告） |
| 受控实例 | 2 个（端口 18657/18658，均已关停） |
| 临时库 | 2 份副本，已删除 |
| 外发请求 | 4 次真实 `/v1/chat/completions`（G1–G4，均为本机→公网上游） |
| 凭据 | 复用既有 env（`ZAI_API_KEY`/`LONGCAT_API_KEY`）+ `.fist-mbt/data/svc-freebuff.apikey`；**未新增、未打印明文** |
| 跑过的判据 | `python scripts/test_laya_rota.py --selftest` → `SELFTEST PASS（真模块 23 格全绿 + 变异对照 4/4 生效）` |

---

## 八、超额内容

- 未做任何代码改动（超出「最小改动」下限，属只读盘点本来面）。
- G4（鉴权边界）不在条目七字面上，但属「门面 api-key」必要复检，故一并实测并留档。
- R2/R3 两处为顺带发现，**不属本单改动范围**，仅登记待后续单认领（避免「顺手改」扩大改动面）。

---

## 九、来源

- 计划：`fist-mbt/plan/active/2026-11-25-global-net-exit.md:36-37`；`fist-mbt/plan/active/2026-11-25-fist-auto-model.md:82-92`
- 实现：`scripts/fist_gateway.py:123-206,209-393`；`scripts/_laya_rota.py:155-296`；`scripts/test_laya_rota.py`
- 关联报告：`reports/2026-11-25-T0r126-candidate-pool-assembly.md`、`reports/2026-11-25-fist-auto-realcompletion-report.md`、`reports/2026-11-25-T0r129-accounting-observability-report.md`
- 实测落盘：本报告 §三（临时产物已按清理要求删除，读数以本节为准）

