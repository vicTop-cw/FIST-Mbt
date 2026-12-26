# T0r96 门禁：`--selftest` 全绿 + `--status` 盘点表新增「实例数 / 陈旧端口」两列

## 结果摘要

`scripts/gateway_guardian.py` 的 `--status` 现在给出两块地面真相：

| 块 | 输出 | 本轮实测 |
|---|---|---|
| 真源六行 | `[ROW] <port> <sid> <verdict> pid=<pid> 实例=<n> reg=<…>` | 6/6 ALIVE，每端口 `实例=1`、`reg=ok` |
| 陈旧端口块 | `[STALE] <port> <sid>`（另起一块，逐行点名） | `18646 svc-workbuddy`、`18650 svc-xiaoquan` |

自检读数：**44 格 → 48 格，rc=0**（`SELFTEST OK: 48 格（反解：B×2 / C×7 / G×2 / L×12 / M×10 / N×3 / R×8 / S×4）`）。

「实例数」沿用 T0r92 接进 `check_once` 的 `listen_pids()` 计数口径（不在本轮重造）；
「陈旧端口」接线随 T0r94 入库（`stale_inventory()` 复用 `find_orphan_gateway_ports`）。
**本轮真实增量 = S 族 4 格自检（含 1 格变异对照）**，钉住上面那条接线本身。

## 证据

1. **改动面（本轮）**：仅 `scripts/gateway_guardian.py`，未提交差异 **30 行**（`git diff` 全文即 S 族），
   HEAD 版本 `4e220636e`、工作树版本 `56a12e466`。零新函数、零行为改动 —— 纯自检补格。
2. **实跑 `--status`**（rc=0）：

   ```
   [ROW] 18640  svc-atomcode   ALIVE  pid=10324    实例=1   reg=ok
   [ROW] 18641  svc-codearts   ALIVE  pid=9144     实例=1   reg=ok
   [ROW] 18643  svc-freebuff   ALIVE  pid=48764    实例=1   reg=ok
   [ROW] 18644  svc-marvis     ALIVE  pid=33436    实例=1   reg=ok
   [ROW] 18645  svc-webai      ALIVE  pid=41860    实例=1   reg=ok
   [ROW] 18649  svc-agent      ALIVE  pid=11972    实例=1   reg=ok
   [SUM] 6/6 活体
   [STALE] 18646  svc-workbuddy
   [STALE] 18650  svc-xiaoquan
   ```

3. **独立复核（不复用被测函数）**：另写一段 psutil 全表扫描，自己解析命令行与 `--port`，
   得 `gateway-cmd ports = {18640:[10324], 18641:[9144], 18643:[48764], 18644:[33436],
   18645:[41860], 18646:[50588], 18649:[11972], 18650:[19596]}`，陈旧集 `{18646, 18650}`
   ⇒ 与 `--status` 逐项相同（含 pid 与端口归属）。
4. **`--selftest` 48 格 rc=0**；S 族四格：
   - `S1-stale-inventory-shape`：合成进程表（含 18646/18650 与真源 marvis）⇒ 精确回 `{ports:{18646:[svc-workbuddy],18650:[svc-xiaoquan]}}`；
   - `S2-stale-truth-clean`：只有真源进程 ⇒ 空表（不误报）；
   - `S3-stale-explicit-known-ports`：显式 `known_ports=[18642]` ⇒ 该端口不算陈旧（参数真生效）；
   - `S4-sid-parse-mutation-red`（变异对照）：把真实常量 `SERVICE_ID_FLAG` 改成 `--sid_typo_mutated`
     ⇒ `parse_service_id` 必须回 `""`，复原后必须回 `svc-workbuddy`（改注释不算，判例-30）。
5. **退出码契约未变**：`_status_only()` 仍 `all(r[2]=="ALIVE")`，陈旧端口走独立 `[STALE]` 块、
   **不进 rows、不计入「活体 N/M」、不翻 rc** —— 否则 18646/18650 会让每次盘点恒红。

## 分析

- **为什么不另写一份「什么算陈旧」**：同文件 P13 判据二 `find_orphan_gateway_ports` 已有 L5/L6/L7 三格锁。
  作业中途我一度加了 `gateway_instances()`（自己解析 `--service-id`/`--port`），核对后与既有原语
  属同一规则的重复实现 ⇒ **删除**，改为在既有 `is_gateway_cmdline` / `parse_gateway_port` 上接线
  （判例：同一规则多份实现必漂移）。最终落在 T0r94 已入库的 `stale_inventory` 形状上。
- **为什么陈旧端口独立成块而不是并进 6 行**：它们不是 `SERVICE_PORTS` 成员，没有 sid/verdict/pid 语义；
  塞进去会把非真源服务计入分母并污染退出码。只读点名、零副作用，符合本任务「只读盘点」边界。
- **为什么 S 族是必需的**：L 族钉的是判据二这个**机制**，S 族钉的是它到 `write_status` 的**接线**
  （判例-29：机制格 ≠ 实现路径格）——拆掉那一行 `emit("STALE", …)`，L 族照样全绿。

## 缺口与风险

1. **陈旧端口只点名、不处置**：`18646` / `18650` 仍在监听且无人清理（对应计划工作项 6，
   含杀进程＝不可逆，需白名单闸门 + 人工确认，本轮明确不做）。
2. **登记面未补**：`scripts/README.md` 无 `gateway_guardian.py` 条目、`run_guards.py` 无对应 `case()`
   ⇒ `check_battery_count_doc` 有缺面风险。这属于他方并发 WIP 面（`run_guards.py` / `README.md` 均在改），
   本轮按最小改动不动，列入遗留。
3. **并发面**：执行期间该文件被多路 agent 并行编辑（792 → 1320 行），哈希多次变化；
   本轮收尾时 `git diff` 仅含自身 30 行，提交可安全按路径隔离。
4. **`MULTI_INSTANCE_THRESHOLD`(L465) 与 `MULTI_INSTANCE_MIN`(L497) 双常量并存**（同为阈值 2），
   非本任务范围，未顺手改。

## 后续建议

- 若要闭环陈旧端口：给 `--status` 加一个「只读清单导出」（JSON），供人工闸门外置消费；清理动作留在 `--prune-orphan` 类显式入口。
- 登记面补齐应与 `run_guards.py` 电池同批（判例-5：往 `scripts/` 加 `.py` 必须同批给执行面）。

## 来源

- 计划单：`fist-mbt/plan/active/2026-11-25-svc-registry-liveness.md`（工作项 5）
- 任务包：`.Fist-Mbt/data/autoplan-plans.json` 第 724 行 `"task_id":"T0r96"`
- 实现：`scripts/gateway_guardian.py`（`stale_inventory` L493、`parse_service_id` L482、
  `write_status` 接线 L963 / L1000-1002、S 族自检 L1233-1261）
- 命令：`python scripts/gateway_guardian.py --selftest`（rc=0，48 格）、`--status`（rc=0，6/6 + STALE×2）
- 关联报告：`reports/2026-11-25-T0r95-guardian-selftest-cells-report.md`（P13 三判据）、
  `reports/2026-11-25-T0r94-svc-registry-reality-check-report.md`（陈旧端口接线 + 两列）
