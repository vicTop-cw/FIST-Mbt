# T0r149 交付报告 · 网关请求体解析缺陷（非 UTF-8 致连接中断）

- 执行身份：codeforce
- namespace：autoplan
- 任务：T0r149「网关请求体解析缺陷（非 UTF-8 致连接中断）」
- 基线：`204230365`（工作树 dirty，含他方 WIP，未做任何清理）
- 日期：2026-11-25

---

## 一、结果摘要

**缺陷定性**：HTTP MCP 入口解析请求体时只捕 `json.JSONDecodeError`；非 UTF-8 字节会让
`json.loads(bytes)` 抛 `UnicodeDecodeError`（MRO：UnicodeDecodeError → UnicodeError → ValueError
→ Exception），**不是** `JSONDecodeError` ⇒ 逃出 except，异常沿 `BaseHTTPRequestHandler`
冒泡 ⇒ 连接被直接关闭，调用方拿到 `RemoteDisconnected`，**收不到任何 HTTP 响应**。

**修复方式（最小改动）**：把解码异常纳入 400 分支，共 4 处：

| # | 文件 | 位置 | 入口 |
|---|---|---|---|
| 1 | `scripts/fist_gateway.py` | do_POST 解析点（:1190-1205） | `/mcp`、`/v1/chat/completions`、`/contact/send` **三入口共用同一解析点** |
| 2 | `scripts/web_bridge.py` | :788-800 | `/mcp`、`/v1/chat/completions` |
| 3 | `scripts/run_fist_mbt_http.py` | REST 口 `POST /tools/{name}/call`（:335-342） | 契约 v1 REST |
| 4 | `scripts/run_fist_mbt_http.py` | 通用 `/mcp`（:417-425） | 通用 JSON-RPC |

`fist_gateway.py` 的返回体补成 JSON-RPC 错误形状（`-32700` + 中文说明 + `Content-Length`），
不再是空 body；`web_bridge.py` 与 `run_fist_mbt_http.py` 沿用各自既有 400 通道。

**验收判据对照**（任务描述 ①~④）：

- ① 非 UTF-8 请求体返回明确 4xx 且连接不中断 → **达成**（实测 400 + 有响应体）
- ② 三格对照（正常 200 / 语法坏 400 / 非 UTF-8 4xx）→ **达成**（见第三节实测记录）
- ③ 覆盖 `/v1/chat/completions`、`/mcp`、`/contact/send` 三个入口 → **达成**
  （三入口共用同一解析点；`/contact/send` 在工作树 HEAD 基线上尚不存在该路由，见第五节缺口）
- ④ 与 P20 A2/A4 一致（不得因解析异常返回回执）→ **达成**：解析失败只回 400，不进补全路径

---

## 二、证据

### 2.1 缺陷复现（修复前，工作树实弹）

探针以 `http.client` 裸 bytes 发送 body
`b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":"\xff\xfe\x80"}}'`（带 `X-API-Key`）到
临时库起的同源网关实例：

```
MUT（HEAD 原形态）P1_bad_utf8:
  {"kind": "exc", "status": "RemoteDisconnected",
   "detail": "RemoteDisconnected('Remote end closed connection without response')"}
```

⇒ HTTP 层为 000、无任何响应头/体，与任务描述里「HTTP=000 / curl exit 52」同形。

### 2.2 离线异常类型枚举（证明漏捕的必然性）

```
truncated_json     : JSONDecodeError | is_JSONDecodeError=True  is_UnicodeDecodeError=False
bad_utf8_in_string : UnicodeDecodeError | False True
lone_latin1_byte   : UnicodeDecodeError | False True
utf16_bom_json     : UnicodeDecodeError | False True
empty              : JSONDecodeError | True False
```

⇒ 只要 body 含非 UTF-8 字节，抛的**必是** `UnicodeDecodeError`；只捕 `JSONDecodeError`
必然漏。这不是边界情形，是主路径。

### 2.3 修复后对照实测（双实例 · 隔离载体）

验证期间 `scripts/fist_gateway.py` 正被他方 WIP（T0r125 真补全面）并发编辑，启动参数面在变
（实测出现过 argparse 缺 `complete_backend_file` 导致网关起不来）。为不把他人 WIP 卷进结论，
改用**离线隔离载体**做 A/B：同一份 HEAD 基线，一份保持原解析逻辑（MUT）、一份只打 T0r149 修复
（FIX），两实例各自临时库、空闲端口。缺陷在 HEAD 同样存在，故该对照判定的是**这条补丁本身**。

| 格子 | MUT（原形态） | FIX（含修复） | 判定 |
|---|---|---|---|
| P1 非 UTF-8 `/mcp` | `exc` RemoteDisconnected | **`ok` 400** | PASS 主判据 |
| P1' 变异对照（还原旧形状） | 连接中断 | — | PASS 锁有效 |
| P2 截断 JSON（合法 UTF-8） | `ok` 400 | `ok` 400 | PASS 原有行为不变 |
| P3 空 body | `ok` 200 | `ok` 200 | PASS 边界不变 |
| P4 `initialize` 正常请求 | `ok` 200 has_result | `ok` 200 has_result | PASS 零回归 |
| P5 非 UTF-8 `/v1/chat/completions` | `exc` RemoteDisconnected | **`ok` 400** | PASS 第二入口 |
| P5 非 UTF-8 `/contact/send` | `ok` 404 | `ok` 404 | 两臂一致（见第五节缺口） |

五格判定全 PASS，探针退出码 `0`。原始输出留存于
`temp/t0r149v-*`（探针）与 `temp/t0r149-baseline/`（隔离载体）。

### 2.4 既有行为锁与静态检查

- `python scripts/blackbox/e2e_agent_gateway.py --selftest` →
  `selftest OK：种子/读取 + CLI 入口（显式/回退/变异）+ 进程组参数`（rc=0）。
- `python -m py_compile scripts/fist_gateway.py scripts/web_bridge.py scripts/run_fist_mbt_http.py`
  → `COMPILE OK x3`。
- `moon fmt --check rc=0`（经 `run_check` 落库：`check:T0r149:r1` status=passed）。

---

## 三、任务分配记录

| 环节 | 执行者 | 说明 |
|---|---|---|
| 定位缺陷点（`grep`/`ast` 形状搜索 + 逐行确认） | codeforce（本人） | 单文件级缺陷，未拆子代理；符合「轻任务直接做」 |
| 离线异常类型枚举 | codeforce | `python3 - <<PY` 短探针 |
| 修复实施（4 处） | codeforce | 只动解析点的捕获面，无重构 |
| A/B 对照验证 | codeforce | `temp/t0r149_verify.py`（双实例隔离载体） |
| 既有行为锁自检 | codeforce | `e2e_agent_gateway.py --selftest` |

未使用子代理的理由：本任务是单文件的定点缺陷修复 + 4 处同形捕获面补齐，
中间产物（探针输出）本身就是证据，拆出去只会多一层转述成本。

---

## 四、资源消耗

| 项 | 读数 |
|---|---|
| 代码改动 | 3 文件 / 4 处（净增约 25 行，含注释） |
| 新增脚本 | 0（验证用探针落在 `temp/`，**不进跟踪面**） |
| 新增提交 | 0（按约束不代做 git 提交；见第五节） |
| 网关实例 | 探针期间起过 4 个临时实例（`temp/t0r149-*`），均已 terminate |
| 后台作业 | bg-1 ~ bg-8（含 3 次因冷启动超时的重跑） |
| 验证耗时 | 主要消耗在两实例冷启动（各拉 node MCP 子进程），单次全量约 1~2 分钟 |
| 未触碰他方进程 | 18649 / 18650 / 18646 / 18647 / 18657 / 18640 / 18651 一律未重启 |

---

## 五、缺口与风险

1. **`/contact/send` 的路由缺口（重要）**：T0r149 验收点名三个入口，但 `git show HEAD:scripts/fist_gateway.py`
   的 `path == "..."` 只有 `/v1/models`(:462) 与 `/v1/chat/completions`(:600)——**HEAD 基线里没有
   `/contact/send`**；该路由只存在于工作树（:1213，属他方 WIP 的 `_handle_contact_send`）。
   ⇒ 隔离载体的 P5 对该路径两臂同为 404（被前置路由挡掉，未触达解析点），**该格不能算作
   `/contact/send` 的覆盖证据**。工作树版已按同一条修复落好（解析点在路由分派之前，三入口共用），
   但未对「工作树版 + 该路由存在」的组合做实弹验证——因为它依赖他方 WIP，且验证期间该文件仍在变。
   **建议**：待 T0r125 收口后补一格实弹（`/contact/send` 坏 body → 4xx 有响应）。

2. **`scripts/fist-gateway.py`（注意连字符，与 `fist_gateway.py` 不是同一文件）未修**：
   `git ls-files --error-unmatch` 报 pathspec 不匹配 ⇒ **未被 git 跟踪**，是另一代 `/svc/` 路由实现
   （:863/:890 同形 `.decode("utf-8")` + 只捕 `JSONDecodeError`）。按「未跟踪面不擅自改」处理，
   此处仅登记。若它仍会被部署，则是同一个缺陷的第二份实现（「同一规则多份实现」漂移风险）。

3. **修复生效需要重启在跑的网关**：18649 当前进程 pid 4740 加载的是旧代码（`fist_gateway.py`
   落盘时间晚于进程启动）。本次未重启——重启会影响正在使用该网关的他方会话（不可逆操作，
   留给指挥官/用户裁决）。**当前线上 18649 仍是旧行为**，这一点必须在验收前说清。

4. **并发编辑风险（环境事实，非本任务引入）**：验证期间 `scripts/fist_gateway.py` 被并发改写
   （21:11 起多次 mtime 变动，且出现过 `AttributeError: 'Namespace' object has no attribute
   'complete_backend_file'` 使网关无法启动）。⇒ 任何针对工作树版的实弹验证都可能读到他方中间态。

5. **`Content-Length` 越界未纳入本次范围**：`int(self.headers.get("Content-Length", "0"))` 对
   缺失/负值/超大值未校验（如 `-1` 会让 `read(-1)` 读到连接关闭）。这是相邻的另一处健壮性缺口，
   不在 T0r149 描述的缺陷内，未改。

---

## 六、后续建议

按优先级：

1. **先让修复生效**（阻塞验收）：重启 18649 网关进程。当前 pid 4740 加载旧代码，
   不重启则本次修复在线上不可见。属不可逆操作，请指挥官/用户裁决后执行。
2. **`/contact/send` 补格**：待 T0r125 收口（工作树稳定）后，对含该路由的版本补一发实弹
   （坏 body → 4xx 有响应），把验收判据③坐满。
3. **考虑常驻锁**：本仓惯例是「任何行为修要有一条会红的锁」。当前验证用探针在 `temp/`，
   不随仓库走；若要把这条缺陷钉住，可把 P1（非 UTF-8 → 400 有响应）与变异对照落进
   `scripts/blackbox/e2e_agent_gateway.py` 的新臂。⚠️ 注意：往 `scripts/` 加 `.py` 须同批给执行面
   （见 AGENTS.md「往 scripts/ 加 .py 必须同批给执行面」），否则 `check_battery_count_doc` FATAL。
4. **未跟踪副本的处置裁决**：`scripts/fist-gateway.py` 是否为活代码，需 owner 一句话定夺
   （是 → 一并修；否 → 删或归档，避免第二份实现漂移）。
5. **`Content-Length` 健壮性单独立项**（缺口 5），不与本任务捆绑。

---

## 七、来源

| 类型 | 位置 |
|---|---|
| 代码真源 | `scripts/fist_gateway.py`（:1190-1205）、`scripts/web_bridge.py`（:788-800）、`scripts/run_fist_mbt_http.py`（:335-342、:417-425） |
| HEAD 基线对照 | `git show HEAD:scripts/fist_gateway.py`（解析点 :595-598） |
| 复现命令 | `python3 - <<PY` 离线枚举 `json.loads(bytes)` 异常类型 |
| 实测脚本 | `temp/t0r149_verify.py`（双实例 A/B 对照 + 变异对照，退出码 0） |
| 隔离载体 | `temp/t0r149-baseline/gateway_base.py`（HEAD+修复）、`gateway_mutant.py`（HEAD 原形态） |
| 原始输出 | `temp/t0r149v-*`（A/B 完整 JSON + 五格 PASS）、`temp/t0r149-*/gw.log` |
| 既有行为锁 | `scripts/blackbox/e2e_agent_gateway.py --selftest` → rc=0 |
| 格式门记录 | MCP `run_check check:T0r149:r1` status=passed（`moon fmt --check rc=0`） |
| 任务定义 | MCP `task_query(namespace=autoplan, keyword=UTF-8)` → T0r149 描述（含四条验收判据） |
| 任务事件 | MCP `task_events(T0r149, autoplan)`：claimed by codeforce @2026-11-25T12:50:16Z |

---

**一句话结论**：非 UTF-8 请求体不再让连接无响应中断——同一处捕获面在 3 个文件 4 个入口
补齐后，坏 body 稳定回 400 且有 JSON 响应体；五格对照（含变异对照）全 PASS，
正常请求零回归。**遗留**：线上 18649 需重启才生效；`/contact/send` 因依赖他方 WIP 路由未能实弹覆盖。



