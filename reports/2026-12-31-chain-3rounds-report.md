# 汇报：【寻虫-修复-打磨-验证-清整】组合链 3 轮（2026-12-31）

## 结果摘要

三轮组合链全部收口，moon check 警告 **96 → 56**（0 错误恒定），全量测试
**2209/2209 全绿 × 3 轮验证**，3 笔提交全部推送 rc=0。

| 轮 | 提交 | 内容 | 警告面 |
|---|---|---|---|
| 1 | fbd3fab3a | invalid_attribute 7 + ambiguous_braces 1 + test_unqualified_package 15 | 96→73 |
| 2 | f6ccd713c | deprecated 迁移 9（has_suffix/insert/str[:]+to_owned/StringBuilder()/!expr）+ .mbti 同步 5 | 73→62 |
| 3 | 4a4761d7d | moon.pkg 冗余导入删 3 移 1 | 62→56 |

## 资源消耗

- moon check × ~15 次（寻虫/验证交替）、moon test 全量 × 3、moon fmt/info × 3。
- 三轮均为单会话直接执行（警告清理属机械面，无子代理分派必要）。

## 任务分配记录

- R1 寻虫：moon check 警告分类 + bugs 账本盘点（144 OPEN，多为历史遗留/外部阻塞）。
- R2~R3：真 bug 候选修复（invalid_attribute/ambiguous）+ 机械面打磨（前缀/导入）。
- R4/R7 验证：`scripts/moon_test_env.py --target js` 权威门，汇总行判绿。
- R5/R6/R7 清整：fmt + 分轮提交（明确路径、暂存面核对）+ 推送。

## 遗留风险

1. **deprecated "count" 1 处**：钉版无该 API，CI nightly 编译面才有——保留
   `split().length()-1`，等 nightly 全仓重排世代统一后一并迁移。
2. **unused_package 7 处残留**：core/engine/index 三处白盒依赖（BUG-413 先例）+
   其余为保留 API 面，属预期告警，不建议动。
3. **unused_value 15 / unused_constructor 9**：多为保留 API 面与测试辅助，未逐个
   背书核实，动它们需先查注释背书（参照 constraint.mbt 模式）。

## 后续建议

- 警告面继续收敛只剩语义敏感项（Show/Debug 插值、result_error_return），
  收益/风险比转负，建议停在 56。
- 上游 #2859（BUG-527 native 链接）与 BUG-666（mcp-watcher 修复）为外部阻塞，
  被动跟踪。
- 发布新版前置核对（rx-mbt / mcp-watcher 发布版）仍待执行——见上一轮交接。

## 超额内容

无——三轮均按组合链五段执行，未扩散到警告面之外的改动。

## 来源

- 用户指令：「【寻虫-修复-打磨-验证-清整】组合链模式跑3轮」。
- 判据：`moon check` / `scripts/moon_test_env.py --target js`（汇总行判绿）。
