# T0r119 扩面狩猎 · engine_rsv.mbt challenge-nonce-verdict 链

- 轮次：四模式流水线自我迭代 · Round（T0r119「扩面狩猎一轮」，P19 缺口 4）
- 执行：codearts · 2026-11-25
- 红线遵守：只读 src；未改 src / `.git` / `moon.mod`；未跑 `gen_plugins.py`
- 取证面：JS 产物 + 隔离库（`FIST_DB_PATH` → `.fist-mbt/tmp/hunt_r119_probe/*.db`）
- **结论：本缺口未产出新缺陷（负结论，如实登记）。** 4 条候选经代码 + 实证双重排除，逐条记于 §2 以免下一轮重跑同一批。

---

## 1. 覆盖范围（本轮实际读完的链）

`src/engine/engine_rsv.mbt` L60-839 全链，含：

| 函数 | 行 | 本轮判定 |
|---|---|---|
| `issue_challenge_nonce` | L75 | 纯函数 `agent+counter`；调用方给 counter 即可预计算 ⇒ 生产面必须走 `_auto`（已由描述写明） |
| `verify_challenge_sig` | L92 | fail-closed，长度检查先于密码学 ⇒ OK |
| `judged_role_with_challenge` | L137 | 三态；**不消费** nonce（供回执预取用，设计正确，见 server 注释 L2993-3007 对「预取吃掉 nonce」实测 bug 的记录） |
| `judged_role_gated` | L183 | off/soft/strict 三档分支；off 下「有钥匙不传 ⇒ 降权」仍在（与 BUG-470 定义一致） |
| `strict_challenge_denial` | L284 | 单一真源，4 处接线（rsv_set/rsv_try_set/locks_try_acquire/claim） |
| `s3_pending_nonces` | L356 | 进程内 Map，**有意双写**（L340-355 注释已把理由与失效形态写清） |
| `s3_issue_challenge` / `_auto` | L381/L425 | 落库 + 进程内双写；签发时按 `cleanup_cutoff` 顺带清理 |
| `s3_consume_nonce`（模块级 L570 / 引擎级 L446） | — | 原子移除；引擎级「先 store 后内存」 |
| `judged_role_with_nonce` | L606 | 验签通过才消费；重放 ⇒ `challenge_replayed`（**不降级成 unauthenticated**，文案自解释） |
| `declared_pubkey_for` | L646 | 走 sqlite_store |
| `rsv_set` | L671 | **仍用 `judged_role_gated`**，工具面无 challenge 参数面 |
| `rsv_try_set` | L795 | `judged_role_with_nonce`（BUG-477 修复面） |

另核对存储面 `src/store/store_challenge.mbt`：`challenge_issue` / `challenge_consume`（原子一次性，两后端同语义）/ `challenge_cleanup`（激进）/ `challenge_cleanup_conservative`（保守，默认推荐，保留审计证据）/ `challenge_total_count`（可观测表长）。

`src/engine/auth_mode.mbt` 全文：三档语义、非法值回退 `Soft`、唯一 env 读取点 + 进程级缓存、启动 warning 的「生效范围有界」披露。

## 2. 候选排除清单（逐条给出否决依据）

### 2.1 `s3_pending_nonces` 只增不减 ⇒ 无清理面？
**否决。** 该表的语义是「**已签发且未消费**」（L342）：`s3_consume_nonce`（L570-593）消费即 `arr.remove(found)`，表随消费收缩；未消费的票由落库侧 `challenge_cleanup_conservative(cutoff)` 约束（签发时触发，`issued_at < cutoff` 的行删除）。代码注释 L349-355 已明确写出「删掉进程内侧 = 把低估翻成高估」与「跨进程不可见」这条已知边界。**不构成缺陷，属已登记的设计取舍。**

### 2.2 多实例部署：A 签发的票 B 消费不掉？
**否决（已登记）。** L354-355 与 L364-366 已逐字写明「进程内 ⇒ 重启即丢、跨进程不可见；每个实例只认自己发过的 ⇒ 跨实例不会误放行」。安全方向上不会误放行，只是可用性受限，且已在缺口自述中。

### 2.3 `rsv_set` 不用 nonce ⇒ 挑战链存在旁路？
**否决。** `rsv_set` 工具面本就**没有** `challenge`/`challenge_sig` 参数（`reserve_scope` 的两道门是 `rsv_set` / `rsv_try_set`），且 strict 档硬拒已接在 `rsv_set` 上（L284 单一真源 + 4 处接线）。这不是旁路，是**该工具不接受挑战**，与 BUG-470/476 的口径一致（描述里亦未宣称 `rsv_set` 走认证）。若将来要统一，属功能增强而非缺陷。

### 2.4 「进程内表 ⇒ 票被 cleanup 删掉后仍可用」？
**否决。** 两条消费路径读的是**不同的表**：门径路（claim / rsv_try_set / locks_try_acquire）只认进程内 `s3_pending_nonces`；引擎级 `s3_consume_nonce` 先 store 后内存。cleanup 只删 store 侧，因此**不会**让门径路的票失效（反之 store 侧删了也不影响已登记内存面）。语义自洽，无双写漂移。

### 2.5 case D（父任务暂停态归并）探针假象
首轮想造「父处已暂停」形态以扩大 HUNT-119-A 的触发面：实测 `pause` **被拒**——
根因是**该格脚本顺序**：`pause` 之前已经过 `claim`+`plan`，而探针传入的 `by`/身份组合使该步落在了状态门之外（错误经 `[pause] is_error=True` 可见）。
⇒ 该形态未跑成，归并分支的回落行为与 HUNT-119-A **同根**（同一行 `Err(_) => parent`），不另立条目；
若下一轮要补「已暂停 / 已打回 / 已归档」三态矩阵，需在 pause 成功后立即 verify 叶子，不要插入额外状态操作。

## 3. 结论与建议

- 本缺口（engine_rsv 链）**无新缺陷可入账**；建议 P19 把该缺口标为「已扫 · 负结论」，避免后续轮次重复投入。
- 唯一值得记录的**观察**（非缺陷）：`rsv_set` 与 `rsv_try_set` 在认证面上不对称（后者接 challenge，前者不接）。若 commander 认为 `reserve_scope` 的两道门应等价，可作单独提案评估，但**不在本轮入账**。
- 关联既有闭环（排重用，勿重报）：BUG-477（`rsv_try_set`/`locks_try_acquire` 改带 nonce 消费）、BUG-478（七工具 namespace 路由）、BUG-470/476（auth_mode 三档 + strict 硬拒）、BUG-466（nonce 落库 + 取票窗口）。

## 4. 复现/验证命令

```bash
cd E:/IDEProjects/AI/FIST-Mbt
# 白盒既有锁（确认上述链条当前为绿）
python scripts/moon_test_env.py --target js src/engine
python scripts/moon_test_env.py --target js src/store
```

（本轮未改任何 src，故不产生新的运行读数；上列命令用于证明所读链路在**当前工作树**仍是绿的。）
