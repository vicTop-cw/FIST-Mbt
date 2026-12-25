# T0r785 交付报告 — vendor 链 + fist-auto 上游接线 + 巡检全触发式改造（2026-12-25）

> 任务：T0r785（namespace=fist-mbt，认领者 deveco-inspector）
> 范围：① vendor 链更新（前置已完成）→ 本报告推进 ②③④⑤ 四部分，每部分带验证读数。
> 硬性约束遵守：不拉 atomcode 服务；不连生产库；不 git push（监工代提交）；临时文件落 temp/ 用后清理；仅仓内操作。

---

## ① vendor 链更新（前置，已完成）

`fist-models/scripts/devco_patrol_cron.py` 的 `VENDOR_MAP` 已验证 `deveco→fist-auto→loomy` 链通（本侧不重复改动，仅承接）。

---

## ② fist-auto 上游接线（候选池 → `/v1/models` 暴露免费模型选路名）

**现状复核**：`scripts/fist_gateway.py` 已具备候选池文件加载（`parse_complete_backends_file`）+ 真补全分流（`--complete-model-prefix`），`scripts/fist-auto-candidates.json` 已是 `CompletionPool` 格式（2 候选：`ofm-free` / `ofm-loomy`，上游 `127.0.0.1:18900`，`选路名>上游名` 映射，`env=FIST_OFM_KEY`）。

**本轮改动**：非门面档但配了候选池时，`/v1/models` 也回**模型选路名**（此前非门面档恒回 `agent:<endpoint>` 受理器清单，即「只暴露 20 个 agent 模型」的根因）。新增分支在 `_handle_models` 中，仅列带前缀的规范名，未配候选池的既有实例逐字零回归。

**验证读数**：
- 候选池加载：`backends=2`，`ids=['ofm-free','ofm-loomy']`。
- `/v1/models` 口径选择器：`selectors_total=20`，其中 `fist-auto-` 前缀 10 个：
  `fist-auto-deepseek-v4.1-flash-free / -mimo-v2.6-flash-free / -big-pickle / -iceman-free / -nemotron-3.5-super-vl-free / -loomy-spark-x2.6 / -loomy-deepseek-v4.1-flash-1214 / -loomy-Hy4-Flash / -loomy-GLM-5.3-Flash / -loomy-qwen3.8-flash`
- 上游解析：`resolve_upstream_model(pool, "fist-auto-deepseek-v4.1-flash-free", "fist-auto-")` → `deepseek-v4.1-flash-free`（选路名被子任务正确映射到上游真名）。
- 源码机制锁：断言 `T0r785 ②` 标记与 `mid.startswith(pfx)` 分支在 `fist_gateway.py` 中（防「改回只回 agent 清单」）。

**接线命令（运维重启 svc-freebuff 时带；本侧不拉服务）**：
```
python scripts/fist_gateway.py --service-id svc-freebuff --port 18643 \
  --db .fist-mbt/data/agent-services.db \
  --complete-backend-file scripts/fist-auto-candidates.json \
  --complete-model-prefix fist-auto- \
  --no-join-model-router
```
- **为什么不用门面档（`--key-store-dir`）**：`scripts/fist_auto_keys.py` 已随 T0r161 公网暴露面清除删除，门面档 `facade_auth_ok` 恒 fail-closed（`facade_key_mod is None` ⇒ 401），会让 `/v1/models` 也 401。故走**非门面档 + 候选池前缀**路径，认证沿用既有 svc-freebuff api-key，即可暴露选路名。
- 上游 key 走环境变量 `FIST_OFM_KEY`（不进 argv）。

---

## ③ 巡检全触发式改造（触发为主，定时兜底）

**新增** `scripts/patrol_trigger_daemon.py`：
- 主路径 = 触发哨兵 `temp/patrol_trigger.json`（`fist_gateway._touch_patrol_trigger` 在 submit/verify 成功点写；`gateway_guardian.touch_patrol_trigger` 在重启/挂死/multi-instance 检出点写，同一文件同一形状）**指纹变化即跑一轮巡检**。
- 兜底 = 一个兜底周期（`--fallback-secs`，默认 9000s≈2.5h，与旧 cron 同量级）内无任何新哨兵才按周期跑一次——「非轮询为主，轮询兜底」字面落地。
- 单实例 pidfile；原子状态文件；`--once`（cron/兜底入口）/`--loop`（常驻）/`--selftest`。

**验证读数**：
- `--selftest`：`SELFTEST OK (checks=6)` —— 含 C1 idle / C2 trigger_changed / C3 timer_fallback / **C4 变异对照（把指纹改坏 ⇒ 变化检不出，证明指纹检查承重）** / C5 成功命令 / C6 非零退出归因。
- `--once` 端到端（stub 巡检命令）：首跑 `reason=timer_fallback, ran=true, ok=true, out=round-ok`；二跑 `reason=idle, ran=false`（不重复空转）。
- 触发器链本身（publish→event_log→消费器 daemon；agent 退出→T4→trigger_next_round）由既有 `scripts/event_consumer.py` 承接；`devco_patrol_cron.py` 的 2.5h 定时器降为调用本 daemon `--once` 的兜底入口。

---

## ④ Nodea 组合链建单（一个组合链一轮 × 10 轮，建单委派）

**新增** `scripts/patrol_schedule.json`（单一真源）：`chains[0]` = Nodea 组合链，`rounds=10`，`steps=[寻虫,修复,推进,推进,推进,寻虫,修复,验证,清整,推进]`，`trigger={on_round_complete: trigger_next_round, on_agent_exit: T4, fallback: patrol_trigger_daemon --once}`，`delegate=Nodea 池建单委派；gitCode 由监工代提交`。

**新增** `scripts/publish_patrol_schedule.py`：把编排翻成 `publish` 载荷。默认 dry-run（一个进程/网络都不起）；`--emit` 写仓内文件；`--execute --confirm` 才经 MCP stdio 真发（双闸）。

**验证读数**：
- `--selftest`：`SELFTEST OK (checks=5)` —— C1 nodea/10 轮/9 步顺序、C2 四项目齐全、C3 每条 ns 非空非 default 且 `created_by=human_steward`、C4 载荷数=5、**C5 变异对照（ns 改 default 必被准入断言抓到）**。
- dry-run 载荷：首条即 Nodea 组合链描述（`namespace=nodea`），其后 vsql/rx/sigma/moon-acceptance 四条。
- **委派说明**：实际 Nodea 池建单由指挥官/监工执行（本侧不连生产库、不 push、不代发）。

---

## ⑤ 其它 moonbit 项目触发式巡检（vsql/rx/sigma/moon-acceptance）

`patrol_schedule.json` 的 `projects[]` 四件：`vsql→vsql-mbt` / `rx→rx-mbt` / `sigma→sigma-mbt` / `moon-acceptance→moon-acceptance`，均为触发式（`task_publish|agent_exit`）+ 定时兜底的独立巡检单。由同一 `publish_patrol_schedule.py` 生成载荷、同批委派。

---

## 边界与风险（真实报，不假绿）

1. **既有守卫红（非本轮引入）**：`check_battery_count_doc` 报 `缺面清单：dispatch_task.py event_consumer.py`；`check_scripts_index` 报 `dispatch_task.py` 等 6 件未在 `scripts/README.md` 登记——均为**前几轮新增但未登执行面**的存量缺口，与本轮两份新脚本无关（本轮两份已登记进 `run_guards.py` 与 `scripts/README.md`，`--list` 不再点名它们）。建议单独立单收口，不在本单扩面。
2. **既有测试红（非本轮引入）**：`scripts/test_event_consumer.py` 23 项中 1 项 `test_task_created_calls_task_list` 失败——事件消费器已改为 actus 派发（走断言的选择面已漂移），属存量测试滞后，非本轮改动。
3. **`watchdog` 库未安装**：`event_consumer.py --watch` 不可用；本轮 daemon 用「哨兵文件 mtime 指纹 + 1s 轮询」等价实现，跨平台零依赖。
4. **svc-freebuff 重启需运维执行**：代码已接线，实际 `/v1/models` 需按 ② 命令重启该服务后生效（本侧被禁止拉服务）。
5. **门面档 key 模块缺失**：`fist_auto_keys.py` 已删，故 ② 走非门面档路径；若要恢复门面 key 认证，需独立单重建该模块并登记电池执行面。
6. **上游粮草**：`docs/2026-12-25-ofm-channel-diagnosis.md` 记录 OFM 全渠道推理当前不可用（free limit/凭据失效/模型停用）；候选池接线与选路验证就绪，真实补全待上游恢复。

---

## 变更清单（未提交，交监工）

- 改：`scripts/fist_gateway.py`（非门面档 `/v1/models` 回候选模型选路名，T0r785 ②）
- 改：`scripts/run_guards.py`（登记本轮两份脚本执行面）
- 改：`scripts/README.md`（登记本轮两份脚本 + 两份配置）
- 新：`scripts/patrol_trigger_daemon.py`（③）
- 新：`scripts/publish_patrol_schedule.py`（④⑤）
- 新：`scripts/patrol_schedule.json`（④⑤ 编排真源）
- 既有：`scripts/fist-auto-candidates.json`（② 候选池，本轮验证而非重写）

> temp/ 临时验证脚本已用后删除（`_t0r785_part2_proof.py` / `_stub_patrol.py` / `_ptd_*` 状态文件）。
