# P13 服务注册表活体口径修正：进程死即停、多实例检出、陈旧端口清理

## 背景（2026-11-25 重启五服务后复验证据）

六端口复验虽全活，但注册表/进程面暴露三处口径缺陷：

1. **注册表谎报存活**：`agent_service.status='running'` 与实际进程脱钩。
   - svc-atomcode `session_pid=43200`，而 18640 真实活体 pid=26296（`/health` 报 26296）。
   - svc-marvis 注册表 `listen_addr=127.0.0.1:18642`、pid=47364 —— 那是**陈旧端口**实例；
     矩阵真源端口 18644 上是另一个活体 pid=35616。心跳线程来自哪个实例就覆盖哪份记录，
     注册表会被「非矩阵端口的陈旧实例」劫持。
2. **同服务多实例叠加**：`SO_REUSEADDR` 下同端口允许多进程 LISTEN。实测
   18641 上 7 个 svc-codearts、18643 上 4 个 svc-freebuff、18642 上 2 个 svc-marvis。
   守护器 `port_open()` 只看「有人听」便不再 spawn，从不检出「已经多个」。
3. **exec 派发依据失真**：`scripts/autoplan.py` 轮转池读 `status='running'`
   + `/health` 归一化探活。/health 探活能挡住死进程（这一层是对的），
   但 `session_pid` / `session_listen_addr` 不可信时，排障与记账失去依据。

## 设计要点

- **活体以进程为准**：`status='running'` 必须与该 pid 存在且为对应网关进程一致；
  不一致即视为非活体。判据复用守护器既有 psutil 口径（`_cmdline_via_psutil`）。
- **多实例检出**：守护器每轮统计每端口 LISTEN pid 数；>1 即告警 + 写哨兵，
  **不自动杀**（杀进程是不可逆动作，走白名单 + 显式确认）。
- **不改既有定案**：`fist_gateway.py` 心跳 TTL=300s「仅标记异常不终止」（§3.1）不动；
  守护器红线 1「自动路径不杀不认识的人」不放松。

## 工作项

- [ ] 守护器多实例检出：每轮统计每端口 LISTEN 进程数（复用 psutil.net_connections），
      ==0 维持现有拉起链；==1 保持现状；>=2 输出告警行并写 patrol_trigger
      （event=guardian_multi_instance），但不自动杀
- [ ] 守护器陈旧端口扫描：扫全盘命令行含 `fist_gateway.py --service-id <sid>` 的进程，
      其端口不在 SERVICE_PORTS 真源内者 ⇒ 告警（event=guardian_orphan_port）；
      清理仅经新 `--prune-orphan <port> --yes` 显式确认（对齐 --force-restart 闸门）
- [ ] 注册表现实核对：守护器每轮把 `session_pid` 与端口真实监听 pid 比对，
      不一致即置 `status='stopped'`（进程死即停），差异与时间戳落 guardian.log；
      `session_listen_addr` 与实际 listen_addr 不一致同理记 WARNING
- [ ] 自检补格：合成夹具断言「多实例检出」「陈旧端口识别」「pid 与监听不符判非活」三判据，
      每格配变异对照（把判据改坏必须翻红），纳入 `--selftest`
- [ ] 门禁：`--selftest` 全绿 + `--status` 盘点表新增「实例数 / 陈旧端口」两列 +
      对当前实况空跑一轮确认不产生多余 spawn、不误改 status
- [ ] 立单清理现存残留：经白名单闸门确认后清掉 18641（7→1）、18643（4→1）
      冗余实例与 18642 陈旧 svc-marvis，收尾核对六端口各 1 个监听者、注册表 pid 一致

## 红线

- 不可逆动作（杀进程）只在白名单内：命令行含本服务 `--service-id` 且能确认为网关进程；
  其余一律只告警、等人工
- 自动路径只允许改 `status` 这一个字段；其余字段语义不动
- 不碰 Marvis 未提交文件面（engine.mbt / store_sqlite.mbt / wt_tools.mbt）；全程无窗
- 红线复用：计划 = Markdown 清单，finalize = 拆弹器，publish = 入池闸口
