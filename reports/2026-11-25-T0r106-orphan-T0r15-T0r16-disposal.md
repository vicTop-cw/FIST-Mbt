# T0r106 · 孤儿任务处置建议：T0r15/T0r16 重复任务

- 执行身份：marvis（接力棒协议 · 自提交 T0r106 / ns=autoplan）
- 日期：2026-11-25
- 性质：只读盘点（唯一写入面 = 本报告）

## 一、结论（建议）

**关闭其一、保留其一，把保留项改名去重后继续挂池。** 具体三步：

1. **归档 T0r16**（后创建的那条，2026-11-22T07:46:58Z）——状态迁 `已归档/已取消`，理由记「与 T0r15 重复」。
2. **保留 T0r15**（2026-11-22T07:45:43Z，先到者），但其描述同时指向 watch 缺陷修复与"双目录探针 A/B"验收——建议在描述后追加一行防漂移锚：
   `（与 T0r16 重复，T0r16 已归档；本条为唯一有效任务）`。
3. **领取前先验前置**：该任务是 EP-03 watcher 修复族（多根 watch 合并、subscribe_watch 支持多根）。据既往实测（reports/2026-11-21-wakeup-r27-report.md 四层死链定案），事件投递面在订阅链更前层仍有疑点——领取者须先复构建当前源码再跑双目录探针 A/B，勿据旧产物判收。

## 二、重复证据（可核对）

| 核对点 | T0r15 | T0r16 |
|---|---|---|
| 状态 | 待领取（无人 assignee） | 待领取（无人 assignee） |
| ns / priority / importance | autoplan / 中 / 中 | autoplan / 中 / 中 |
| depth / split_n / level | 3 / 3 / 6 | 3 / 3 / 6 |
| depends_on / omega_required | 无 / 0 | 无 / 0 |
| created_by | human_steward | human_steward |
| created_at | 2026-11-22T07:45:43Z | 2026-11-22T07:46:58Z（**相差 75 秒**） |
| description | 缺陷修复（方案 B）：多根 watch 合并——规则文件目录并入主监控，subscribe_watch 支持多根；双目录探针 A/B 事件均到达 | **逐字相同** |
| updated_at | 与 created_at 相同（创建后零活动） | 与 created_at 相同（创建后零活动） |

数据源：`.fist-mbt/data/autoplan.db` 的 `tasks` 表（id 精确查 T0r15/T0r16）；`task_events` 两号均无事件行，佐证创建后零活动。`autoplan-plans.json` / `autoplan-manifest.jsonl` / `autoplan-feedback.jsonl` 中两号均无出处记录——即它们不是任何计划展开的正式产物，是 human_steward 直发时 75 秒内重复提交的孤儿。

## 三、孤儿成因分析

- 同一描述连续发两次（75 秒窗口），无幂等键（`idempotency_keys='[]'`）拦截。
- 二者 `parent_id` 为空、无 depends_on，脱离任何轮次上下文 ⇒ 无人领取也无自动化会回收。

## 四、缺口与风险

- 归档动作本身是写操作，本任务为只读盘点，未执行；执行者按第一节三步操作即可。
- 若 T0r15 已在某处被口头认领（池外），关闭 T0r16 前应先向该执行者确认。

## 五、建议入档位置

- `memory/bugs.md` 无需新条目（非缺陷，是重复发布操作面）；若入档，建议记入当日日志 `memory/2026-11-25.md`，作为「发布无幂等键可重复」的又一实例。
