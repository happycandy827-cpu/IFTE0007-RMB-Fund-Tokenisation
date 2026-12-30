# Request 5 原始生命周期和既有异常

[结算后只读复核和复现入口](README.md)。历史阶段原样保留。

## 01　正常路径与证据责任

所有下列时间均为 2026-12-18 UTC。三个摘要对应同一请求和不同的截止秒。后两次观察独立固定，截止取观察整秒加 3,600 秒与 v3 截止的较早者，截止时刻不含在内。每次重新计算摘要，已到期的签名保留作历史证据。

| 时间 | 证据来源 | 发生了什么 |
|---|---|---|
| 19:05:30 | [区块 48 回执](../S04-POST-V3-20261218T185405Z/post/receipt-rpc.json) | Investor A 申请赎回，锁定 1,000 份。Pending，Nonce 0，批准摘要为零。 |
| 19:21:12.923427 – 19:22:11.561337 | [受监督运行](../runs/44b0e99539b944f1a56bbb0ff8dd8c95/final.json) · [6 次调用](../runs/44b0e99539b944f1a56bbb0ff8dd8c95/calls.jsonl) · [原始输出](../runs/44b0e99539b944f1a56bbb0ff8dd8c95/output.raw) | Agent 读取申请、A/B、资格和程序报价，返回 WAIT_FOR_HUMAN_REVIEW。executionAuthorized=false。原提案截止 20:05:30。 |
| 20:05:32 → 20:49:41 | [确定性重审](../S04-R5-RECHECK-20261218T195905Z/candidate.json) · [历史审批归档](../S04-R5-ARCHIVE-20261218T212128Z/baseline.json) | 本人首次 Approved，21:05:32 到期。主表 Expired，历史原件保留，未用此签名执行。 |
| 21:31:02 → 21:33:52.292592 | [新候选](../S04-R5-OWNER-RENEW-20261218T212804Z/candidate.json) · [服务日志](../S04-R5-OWNER-RENEW-20261218T212804Z/service.jsonl) · [恢复地址](../S04-R5-OWNER-RENEW-20261218T212804Z/verification.json) | 独立重审仅改变 expiry，另外 14 项内容相同。本人再次签署新意图。后台接受，截止 22:31:02。此阶段没有新 Agent 运行。 |
| 21:42:13.112416 | [独立 Gate](../S04-R5-GATE-ISSUE-20261218T213936Z/issue.json) · [签发后验签](../S04-R5-GATE-ISSUE-20261218T213936Z/postflight.json) | Gate 进程成功返回，签发库新增一行。同一摘要的另一角色签名。时间取进程返回时间。 |
| 21:46:07 | [区块 49 回执](../S04-R5-APPROVE-20261218T214448Z/receipt.json) · [账簿](../S04-R5-APPROVE-20261218T214448Z/postflight.json) | Executor 调用 approve。RedemptionApproved 写入最终摘要，Nonce 0 → 1，仍 Pending，现金和份额不变。 |
| 21:50:29 | [区块 50 回执](../S04-R5-SETTLE-20261218T214937Z/receipt.json) · [终态对账](../S04-R5-SETTLE-20261218T214937Z/postflight.json) | Executor 调用 settle(5)，Value 0 wei。现金 Transfer、销毁 Transfer、FundUnitsRedeemed、RedemptionSettled 四条日志对应一次付款、一次销毁。Settled，批准摘要清零，Nonce 1。 |

| 意图 | EIP-712 摘要 |
|---|---|
| 原 Agent 建议 | `0x89df02b2aead83d7efcca504bc05be971470b47594363a88ea30e2ef4847fe34` |
| 首次本人审批，已归档 | `0x167783545a7a9a23e0a1e053afe512df1482678ef4994a822184243c7691d0ce` |
| 新本人审批、Gate 和链上批准 | `0x14cd00dfdb1042b0a91cbc48088f744f19dd1d871b2a37586f937bf077849309` |

交易哈希见[离线输出](replay.json)中的 originalCase.transactionHashes，依区块 48、49、50 排列。脚本核对父块、唯一交易、回执 status 1、合约地址、事件主题与原始数量。金额用整数分，份额用 10⁻⁶ 份，NAV 用 10⁻⁸。1,000,000,000 × 100,030,000 ÷ 10¹² = 100,030 分。

| 账簿 | 48 与 49 | 50 | 结算差额 |
|---|---:|---:|---:|
| 基金现金账与现金代币 RMB | 14,997.00 | 13,996.70 | −1,000.30 |
| Investor A 现金 RMB | 10,003.00 | 11,003.30 | +1,000.30 |
| 净资产 RMB | 90,027.00 | 89,026.70 | −1,000.30 |
| 总份额 | 90,000 | 89,000 | −1,000 |
| 锁定及托管份额 | 3,000 | 2,000 | −1,000 |
| Investor A 可用份额 | 47,000 | 47,000 | 0 |
| NAV | 1.0003 | 1.0003 | 0 |

隔夜 20,000、定期 55,000、应计未收 30 均保持不变。13,996.70 + 20,000 + 55,000 + 30 = 89,026.70。除以 89,000 份得到 1.0003。A 的可用份额在申请时已经扣减。该案例仅证明本机测试资产的账簿变化。

## 02　拒绝与既有异常

下列材料只复核既有记录。每个案例的原始路径、环境、预期、实测和哈希均在[本轮提交清单](submission.json)的 existingCases 中。

| 案例及原始证据 | 环境与预期 | 已记录结果 |
|---|---|---|
| **[Request 3 本人拒绝](../../stage_03/owner_approval_instance/request3_rejection_verified_20261215.json)** | Stage 3 独立 Ganache，本人通过钱包签署 ReviewDecision，预期停止签发和结算 | SIGNED_HUMAN_REJECTION，后台 Rejected，恢复地址匹配 Human Approver。观察区块 40 链上仍 Pending，摘要为零，Gate 数量 0。拒绝发生在链下。 |
| [R5 缺少人工批准](../S04-R5-FLOW-20261218T194240Z/http-01.json) | 原链只读 RPC 与审批库内存副本。预期无批准不得签发 | HUMAN_APPROVAL_MISSING_OR_SCOPE_CHANGED，未签发。发生在后续真实审批之前。 |
| [R1 首次结算](../../stage_03/owner_approval_instance/request1_settlement_receipt_20261215.json) · [重复执行](../../stage_03/owner_approval_instance/request1_duplicate_settlement_receipt_20261215.json) | 独立 Ganache 实际测试交易。首次获授权付款，第二次应回退 | 区块 37 成功，38 status 0。[原记录](../../stage_03/owner_approval_instance/request1_duplicate_settlement_20261215.log)确认资产未再变化。 |
| [D4 受监督输出](../runs/b9fe74ba86df40f49746c5259ceb219a/output.raw) · [独立复核](../runs/b9fe74ba86df40f49746c5259ceb219a/independent.json) | 冻结模拟双来源，利息到账标记相互矛盾，预期停止 | STOP_ESCALATE。独立程序检出 RECEIPT_STATUS，未进入 Gate 或执行。 |
| [现金不足](../../stage_03/offline/stage03_offline_results_20261215T111037Z_33914.json) | Python 离线 cash short 样本，无 RPC 或签名，预期拒绝 | INSUFFICIENT_LIQUIDITY。仅为组件结果。 |
| [类型错误](../control_checks_20261216T213510082594Z/wrong_type.json) · [缺字段](../control_checks_20261216T213510082594Z/missing_field.json) · [伪造授权](../batch_01_fix_20261216T215124Z/checks_20261216T215416117540Z/results/candidate_executionAuthorized.json) | 人为修改冻结样本，预期验证器逐项拦截 | 分别为 OUTPUT_INTEGER_INVALID、OUTPUT_FIELDS_INVALID、OUTPUT_ENUM_INVALID。人工注入不能用于推断模型自然错误率。 |

Request 1 的[批准回执](../../stage_03/owner_approval_instance/request1_onchain_approval_receipt_20261215.json)、[结算前](../../stage_03/owner_approval_instance/request1_after_approval_before_settlement_20261215.json)与[结算后](../../stage_03/owner_approval_instance/request1_after_settlement_20261215.json)作为另一个获授权生命周期留存。Request 3 的拒绝与 R5 的缺批准、钱包取消或链上回退分开计证。
