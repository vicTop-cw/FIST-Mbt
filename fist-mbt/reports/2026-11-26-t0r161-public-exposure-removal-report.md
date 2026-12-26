# T0r161 公网暴露面清除报告（2026-11-26）

## 结论
用户裁决执行完毕：「fist-agent / fist-web-agent / fist-auto 公网相关的都删；laya 自动路由填 api-key 的方式保留」。

## 删除清单（10 文件 + 1 闸 + 1 进程）
- A 组：`scripts/global_tunnel.py`、`check_global_exit_down.py`、`check_net_exit_allowlist.py`、`fist_auto_keys.py`、`fist-auto-candidates.json`
- B 组：`scripts/web_bridge.py`、`run_fist_mbt_web.py`、`start-svc-webai.ps1`、`notify_agent_service_up.py`
- C 组：`docs/2026-11-25-fist-auto-public-access.md`
- 闸：`scripts/_single_exit_gate.py`（断言隧道=={fist-auto}，公网层删后语义失效）
- 活体：cloudflared pid 42536 已 Stop-Process（公网隧道进程归零）

## 引用残留摘除（run_guards.py）
摘除电池格：`web_bridge.py --selftest`、`notify_agent_service_up.py --selftest`、`check_net_exit_allowlist.py --selftest`、`check_global_exit_down.py --selftest`；文档面表两处 `run_fist_mbt_web.py` 条目删除。守卫电池复跑无 G2 缺面 FATAL。

## 实测证据（2026-11-26 19:5x）
- 删除面 10 文件全不存在（ls 逐一核验，残留 0）
- 保留面 6/6 在位：`scripts/laya_decide.py`、`_laya_rota.py`、`src/server/laya_route.mbt`、`laya_js.mbt`、`laya_native.mbt`、`docs/laya.md`
- `cloudflared.exe` 进程数 = 0；`.fist-mbt/data/tunnels.json` 不存在
- git 跟踪面 D 类删除 22 处（含旧 plan/ 迁移删除，非本单）

## 保留面边界（红线核验）
`mcp_config_scaffold`（src/server + fist-config.html + default-fist.mcp.json，凭据硬门）与 `src/router/model_router.mbt` 多免费池（api_key 走环境变量名）零触碰；laya 六件全在。

## 缺口与风险
- `scripts/fist_gateway.py` 的 facade key 函数（`load_facade_key_module`/`load_facade_keys`）仍在，但 `fist_auto_keys.py` 已删 ⇒ facade 永远 fail-closed（无 key 可签发），等价于公网门面死亡；彻底摘除属 D 组深度手术，建议独立小单。
- `fist-auto-keys.json` 数据文件已无签发方，遗留于 data/（gitignore 内，不进库）。
- 本单不做 git 提交（红线），删除以工作树态呈现。
