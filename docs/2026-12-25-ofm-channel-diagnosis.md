# docs/ofm-channel-diagnosis_20261225.md — OFM 渠道凭据失效诊断（2026-12-25）

> 状态：**诊断落档**——bg-13 退出根因 + 渠道凭据失效清单 + 匿名渠道独立性 + 重启策略。
> 来源：bg-13 日志（raccoon/codearts/cline refresh_token invalid）+ channel-credentials.json + availability.json + 官方文档。

## 1. bg-13 退出根因

**渠道凭据全失效循环**——OFM standalone 启动后周期性续期渠道 token，raccoon/codearts/cline 三渠道 refresh_token 全失效（invalid_grant / kid not found），续期失败循环刷日志，最终服务自退（exit code 0，非崩溃）。

**失效渠道清单**（bg-13 日志逐字）：
| 渠道 | 账号 | 失效原因 | 需动作 |
|---|---|---|---|
| raccoon | raccoon-de133357 / raccoon-5e63873b | refresh_token invalid_grant | **重新登录** |
| codearts | codearts-cd1c0b7f | STS5.1806 kid not found | **重新登录** |
| cline | cline-61c24a3f | invalid_grant（将按调度器策略重试） | 暂自动重试，失败则**重新登录** |

**存活渠道**（凭据在且 bg-13 未报失效）：LOBSTERAI / QODER / QODERCN / TRAE / LOOMY（5 渠道凭据存在，续期未报失效——但实际可用性需推理验证）。

## 2. 匿名渠道独立性（关键）

**匿名免费渠道（our-free-model）不需 refresh_token**——公开免费池，与失效的账号渠道完全独立：
- 26 个 our-free-model 模型（big-pickle / mimo-v2.6-flash-free / deepseek-v4.1-flash-free / iceman-free 等）
- `--no-refresh` 启动跳过核心刷新任务——匿名渠道推理仍可用
- **粮草接力链不依赖失效渠道**——deveco 配额尽→OFM 匿名渠道（free 模型）接力

## 3. 重启策略（已落地）

**`--no-refresh` 绕过凭据失效循环**（bg-14 已验证）：
- 清 stale lock（官方：查 PID 确认死再移除——pid 53636 DEAD 已移除）
- `node packages/standalone/cli.mjs --port 18900 --no-refresh`
- 跳过启动与周期刷新——匿名渠道推理仍可用，手动刷新/探测/推理不受影响
- **服务已活**：/health v2.5.4 + /v1/models 519 模型（cline 404 / our-free-model 26 / lobsterai 19 / qoder 17 / qodercn 14 / codearts 9）

**长期策略**（待 owner 拍板）：
1. **重登失效渠道**（raccoon/codearts/cline）——恢复账号渠道，粮草池扩大
2. **或保持 --no-refresh**——匿名渠道够用（26 free 模型），失效渠道凭据留待手动重登
3. **或移除失效渠道凭据**——清理 channel-credentials.json 失效条目，避免续期循环刷日志

## 4. 粮草接力链影响

| 渠道类型 | 状态 | 粮草接力可用性 |
|---|---|---|
| 匿名 free（our-free-model 26 模型） | ❌ **free usage limit reached**（上游免费额度尽） | 暂不可用（额度恢复后可用） |
| 账号渠道（raccoon/codearts/cline） | ❌ 凭据失效需重登 | 暂不可用（重登后恢复） |
| 账号渠道（LOBSTERAI） | ❌ **账号已被禁用**（上游禁用） | 不可用（需解冻/重登） |
| 账号渠道（QODER/QODERCN） | ❌ pricingUrl / model_error（需付费或模型错） | 不可用（需付费订阅） |
| 账号渠道（TRAE/LOOMY） | ❌ **模型不存在或已停用**（上游停用） | 不可用（模型恢复后可用） |
| 账号渠道（codearts） | ❌ token 失效（STS5.1806 kid not found） | 不可用（重登后恢复） |

**#4 真推理验证结论（2026-12-25 实测）**：**全渠道推理均不可用**——
- 匿名 free：free usage limit reached（上游免费额度尽，OpenCode 提示订阅）
- raccoon/codearts/cline：refresh_token 失效（需重登）
- LOBSTERAI：账号已被禁用（上游禁用）
- QODER/QODERCN：pricingUrl / model_error（需付费订阅或模型错）
- TRAE/LOOMY：模型不存在或已停用（上游停用）

**这是上游渠道单方面限制（免费额度尽/账号禁用/模型停用/token 失效），非 OFM 服务故障**——
服务本体健康（/health ok + /v1/models 519 模型清单通），推理需等上游渠道恢复或重登/付费。

**粮草接力链现状**：架构通（actus ofm vendor + effective_vendor fallback + endpoint 对齐 18900 全验证过），
但**粮草田当前干**（全渠道推理不可用）——deveco 配额尽→OFM 接力会撞「free limit reached」。
**缓解**：deveco 配额重置（2026-12-19 模式：每周期自动重置）后主粮草恢复；OFM 渠道需 owner 重登/付费/等上游恢复。

## 5. 待办（owner 拍板）

1. **重登失效渠道**（raccoon/codearts/cline）——恢复账号渠道粮草
2. **验证存活渠道推理**（LOBSTERAI/QODER/QODERCN/TRAE/LOOMY）——确认可用性
3. **清理失效凭据**（可选）——避免续期循环刷日志

---
*诊断落档（2026-12-25）：bg-13 退出根因 + 渠道凭据失效清单 + 匿名渠道独立性 + --no-refresh 重启策略。*