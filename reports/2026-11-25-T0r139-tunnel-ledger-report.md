# T0r139 · 隧道常驻与台账（含旧脚本根因修复）

- 任务池条目：P21 工作项三（`.Fist-Mbt/data/autoplan-plans.json` → `/P21/items[2]`）
- 执行身份：codeforce ｜ 命名空间：autoplan ｜ 日期：2026-11-25
- 边界：只读盘点 + 最小改动；改动面 = `scripts/global_tunnel.py`（重写）
- 计划正文：`fist-mbt/plan/active/2026-11-25-global-net-exit.md`

---

## 一、结论（先说结果）

1. **旧脚本失败根因已实测钉死，且与计划表的假设不同。**
   六份历史日志（`.fist-mbt/data/tunnel-logs/tunnel-{18640,18641,18643,18644,18645,18649}.log`，
   2026-11-24 12:33–12:36）首行完全一致：

   ```
   Incorrect Usage: flag provided but not defined: -no-autoupdate
   ```

   ⇒ 真凶是 **`--no-autoupdate`**，本机 cloudflared 无此旗标，参数校验即退，
   日志尾部只剩 help 文本（每份 11976 字节）。**计划表第二节写的「根因 = `--protocol`
   不被接受」经实测不成立**，见下方证据 A/B。

2. **`--protocol` 在本机是可用的。** `cloudflared 2026.11.2 (built 2026-11-23)` 带
   `--credentials-file + --url + --protocol http2 + <tid>` 实跑打印 `INF Starting tunnel`
   并持续连接（被 15s 超时截断，rc=124）；去掉该旗标同样能起。故本脚本按定案形态
   **不带** `--protocol`（少一个版本差异面），但**保留结论**：问题不在它。

3. **修复后的脚本已按定案形态落地并端到端实测通过**：注册 → 写凭据 → `tunnel run` 拉起
   → 台账落盘 → `status` 双探活全绿 → `down` 外网立即不可达、本地后端存活。

4. **当前 6 条隧道在线**（本轮由并行任务 T0r140 建），双探活记录已落
   `.fist-mbt/data/tunnels-status.json`。

---

## 二、证据

### 证据 A · 旧日志的首行与体积（根因面）

```
$ head -1 .fist-mbt/data/tunnel-logs/tunnel-18649.log
Incorrect Usage: flag provided but not defined: -no-autoupdate
$ stat -c '%s %n' .fist-mbt/data/tunnel-logs/*.log
11976  tunnel-18640.log ... 11976  tunnel-18649.log   （六份字节数一致 = 同一 help 文本）
```

### 证据 B · 隔离复现两个旗标（本机 cloudflared 2026.11.2）

| 形态 | 实测 |
|---|---|
| `tunnel run --protocol http2`（无 tid） | `requires the ID or name of the tunnel...` ⇒ **该旗标本身未被拒** |
| `tunnel run --no-autoupdate ...` | `Incorrect Usage: flag provided but not defined: -no-autoupdate` ⇒ **与旧日志逐字相同** |
| `tunnel run --credentials-file <creds-18649> --url http://127.0.0.1:18649 <真实tid>` | `INF Starting tunnel` → `Initial protocol quic` → `Register tunnel error ... Unauthorized: Tunnel not found`（旧凭据已在服务端失效，属预期） |

⇒ 计划表的根因判定**被推翻**：`--protocol` 不是元凶，`--no-autoupdate` 才是。

### 证据 C · 修复后端到端实测（本轮真跑）

```
$ FIST_TUNNEL_PORTS=18653 FIST_TUNNEL_UP_DEADLINE=60 python scripts/global_tunnel.py up
[up]   18653 -> https://dominant-burton-curtis-turns.trycloudflare.com (pid=51944, tid=b07cfef1-...)
1/1 条隧道全部存活，台账: .fist-mbt\data\tunnels.json          rc=0

$ FIST_TUNNEL_PORTS=18653 python scripts/global_tunnel.py status
[ALIVE] 18653 https://dominant-burton-curtis-turns.trycloudflare.com 外网=OK(http 200) 后端=OK(http 200)
1/1 隧道双探活通过（外网经 http://127.0.0.1:7897 / 后端直连）      rc=0

$ curl -sx http://127.0.0.1:7897 https://dominant-burton-curtis-turns.trycloudflare.com/health
{"service_id": "OFM-3", "alive": true, "listen_addr": "127.0.0.1:18653", "pid": 54968}

$ FIST_TUNNEL_PORTS=18653 python scripts/global_tunnel.py down
[down] 18653 pid=51944 已终止 ／ 台账已清空                    rc=0
$ curl .../health  → http=502（外网侧已不可达）
$ curl http://127.0.0.1:18653/health → 200 {"service_id":"OFM-3"...}（本地不受影响）
```

### 证据 D · 参数面与兼容性

| 命令 | rc | 首行 |
|---|---|---|
| `python scripts/global_tunnel.py --help` | 2 | `[FATAL] 未知参数 --help —— 已知：up \| status \| down（rc=2）` |
| `--selftest` | 2 | 同上（R207 硬要求：拒绝未知旗标） |
| 无参 | 2 | `用法: ...` |
| `status`（台账空） | 1 | `台账为空或不存在` |
| `python -m py_compile` | 0 | 语法通过 |

- 唯一出口判据兼容：`python scripts/check_net_exit_allowlist.py` → `[PASS] 对外映射集合 == {18651}` rc=0
  （E4 格 `LEGACY_PORTS_RE` 对新源码 `match=None`，旧的六口 `PORTS = [...]` 清单已彻底移除）
- 登记判据不点名本脚本：`check_scripts_index.py` 的宇宙 = **git 跟踪面**，而
  `git ls-files --error-unmatch scripts/global_tunnel.py` 报 `did not match any file(s)`
  ⇒ 该脚本至今**未被 git 跟踪**（`?? scripts/global_tunnel.py`），故不在登记面内。

---

## 三、改动面（最小改动清单）

| 文件 | 动作 | 说明 |
|---|---|---|
| `scripts/global_tunnel.py` | 重写（236 → 324 行） | 唯一改动面 |
| `.fist-mbt/data/tunnels.json` | 运行时产物 | 隧道台账（up 写 / down 清） |
| `.fist-mbt/data/tunnels-status.json` | 新增运行时产物 | 双探活记录（只读盘点不改写台账） |
| `.fist-mbt/data/tunnel-logs/creds-*.json`、`tunnel-*.log` | 运行时产物 | 凭据与隧道日志 |

**代码级改动要点**

1. **去掉失败旗标**：`spawn_tunnel` 的 argv 从
   `[cfd,"tunnel","run","--credentials-file",cred,"--url",origin,"--protocol","http2",tid]`
   改为 `[cfd,"tunnel","run","--credentials-file",cred,"--url",origin,tid]`。
   （`--protocol` 可用但非必需；同时消除版本差异面。）
2. **端口清单改为白名单驱动**：删除常量 `PORTS = [18640,...]`（六口硬编码），改为
   `DEFAULT_PORTS` + `FIST_TUNNEL_PORTS` 环境变量覆盖。这是**为了让
   `check_net_exit_allowlist.py` 的 E4 格成立**——「唯一出口」若继续硬编码六口，
   白名单判据永远红。
3. **台账字段补全**：新增 `hostname` / `backend_port`（判据的 `local_port_of()` 真实读
   `backend_port`），保留 `url` / `pid` / `tunnel_id` / `cred_file` / `log` / `started_at` /
   `confirmed`。
4. **`status` 双探活**（计划要求的正解）：
   - 第一层 `probe_ext(url, proxy)`：外网可达（经 `FIST_TUNNEL_PROXY`）；
   - 第二层 `probe_backend(port)`：后端服务本身可用（**直连** `127.0.0.1:<port>/health`，不经代理）；
   - 两层都过才打印 `ALIVE`、rc 才算 0；结果落 `tunnels-status.json`（含 `ext` / `ext_detail` /
     `backend` / `backend_detail` / `checked_at` / `alive` / `total`）。
5. **注册失败不再静默**：`register_tunnel` 返回 `(result, err)`，429/限速/传输层错误逐条打印
   （原先一律 `None`，人看不到是限速还是脚本坏）。
6. **`down` 加固**：杀进程前用 `tasklist /FI "PID eq <pid>"` 读当前镜像名，
   若非 `cloudflared` 则 `[SKIP]` 并说明疑 PID 复用——避免台账残留 PID 被系统回收后误杀他人进程。
7. **参数面收紧**（R207）：`main()` 显式拒绝任何 `--` 开头的未知旗标，rc=2。

---

## 四、资源消耗

| 项 | 读数 |
|---|---|
| 真跑次数 | `up` ×1（18653，含第 1 轮注册 + 第 2 轮幂等续跑）、`status` ×2、`down` ×1 |
| 额外 cloudflared 探测 | 3 次（`--protocol` / `--no-autoupdate` / 真实 tid 各一，均 `timeout` 收口） |
| 注册 API 调用 | 本任务 2 次（1 次 429 限速、1 次 200 成功），均由脚本经代理发出 |
| 隧道在线时长 | 18653 那条约 2 分钟后 `down`；其余 6 条为并行任务所有，未动 |
| 外部依赖 | 无新增；`cloudflared` 用已装版本，未升级 |

---

## 五、任务分配记录

- 本任务（T0r139）由 codeforce 单 agent 执行，未再下分（重写集中在单文件、强耦合，
  拆分反而制造合并冲突；且 `check_net_exit_allowlist.py` 的 E4 格正钉本文件，同文件并发会撞）。
- 与并行任务的**共享面**：`.fist-mbt/data/tunnels.json`。观测到 T0r140 在本任务验证期间
  写入 6 条隧道；本任务只用 `FIST_TUNNEL_PORTS=18653` 做单端口受控实验，未触碰他方条目。
- 未提交任何 git 变更（无 .mbt 改动；脚本仍未跟踪，未 `git add`）。

---

## 六、遗留风险

1. **`--no-autoupdate` 的引入者不可考**：`scripts/global_tunnel.py` 无 git 跟踪历史
   （`git log --all -- scripts/global_tunnel.py` 为空），无法从版本史定位是谁加的、哪一版。
   ⇒ 结论只由日志实证支撑，不能排除还有别的旗标组合也踩过。
2. **quick tunnel 是随机域名**：每次重注册换 hostname，交付文档（工作项六）必须写明
   「URL 会变」的口径，否则接入方会拿旧 URL。
3. **`up` 的 429 限速**是真实存在的：本轮首次注册实测
   `http=429 {"code":10000,"message":"Tunnelstore request failed"}`。脚本已按
   「错开节奏 + 多轮重试到 deadline」兜住，但**大量端口同时注册仍可能长时间拿不满**。
4. **双探活的第一层仍经本机代理**：`probe_ext` 走 `FIST_TUNNEL_PROXY`，
   所以「外网可达」严格说是「经代理的外网可达」。真正的跨机验收在工作项四（T0r140）。
5. **旧凭据失效**：`.fist-mbt/data/tunnel-logs/creds-*.json`（2026-11-24）在服务端已
   `Unauthorized: Tunnel not found` ⇒ 这些文件是**史料不是可用凭据**，不要据此宣称隧道还活着。
6. **未纳入仓库门禁**：脚本未被 git 跟踪，`check_scripts_index` 与电池都不会扫它
   ⇒ 一旦被跟踪而没登记，会立刻红；这是「有意留在工作树」的现状，交接时需明确。

---

## 七、后续建议

- **工作项六（交付文档）** 直接引用 `tunnels-status.json` 的字段名写接入说明，别手写 URL。
- **工作项四（跨机验收）** 用非本机网络位置打公网 URL；当前 `status` 的「外网 OK」不能替代它。
- **工作项一（唯一出口）** 已在 `check_net_exit_allowlist.py` 落地（`ALLOWED_PORT = 18651`）；
  但当前台账 6 条映射的是 18640/18641/18643/18644/18645/18649，**与白名单 {18651} 不符**
  ⇒ 那 6 条属于 P21 之前的旧多出口实现，应由「工作项八 down」清掉后按新白名单重建。
  本任务只保证脚本**支持**白名单，不负责拆旧映射（那是 T0r144 的面）。
- 建议给 `global_tunnel.py` 补一格 `--selftest`（合成夹具证明 status 双探活会红），
  本轮受「最小改动 + 参数面已有 R207 拒绝未知旗标」约束未加。

---

## 八、超额内容

- 计划外做了 `down` 的 **PID 复用防护**（`tasklist` 核对镜像名）——原 `down` 会无条件
  `taskkill`，台账残留 PID 被回收后可误杀无关进程。这是「最小改动」边界内的健壮性补丁，
  未改变对外行为（对真 cloudflared 进程逐字等效）。
- 未做：6 端口全量重建、frp 配置、跨机实打、文档编写（均为其它工作项）。

---

## 九、来源

| 事实 | 出处 |
|---|---|
| 旧日志报错与字节数 | `.fist-mbt/data/tunnel-logs/tunnel-*.log`（现读） |
| 旗标隔离实测 | 本机 `cloudflared.exe`（`C:\Program Files (x86)\cloudflared\`，version 2026.11.2） |
| 端到端读数 | 本报告证据 C 段命令输出（2026-11-25 21:00–21:03） |
| 白名单判据 | `scripts/check_net_exit_allowlist.py`（现读 rc=0） |
| 登记判据口径 | `scripts/check_scripts_index.py::_tracked_names()`（宇宙 = git 跟踪面） |
| 计划表原文 | `fist-mbt/plan/active/2026-11-25-global-net-exit.md` §二（该处根因判定已被本报告更正） |
