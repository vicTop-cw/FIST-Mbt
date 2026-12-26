# T0r144 交付报告 · 八：回滚与关停

- **执行身份**：codeforce
- **任务口径真源**：`fist-mbt/plan/active/2026-11-25-global-net-exit.md` 第 38-39 行「八：回滚与关停」
- **完成时间**：2026-11-25 21:40（本机）
- **结论**：**FIXED —— 一键 down 已实现并在真台账面端到端验通；down 后外网 6/6 不可达、本机 9 个服务端口全部存活。**

---

## 一、产出物清单（路径即答案）

| 产出 | 路径 | 性质 |
|---|---|---|
| **一键 down + 验收门** | `scripts/check_global_exit_down.py` | 新增（本次），581 行 |
| 关停前全量快照（可回滚） | `.fist-mbt/data/down-backup-20261125-212518/` | 台账 + 15 份日志 + tasklist |
| 归档日志（证据面） | `.fist-mbt/data/tunnel-logs/archived-down-20261125-212534/` | down 自动归档 |
| 第二轮归档 | `.fist-mbt/data/tunnel-logs/archived-down-20261125-213537/` | 重复性验证那轮 |
| 本报告 | `reports/2026-11-25-T0r144-rollback-shutdown-report.md` | 交付记录 |

**回滚办法（写明可复现）**：把 `down-backup-20261125-212518/tunnels-restorable.json`
复制回 `.fist-mbt/data/tunnels.json`，再跑 `python scripts/global_tunnel.py up`。
本报告的 down 动作**未销毁任何证据**：URL / pid / 日志 / 凭据全部留存。

---

## 二、目标达成情况（对照条目八原文）

条目八要求：「提供一键 down（杀进程 + 清台账 + 关映射），并确认 down 之后外网立即不可达、
本机服务不受影响。产出物：down 验证记录。」

| 要求 | 达成 | 证据 |
|---|---|---|
| 一键 down | ✅ | `python scripts/check_global_exit_down.py --verify` 一条命令 |
| 杀进程 | ✅ | `[CHECK] 杀进程 6 条`（真台账面）/ `5 条`（复测面） |
| 清台账 | ✅ | `.fist-mbt/data/tunnels.json` 关停后不存在 |
| 关映射 | ✅ | edge ESTABLISHED 残留 0 条 + 本账隧道进程残留 0 个 |
| down 后外网立即不可达 | ✅ | 6/6 URL 由 HTTP 200 → **HTTP 530 / ERR**（同一代理同一 `/health` 路径） |
| 本机服务不受影响 | ✅ | 9 个服务端口 down 前后均 LISTEN-OK |
| down 验证记录 | ✅ | 本报告 §三 |

---

## 三、down 验证记录（实测读数）

### 3.1 BEFORE（关停前）

`python scripts/global_tunnel.py status` → **6/6 `[ALIVE]`**；逐 URL 直探（经本机代理
`127.0.0.1:7897`，路径 `/health`）：

| 端口 | 外网 | URL |
|---|---|---|
| 18640 | **200** | https://ministry-textbooks-drive-bangkok.trycloudflare.com |
| 18641 | **200** | https://tion-kings-literary-plain.trycloudflare.com |
| 18643 | **200** | https://strings-has-fascinating-cosmetic.trycloudflare.com |
| 18644 | **200** | https://participants-part-attachments-negotiations.trycloudflare.com |
| 18645 | **200** | https://puzzles-notes-ste-romance.trycloudflare.com |
| 18649 | **200** | https://probe-indexed-functional-employ.trycloudflare.com |

### 3.2 AFTER（关停后）

| 端口 | 外网 | 备注 |
|---|---|---|
| 18640 | **ERR / 530** | 隧道已拆 |
| 18641 | **530** | Cloudflare 侧无注册 |
| 18643 | **530** | 同上 |
| 18644 | **530** | 同上 |
| 18645 | **530** | 同上 |
| 18649 | **530** | 同上 |

**不可达 = 6 / 6**，与 before 的 6/6 可达构成干净对照（同一探针、同一代理、同一时刻窗口）。

### 3.3 本机服务存活（down 后）

`derive_service_ports(agent-services.db)` 真源 9 个端口逐一 TCP 直连：

```
18640 svc-atomcode   LISTEN-OK      18645 svc-webai    LISTEN-OK
18641 svc-codearts   LISTEN-OK      18646 svc-workbuddy LISTEN-OK
18643 svc-freebuff   LISTEN-OK      18647 svc-autoclaw LISTEN-OK
18644 svc-marvis     LISTEN-OK      18649 svc-codeforce LISTEN-OK
                                       18650 svc-xiaoquan LISTEN-OK
```

验收门同读：`PASS 关停成立（verdict=PASS，服务端口全部存活）` rc=0。

### 3.4 幂等与重复性

- **幂等重跑**：台账删除后再跑 `--verify` → `LIVE_NONE 无本台账隧道活体` + PASS，rc=0。
- **down→up→down**：重起一轮（5 条落地，18641 被 Cloudflare HTTP 429 限速）后再次 down
  → `[CHECK] 杀进程 5 条 / 本账残留 0` + PASS，且 6 条 URL 复测 **不可达 6/6**。
  ⇒ 「一键 down」不是一次性脚本，重复执行同样成立。

### 3.5 沙箱端到端（机制独立性证明）

在合成台账 + 自建靶进程上跑 `--verify --ledger <tmp> --images python.exe`：
`[sandbox] kill pid=13008 detail=rc=0 port_after=closed` + 台账删除 + 9 端口未受影响 + rc=0。
沙箱口径另有 `[SCOPE]` 显式登记不属本台账的进程数，避免把别人工程算成本命令的失败。

---

## 四、设计与边界（为什么这么做）

1. **真台账面的杀进程/清台账委托给 canonical 关停器** `python scripts/global_tunnel.py down`，
   本尺**不复制第二份 kill 逻辑**（判例「同一规则多份实现」）；只有 `--ledger` 沙箱面才走自己的 kill，
   为的是让机制可被独立证明而不依赖真台账。
2. **「关映射」判据不用 `0.0.0.0` 绑定**：那是本机服务的正常绑定形态（实测 6 处），
   用它会造出假红（第一版已踩）。改用 **edge ESTABLISHED(7800/7844) + 本账隧道进程**。
3. **归属口径是判定的核心**：只有**本台账点名的 pid** 残留才算「没关掉」。
   实测 pid=42536 是另一条工作线的诊断进程
   （`--credentials-file .../Temp/credtest.json --url http://127.0.0.1:18699`），
   把它算成本命令的失败既假红、又会诱导下一个人去杀别人的进程 ⇒ 只进 `[NOTE]`，不动手。
   **这是本次修掉的一个真实缺陷**：首跑真台账时它一度让判据 FAIL，而那 FAIL 是误报。
4. **不做的事**：不碰非本台账进程、不按端口猜 pid、不动 8 个服务端口、
   不替他人在建工作线拆东西（只关自己账上的）。

---

## 五、遗留风险与缺口（如实登记）

| # | 缺口 | 影响 | 处置建议 |
|---|---|---|---|
| R1 | 另一条工作线的 `cloudflared.exe`（pid 42536，指向 18699）未关 | 本机仍有 1 个隧道进程，但它**不在 P21 台账**内，可能是 B2「frp 待命/诊断」面 | 由该工作线自行收口；本尺只 NOTE |
| R2 | `global_tunnel.py up` 单轮遇到 Cloudflare HTTP 429（18641） | 重起需多轮等待（120s/轮），不是稳定的一键 up | 属工作项「五：api-key/连通」，本尺不负责 up |
| R3 | 电池登记锚点（`rulers/battery`）现读 174/130，与 `scripts/README.md` 自述未逐一对齐；`check_battery_count_doc` 的 FATAL 点名为 `pack_exe_to_md.py`、`blackbox/e2e_web_agent_p1.py`（**均为他方 WIP，非本次引入**） | 提交时可能撞门禁 | 见 §六 提交说明 |
| R4 | `scripts/README.md` 中尚无 `check_global_exit_down.py` 的独立索引条目（第 727 行只在他人段落里被顺带提及一次） | `check_scripts_index` 未点名我，但词界登记缺失 | 补一行词界条目 |
| R5 | 本脚本仅覆盖「关」，不覆盖 api-key（条目「五」）与白名单（并发线的 `check_net_exit_allowlist.py`） | 范围外 | 已在 §四 声明边界，不重复实现 |

---

## 六、提交说明

- 未提交（任务约束「只读盘点/最小改动」+ 并发工作树含大量他方 WIP，提交需逐文件 `--` 纪律）。
- 若需入库，按 R183 两笔走：① 脚本 + README 词界条目；② 单独一笔改 `BATTERY-REGISTRATION` 锚点。
- 新脚本已自检通过：`--selftest` 14 格绿（含 C2 变异对照）、未知旗标 rc=4、
  `check_arg_face_strict` PASS、`check_selftest_hermetic` 未记我（rc=0）。

---

## 七、来源

- 计划：`fist-mbt/plan/active/2026-11-25-global-net-exit.md`
- 台账：`.fist-mbt/data/tunnels.json`（已按 down 删除，副本见备份目录）
- 判据源码：`scripts/check_global_exit_down.py`
- 真源关停器：`scripts/global_tunnel.py`（`cmd_up`/`cmd_down`）
- 服务端口真源：`scripts/gateway_guardian.py::derive_service_ports`
