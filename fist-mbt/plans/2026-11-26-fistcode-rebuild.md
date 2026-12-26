# fistcode 闭源私有重建——atomcode 基座 + fist-mbt 指挥官强制递归

- goal_id: `fistcode-rebuild-closed-source`（元计划见 `fist-mbt/plans/meta/fistcode-rebuild-closed-source.yaml`）
- 状态：draft（永不自动 finalize）
- 来源：用户指令 2026-11-26

## 一、现状与定位

`E:/IDEProjects/AI/fistcode/`（2026-11-27 owner 指令从 `DownLoads/fistcode` 迁入父目录开发）是完整源仓（Rust workspace，crates/ + Cargo.toml，git 主线 v5.0.9），不再是早前认定的"仅二进制分发面、没有源仓"。**重建前提已变**：无需新立仓，直接在此仓开发私有特化（fc-* 子命令、fist-auto 内建、派发闸），fistcode 作为其私有发行形态。原二进制分发面产物（fistcode.exe + fistcode-mcp.exe + fistcode-zeroai.toml + fistcode_mcp_bridge.mjs + qoder-plugin/smoke 工具）由该仓构建产出。

## 二、前置依赖（先达标，再动 fistcode）

### P0-A fist-models 服务流（已大半达标）
- 现状：18657 常驻 `/health`=200；key=`data/api.key`；审计真表 `data/audit.db→call_log`；`pytest tests/ -q` 41 passed。
- 待补：①服务流自启（fistcode 首启可后台拉起）②`par_gateway/chain.py` 路由链归仓提交 ③默认路由含 `fist-auto` 模型名。

### P0-B fist-mbt 指挥官链路（已实测）
- publish→claim→execute→submit→verify 已在 autoplan 池多单实测；递归拆解（子单自行 publish）已授权。
- 待补：把「强制先经指挥官」从纪律固化为 fistcode 的派发闸（见 §3.4）。

## 三、重建任务面（递归拆解入口）

1. **fc-core 建仓**：私有仓 `fistcode`（仅本地/私有远端，无公开 remote）；以 atomcode 源为基座全量引入，保留全部通用子命令。
2. **特化子命令**：至少 `fc-dispatch`（经 fist-mbt 池发单）、`fc-model`（切/显模型，默认 fist-auto）、`fc-pool`（池内状态巡查）；可再加 `fc-audit`（call_log 查询）。
3. **fist-auto 内建**：启动默认模型 = fist-auto，provider 指向 `http://127.0.0.1:18657`（fist-models），凭据走 api-key 文件（同 laya 形态，禁公网暴露）。
4. **指挥官强制闸**：任何派发动作先校验 fist-mbt 池任务单存在，否则拒绝执行；直发（绕过池）在 `fc-dispatch` 层禁用。
5. **首启拉起服务**：检测到无状态目录/18657 不存活时，经 atomcode 无窗会话（`bash_start` 后台）拉起 fist-models 并探活，日志落 `fistcode/logs/`。
6. **闭源化**：`.git` 私有远端；不发布 PyPI/npm；License 文件删除，README 标注「私有自用」。

## 四、验收门（可判定）

- `git remote -v` 仅私有地址；仓内无 LICENSE 公开条款。
- `fistcode --help` 含 ≥3 个 `fc-*` 子命令；通用 atomcode 子命令面完整。
- 默认模型显示 `fist-auto`；18657 `/health`=200；首启场景实测自动拉起 + 探活通过（日志为证）。
- 派发闸：无池单时 `fc-dispatch` 拒绝（rc≠0），有池单时正常流转。
- 前置门：fist-models pytest 全绿；fist-mbt 指挥官链路实测一单走通。

## 五、风险与边界

- atomcode 基座升级同步策略（跟进 upstream）需在 fc-core 建仓时定案。
- 账户 402/限流窗口会阻塞无窗会话执行层（当前实例：17:39 重置）。
- 不改 atomcode 本体仓库；fistcode 以独立仓持有差异。
