# T0r103 · 守护器端口真源改造（SERVICE_PORTS → 注册表现实推导）

- **执行身份**：atomcode
- **日期**：2026-11-25
- **计划真源**：`fist-mbt/plan/active/2026-11-25-liveness-and-count-drifts.md` 工作项 1（L41-45）
- **改动面**：`scripts/gateway_guardian.py`（单文件，最小改动）

## 结果摘要

`scripts/gateway_guardian.py` 的端口真源由「手写常量表」改为**注册表 `agent_service` 现实推导**
（`status='running'` 且 `session_listen_addr` 可解析出端口），原六服务表降级为
**回退/别名常量**（仅当库读不到或推导为空时沿用）；显式排除机制以
`EXCLUDED_SERVICE_IDS` 保留（当前为空）。新注册服务从此不必改代码。

**验收（计划原文两条件）全部达成**：
- `--status` 对当前 8 个服务给出 **8/8 活体**，**不再出现** `[STALE] 18646` / `[STALE] 18650`；
- `--selftest` 全绿（53 格，反解 B×2 / C×7 / G×2 / L×12 / M×10 / N×3 / R×8 / S×5 / T×4），
  新增 T 族 4 格 + S5 验收格，合成夹具覆盖「新注册端口不误报」。

## 证据

```
$ python scripts/gateway_guardian.py --selftest
SELFTEST OK: 53 格（反解：B×2 / C×7 / G×2 / L×12 / M×10 / N×3 / R×8 / S×5 / T×4）  rc=0

$ python scripts/gateway_guardian.py --status
[ROW] 18640 svc-atomcode ALIVE ... [ROW] 18646 svc-workbuddy ALIVE ...
[ROW] 18649 svc-agent ALIVE ... [ROW] 18650 svc-xiaoquan ALIVE ...
[SUM] 8/8 活体        rc=0（零 STALE 行）

$ python -m py_compile scripts/gateway_guardian.py ⇒ COMPILE OK
```

### 新增/改动的面（均在同一文件内）

| 面 | 内容 |
|---|---|
| `service_ports_from_rows()` | 纯函数：注册表行 → ((port, sid),...)；滤掉非 running / 无 addr / 解析不出端口者 |
| `derive_service_ports()` | 读 `agent_service` 表推导；读不到库 → `FALLBACK_SERVICE_PORTS`（不猜、不空手） |
| `refresh_service_ports()` | `check_once` / `write_status` / `--force-restart` 入口每轮刷新（长跑守护器也能捡到新注册） |
| `EXCLUDED_SERVICE_IDS` | 显式排除机制（当前空，机制保留；T3/T4 变异对照钉它真在链上） |
| 自检 T1-T4 | 推导含新注册 / 滤非法行 / 排除生效 / 排除变异对照 |
| 自检 S5 | **验收格**：新注册端口 18646/18650 进真源后 `stale_inventory` 不再报陈旧 |
| 自检 C5 | �钉回退常量表仍为六端口（真源本身改为推导，不再断言常量即全量） |

## 缺口与风险

1. **语义变化**：推导真源里的服务若端口掉线，`--once` 巡检会对它走既有 spawn 拉起链
   （与六服务同语义）——这是计划「真源 = 应有活体」的期望行为，但意味着守护器现在
   会为 running 注册但端口掉线的新服务拉起网关（需 apikey 文件齐备，与六服务同契约）。
2. `svc-autoclaw` 注册但 `status='registered'`（非 running）→ 不进真源，符合设计；
   若其将来转 running，守护器即自动接管。
3. 本轮未跑 `check_once` 全量巡检（会真实 spawn）；`--status` 只读盘点 + 自检为验收面。
4. 文件未提交（工作树含他方大量 WIP，遵守提交纪律不在本任务混提交）。

## 后续建议

- 计划单 `2026-11-25-liveness-and-count-drifts.md` 工作项 1 可勾除；工作项 2（butler_patrol
  覆盖对齐）可直接复用本文件的 `derive_service_ports`（兄弟改动建议同款推导）。
- 提交建议单独走 `scripts/commit_scoped.sh`（该文件含他方并行 WIP 风险低，单文件提交）。

## 来源

- 计划真源：`fist-mbt/plan/active/2026-11-25-liveness-and-count-drifts.md` L29-31、L41-45
- 代码面：`scripts/gateway_guardian.py`（真源推导段 L78 起、check_once/write_status 刷新点、自检 T/S5 族）
- 前序实证：`reports/2026-11-25-T0r96-guardian-status-columns-report.md`（STALE 误报的原始证据）
- 实测命令与读数：见本报告 §证据
