# T0r154 回执：四  fist-mbt 深度剥离（本轮只做代码移除） gateway_guardian 自检 2 格红收口

- 任务：T0r154（namespace=autoplan，执行身份 codeforce）
- 红线遵守：**只修 `scripts/gateway_guardian.py` 自检 2/53 格红**（T1-derive-includes-new-registrations / S5-new-port-not-stale），**未做任何 git 提交**；剥离代码（`EXCLUDED_SERVICE_IDS` 等）为前序子任务产物，本轮未触碰生产代码。

## 一、现状面（实测）

### 1. 收口前
`python scripts/gateway_guardian.py --selftest` → **`SELFTEST FAIL: 2/53 格红`**：
- `T1-derive-includes-new-registrations：((18646, 'svc-workbuddy'), (18650, 'svc-xiaoquan'))`
- `S5-new-port-not-stale：新注册端口被误报陈旧 ⇒ 真源推导未生效`

### 2. 根因（同一处：剥离改了真源面，两格锁的还是旧口径）
T0r154 深度剥离把六个 `svc-*`（atomcode/codearts/freebuff/marvis/webai/agent）全部放进
`EXCLUDED_SERVICE_IDS`，注册表推导（`service_ports_from_rows`）与回退（`_fallback_ports`）
两条真源路径都据此过滤 ⇒ 真源从「六既有 + 两新注册 = 8 口」缩到「两新注册 = 2 口」（18646/18650）。
两格自检是**剥离前**写的（判例-29 同族：机制变了、锁没重指）：
- **T1** 期望 `== [18640, 18641, 18643, 18644, 18645, 18646, 18649, 18650]`（8 口），剥离后推导只回 2 口 ⇒ 不等，红。
- **S5** 用同一推导出的 `_known`（现仅 `[18646, 18650]`），但 `inv_procs` 里还留着 `cmd_marvis`（18644）；
  18644 已出真源 ⇒ 被 `stale_inventory` 判陈旧 ⇒ `["ports"] != {}`，红。

## 二、修复（仅两处测试格，零生产代码改动）

| 格 | 改动 | 锁住的新口径 |
|---|---|---|
| T1 | 期望 `[8 口]` → `[18646, 18650]` | 新注册进真源 + 剥离项不出真源（T2 另锁非 running / 解析不出端口） |
| S5 | `stale_inventory(inv_procs, …)` → `stale_inventory(_s5_procs, …)`；`_s5_procs` 只留 workbuddy(18646)+xiaoquan(18650)，去掉 `cmd_marvis` | 「新端口 18646/18650 不进陈旧盘点」这一验收面；marvis 剥离后本就该被点名（S1 仍验它在未过滤默认 `SERVICE_PORTS` 下不算陈旧） |

## 三、验收对照（实测读数）

- **收口后**：`python scripts/gateway_guardian.py --selftest` → **`SELFTEST OK: 53 格`**
  （反解：B×2 / C×7 / G×2 / L×12 / M×10 / N×3 / R×8 / S×5 / T×4）。
- **锁仍带牙（变异对照，非放水）**：
  - 把排除机制改坏（`service_ports_from_rows` 返回全部 8 口）⇒ T1 期望 `[18646, 18650]` 不等 ⇒ **必红**。
  - 把推导改坏（返回空）⇒ S5 的 `_known` 为空 ⇒ workbuddy/xiaoquan 两新端口全被报陈旧
    `{18646: [svc-workbuddy], 18650: [svc-xiaoquan]}` ⇒ **必红**。

## 四、缺口与风险

1. **未提交 git（红线）**：两处测试格改动现只在工作树，需后续提交面收口（`moon fmt` / 全仓门禁，见 AGENTS.md 提交纪律）。
2. **S1 依赖未过滤默认面**：selftest 不调 `refresh_service_ports()`，`SERVICE_PORTS` 停留在**未过滤**的
   `FALLBACK_SERVICE_PORTS`（6 口），故 S1 里 marvis(18644)「不算陈旧」成立；若将来 selftest 也刷新真源面
   （或 `SERVICE_PORTS` 初值改过滤面），S1 需重指。本轮不扩大改动面，仅记录。
3. **剥离生产路径未在本轮复核**：`check_once` / `write_status` 里 `refresh_service_ports()` 的接线属前序
   子任务产物，不在「只修 2 格」范围内，本轮未动、未验其运行时行为。

## 五、产出物路径

- 代码：`scripts/gateway_guardian.py`（仅 T1 格、S5 格两处测试格 + 注释；生产代码零改动）。
- 本报告：`reports/2026-11-26-T0r154-gateway-guardian-selftest-report.md`
- 日志追加：`memory/2026-11-26.md`（15:03 T0r154 收口节）。
- 依据：`fist-mbt/plan/active/2026-11-26-fist-models-dispatch.md` 工作项四、任务卡红线。
