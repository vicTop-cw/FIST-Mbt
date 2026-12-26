# T0r105 · 工具数声明收敛（executor: codearts）

## 结论
- 只读盘点：`src/server/server.mbt` 头注释（:1）声明的 `197 tools + 3 resources + 2 prompts` 与注册表真源
  `scripts/_tool_registry.py` 的 `tool_count()` 实测 **197** 一致，**无需改动**。
- 最小改动：`:12778` 处的「工具数 182→183」是 `commissar_gc` 接线时的**历史增量注记**而非当前总数声明，
  已补真源指针（指向 `scripts/_tool_registry.py`），防止再被误读为当前工具总数（声明漂移同族防护）。

## 证据
- `python -c` 实测 `scripts/_tool_registry.py::tool_count()` = 197。
- `git diff` 确认 server.mbt 工作树在改动前与 HEAD 一致（行号未漂移）。
- `python scripts/check_fmt_gate.py` → PASS（moon fmt --check rc=0），同时作为 verify 门的新鲜 passed 记录。

## 缺口与风险
- 任务原文在「改为」后截断，按「与注册表真源一致」的收敛语义执行；若原意是改成其他目标数字，需派单方澄清。
- 头注释为硬编码数字，每次接线新工具仍需手工同步（check_tools_sync 守卫已覆盖文档面，源码头注释靠人改）——
  长期可考虑在头注释改写「以 _tool_registry 为准」消掉数字，本轮未做（超出最小改动边界）。

## 建议入档位置
- `memory/bugs.md` 无新缺陷（无需立账）；如需追踪「源码头注释硬编码工具数」的长期去数字化，建议挂 BACKLOG 小项。
