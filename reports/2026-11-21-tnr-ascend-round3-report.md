# 2026-11-21 Tnr AscendC 迭代报告(第 3 轮:发射器双修真机验证 + 交付包固化)

## 结果摘要
- **两个 fail-loud bug 修复均获真机 PASSED 背书**:
  - E9143(标量在左除法):silu 原形式(1.0/(1.0+exp(0.0-x)))真机 PASSED maxdiff=0.000000(job 20261121_081829);
  - E9159(1D/'all' 轴 softmax):1D softmax 真机 PASSED maxdiff=0.000000(job 20261121_082400,干净 golden 重投)。
- 3 commits 落 wip/feat27(495bcdb E9143 / 33ded66 E9159 / 0617984 多面 ScalarDivFrom 补臂);cargo check(release+tvm)干净;2D softmax 产物与真机已验证内核逐字节一致(零回归)。
- 交付包:silu_fp32 + softmax_fp32 双包建成(契约来源/真机背书记录齐全),索引 33 包 33 全真机 PASSED 背书(信箱仓推送 efaf9a3)。
- softmax 双 PASSED 实证(20261121_080131 + 20261120_223909,回写相隔 56 秒)——"隔夜未拾取"定性为回写晚到。
- FIST 台账:T0r4 全树 7 节点已完成验收;四轮累计 21 叶全绿(ns=tnr-ascend-1120)。

## 资源消耗(模型与工具清单)
- 模型:zai/zai_auto(主线 + 2 个 subagent 会话)
- 工具:fist.py CLI、ascend_direct_emit(explore-p2 release 构建)、publish.ps1/push_local.ps1(pwsh)、gen_submission_index.py(Tnr/scripts/ 副本,PYTHONIOENCODING=utf-8)、cargo、git(gitcode)

## 任务分配记录
- 发射器打磨(subagent 完成):双 fix 实现 + 单测 7/7;主线终审发现 release+tvm 构建 E0004×4(其 check 漏 feature),主线补 4 臂(0617984)后构建通过。
- 交付包固化(subagent 完成):softmax 重投闭环 + silu_fp32 包 + 索引追平(32 包,含基线偏差订正);主线追加 softmax_fp32 包 + 行 + 计数(33/33)。
- 打包竞态事故(主线自纠):同回合"写 softmax golden → 拷贝覆盖"致首投 FAILED;设备 run.log "silu golden first 6" 取证定位,干净单重投 PASSED。

## 遗留风险
- wip/feat27 三 commit 未集成回 main(等 WIP 作者收口后走分支级集成;未 push);
- E9143 新分支暂缺行为级单测(真机单背书 + emit 行为验证已有,单测排集成轮);
- gen_submission_index.py 双源(scratch 原件 vs scripts/ 副本)需合并防漂移;6 个存量包 META 为 `?`。

## 后续建议
1. 集成轮:WIP 收口后 feat27 三 commit 合入 main,补 E9143/E9159 行为级单测与计数锁;
2. 双轨入口收敛(arch-plan/17 阶段 3);
3. 后续真机候选:topk/gn/conv2d 换形状、bf16 系;
4. 打包纪律:golden 落盘后必须回读验证再投递(本轮教训)。

## 超额内容
- softmax_fp32 包(原计划仅 silu);softmax 双 PASSED 定性;打包竞态取证与自纠全记录。

## 来源
- 真机证据:outbox/20261121_081829_act_silu_v2_n16(PASSED)、outbox/20261121_082400_act_softmax_1d_v2(PASSED)、outbox/20261120_223909 与 20261121_080131(PASSED×2)
- 代码:explore-p wip/feat27 commits 495bcdb/33ded66/0617984;信箱仓 efaf9a3/822812f/ef528c7
