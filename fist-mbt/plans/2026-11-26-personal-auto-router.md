# 个人自动路由网关（私有）：剥离第三方 agent 拉起，收敛为「自有 api-key + 免费个人通道」

> 状态：draft（仅起草，不自动 finalize）
> 立单：2026-11-26（用户指令：剥离 fist-agent 内部拉起服务的做法，合成自动路由；fist-mbt 只保留 aider 填 api-key 的做法免受合规风险；结合归档项目 TokenSaver / Save-Token �一个新的私有项目，只给自己用）
> 归档资产：`_archive/Save-Token`（浏览器自动化 provider 层）、`_archive/TokenSaver`（四重节省机制）

## 一、风险与剥离边界

**风险点**：用第三方/企业 agent（workbuddy、freebuff、codearts 等）的会话在内部拉起常驻服务，
可能违反对方服务条款或企业安全与账号使用规定；以他人资源支撑自己的自动化产出，在商业
场景下还可能触及不正当竞争。

**剥离原则（三条红线）**：
1. fist-mbt 不再依赖任何第三方 agent 会话拉起服务；候选池只保留「用户自有 api-key 的官方
   端点 + 本地个人路由网关」两类。
2. 免费通道只走「本人账号 + 浏览器自动化」的个人使用路径（Save-Token 形态），仅限个人
   非商业用途，不并发轰炸、不绕过任何付费墙。
3. 新项目 100% 私有：只绑 127.0.0.1、不映射公网、不共享、key 只存本地 `.par/data`。

**清理动作**（随 M4 执行）：停用 fist-agent 内部拉起路径（P11 worker 不再推进），关闭并
清点已拉起的第三方 agent 服务进程与注册表残留（svc-workbuddy / svc-freebuff / svc-codearts），
留一份停用审计记录。

## 二、目标形态

```
日常工具（aider / 编辑器 / CLI / 脚本）
        │  OpenAI 兼容：/v1/chat/completions + api-key
        ▼
[par-gateway] 本地常驻 127.0.0.1:18657
   ├─ ① 结果缓存：命中即返（零成本，TokenSaver cache.py 原样复用）
   ├─ ② 任务分级：chat / code / deep-think / 长文，决定路由档位
   ├─ ③ 免费优先：Save-Token provider 层（DeepSeek/元宝/Kimi/豆包 web 自动化）
   │      限流/失败 → 冷却降级
   ├─ ④ 付费兜底：用户自有 api-key 的官方端点（aider 同款填 key 方式）
   └─ ⑤ 审计账本：本地流水（调用/命中/降级/token 花费与节省额）
```

## 三、复用资产映射

| 资产 | 复用方式 |
|---|---|
| Save-Token `save_token/` provider 层 | 原样移植为免费通道适配层（Playwright 双后端保留） |
| TokenSaver `cache.py` / `context_compressor.py` / `router.py` / `task_splitter.py` | 四个模块直接导入，改挂到 gateway 路由链 |
| fist_gateway.py 的 OpenAI 兼容形状 + api-key 鉴权骨架 | 抽出最小骨架（不含第三方候选池），做 `par-gateway` 的 HTTP 面 |
| `ts.cmd` / `st.cmd` CLI | 保留为管理入口：`par ask/run/log` |

## 四、里程碑（均本地时间，完成以门禁绿为准）

| 时点 | 里程碑 | 验收 |
|---|---|---|
| 11-26 | M0 方案定稿 + 新私有仓初始化（`E:/IDEProjects/AI/par`，git 私有） | 仓建好、目录骨架 |
| 11-27 | M1 gateway 骨架：OpenAI 兼容 + api-key + 缓存命中 | curl 冒烟 rc=0；缓存二次命中 0 调用 |
| 11-28 | M2 免费通道接入：provider 层移植 + 免费优先路由 | 免费通道真实出活一轮 |
| 11-29 | M3 付费兜底 + 降级链 + 审计账本 | 拔免费通道自动降级，账本可对表 |
| 11-30 | M4 fist-mbt 剥离：候选池改自有通道、停用第三方拉起、清理残留 | fist_gate 全绿；无第三方 agent 依赖路径 |
| 12-01 | M5 日常打磨：aider/编辑器接入说明 + 自检电池 | `par --selftest` 全绿 |

## 五、决策点（用户已拍板 2026-11-26）

1. **仓名/落点**：`fist-models`，只放 gitcode（私有）。
2. **端口**：助手定 —— 网关 `18657`（原选 18660，实测被两个他单遗留进程双占：pid 49636 `temp/t0r130-trae/capture_server.py` + pid 58920 本单自测残留；按 P13 红线不自动杀，改绑实测空闲的 18657。18640–18656 亦多数已占）。
3. **剥离深度**：深度剥离 —— 代码层面移除第三方 agent 拉起路径；**已提交到 fist-mbt 两个 git
   仓库（gitcode + github）的历史代码也要清除**。⚠️ 历史清除的时间线：**等 fist-models 继承
   现有服务能力后，由用户明确说明才执行**（本轮只立单，不执行）。
4. **已拉起的服务**：照常使用（用户个人合并零散 token 资源），不关停。
5. fist-mbt 后续用法：aider 式合规自动路由 —— 填服务地址 + api-key 继续服务开发工作。

## 六、红线（执行期有效）

- 本项目全部数据（db/缓存/key/日志）不进 git、不上远端。
- 免费通道单人单号串行使用；限流即冷却，绝不重试轰炸。
- 商业或公司设备场景一律不启用免费 web 通道，只走自有 api-key。
- 剥离动作只停用与清理，不删除第三方代码资产（归档保留）。
