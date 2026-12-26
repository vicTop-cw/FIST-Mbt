# 2026-11-20 Tnr AscendC 迭代报告(第 1+2 轮,真机信箱贯通)

## 结果摘要
- **真机闭环打通并双单实证**:act_silu 真机 PASSED(maxdiff=0.000000,设备 26s 自动拾取,运行 15s);act_softmax(2D,axis=1)已投递推送 VERIFIED(sha 4a97096),回写观察中。
- 接线面判定修正:图级 pattern 分派已覆盖 softmax/bn/matmul/transpose+逐元素;CLI 形状直出覆盖其余主力;「31/0 未接线」订正(检索口径缺陷)。
- 第 1 轮质量面:explore-o@d8b8c9a 门禁全绿(全量 11892/0 FAILED、Ω-gate 312/312、demo 56/56);BUG-309/310/311 台账对账翻 FIXED(双端探针实证)。
- 缺口报告订正版落盘:Tnr/reports/ascend-op-gap-20261120.md §6。
- FIST 台账:ns=tnr-ascend-1120,T0/T0r2/T0r3 三树共 14 叶+父链全部已完成并验收。

## 资源消耗(模型与工具清单)
- 模型:zai/zai_auto(主线 + 9 个 subagent 会话)
- 工具:fist.py CLI(publish/plan_deep/claim/execute/submit/verify/bug_list)、ascend_direct_emit.exe(tvm feature 构建)、publish.ps1/push_local.ps1(pwsh)、cargo、git(gitcode)

## 任务分配记录
- 第 1 轮 4 线:真机链路(2 轮败→主线补位)、算子盘点(2 轮败→主线补位)、spec 扩展(超时→重试轮完成)、守门寻虫(败→主线收口,门禁日志已全绿)
- 第 2 轮 3 线:接线层(2 轮败→主线核实=无需改码)、真机投递(2 轮败→主线补位,全链路跑通)、softmax 第二单(主线直投)

## 遗留风险
- LLM worker 高故障率:分析/写作类岗位成功率低,机械岗位建议直接主线执行或使用稳定档模型
- softmax 回写未达:观察哨 15 分钟窗口,超时需人工看远端
- scripts/npu_device ACL harness 为备用通道,未真机实测(信箱不可用时才启用)
- 主工作树 48 文件 WIP 仍属另一作者(今日 07:50 仍活跃),所有并行面已避开 src/

## 后续建议
1. softmax 回写确认后,按 gen_submission_index.py 补第 28/29 个交付包(silu/softmax)
2. E9143(标量左除)/E9159(1D softmax)两个 fail-loud 小增强,当.Next 批发射器打磨
3. 双轨发射入口收敛(arch-plan/17 阶段 3)
4. 剩余真机候选:topk/gn/conv2d 换形状、bf16 系(README 适用约束表为边界)

## 超额内容
- Ω-gate spec 4 个新增(+8 case,312/312)超额完成(原计划无)
- BUG-309/310/311 台账对账 + 双端探针复核超额完成

## 来源
- Tnr 仓 main@d8b8c9a、explore-o/explore-p worktree 实跑日志(E:\tnr-target-explore-o\logs\)
- NPU-Tnr-test 信箱:inbox|outbox/20261120_205205_act_silu_n16(PASSED)、inbox/20261120_223909_act_softmax_n16(已推)
- README.md/新赛题接入RUNBOOK.md(NPU-Tnr-test,2026-10/11 版)
