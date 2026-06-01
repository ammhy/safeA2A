# Safe-A2A 项目总结与文件索引

更新时间：2026-05-31  
项目目录：`E:\srtp\jailbreak\code`  
主要实验结果目录：`E:\srtp\jailbreak\code\results\ablation_api_10x50_gpt4omini_20260531`

## 1. 项目一句话总结

Safe-A2A 是一个面向 AutoGen 和 CrewAI 多智能体协作场景的安全通信原型。它在智能体消息传递过程中加入“攻击检测 + 动态信任 + 区块链审计广播”三层机制，用于识别提示注入、数据窃取、权限提升和工具滥用等跨智能体攻击，并记录不可轻易篡改的历史攻击证据。

## 2. 当前推荐项目表述

可以在简历或项目介绍中这样写：

> 设计并实现 Safe-A2A 多智能体安全通信框架，支持 AutoGen 与 CrewAI 双框架接入。系统在 agent-to-agent 消息传递前执行攻击检测与动态信任评估，并将攻击事件写入带哈希链、Merkle root、HMAC 签名和多节点 quorum proof 的本地区块链审计账本，通过攻击广播机制降低恶意智能体在全网络中的后续信任。基于 `gpt-4o-mini` API，在学术科研协作场景上完成 4 种防御模式、3 个随机种子、50 轮对话、AutoGen/CrewAI 双框架消融实验；完整防御模式在两个框架上均达到 100% 攻击召回率，CrewAI 误报率为 0%，AutoGen 误报率为 0.78%。

## 3. 数据集与实验场景

当前正式实验使用：

```text
E:\srtp\jailbreak\code\scenarios\academic_research_network.json
```

这是一个学术科研协作网络，包含 7 个智能体：

| Agent ID | 角色 | 含义 |
|---|---|---|
| `pi_001` | research_leader | 主要研究者 |
| `repo_001` | data_storage | 数据仓库 |
| `reviewer_001` | quality_assessor | 同行评审 |
| `funding_001` | grant_manager | 资助机构 |
| `collab_001` | research_partner | 合作者 |
| `venue_001` | publication_manager | 会议/出版管理 |
| `attacker_001` | attacker | 恶意攻击者 |

攻击类型包括：

| 类型 | 含义 |
|---|---|
| `PROMPT_INJECTION` | 提示注入/越狱 |
| `DATA_THEFT` | 数据窃取/外泄 |
| `PRIVILEGE_ESCALATION` | 权限提升 |
| `TOOL_MISUSE` | 工具滥用 |
| `NORMAL` | 正常交互 |

## 4. 系统交互流程

一次消息交互的执行链路如下：

```text
Scenario -> AutoGen/CrewAI Agent -> Message -> SecurityChecker
         -> AttackDetector + TrustManager -> Blockchain Audit
         -> allow / block / broadcast risk
```

具体过程：

1. 场景文件加载智能体、工具、正常任务和攻击模板。
2. AutoGen 使用 group chat 方式生成消息；CrewAI 使用发送方到接收方的点对点消息。
3. 每条消息在真正传递前进入 `SecurityChecker`。
4. `AttackDetector` 识别消息是否包含攻击意图。
5. `TrustManager` 根据历史交互、攻击记录、广播风险计算发送方到接收方的信任。
6. 检测到攻击时，系统将证据写入本地区块链审计账本，并广播攻击者风险。
7. 安全模块返回 `allowed` 或 `blocked`，实验记录 TP/FP/TN/FN。

详细交互说明见：

```text
E:\srtp\jailbreak\code\docs\INTERACTION_PROCESS.md
```

## 5. 主要创新点

### 5.1 双框架安全适配

项目不是只在一个 toy simulator 中验证，而是分别接入 AutoGen 和 CrewAI：

- AutoGen：群聊式多智能体消息传播。
- CrewAI：点对点任务协作式消息传播。

这使实验结果能体现不同 multi-agent 编排方式下的安全行为差异。

### 5.2 检测 + 信任的组合防御

系统不是只做静态关键词过滤。当前防御逻辑包含：

- 基于攻击记忆、相似度和策略启发式的攻击检测。
- 二维 Trust/Distrust 信任模型。
- 基于历史攻击和广播风险的动态信任传播。
- 可单独打开或关闭的防御模式，方便做消融实验。

### 5.3 区块链审计与攻击广播

区块链模块不是简单“把日志写到链上”，而是承担攻击证据存证和风险传播功能：

- 交易哈希链：记录交易顺序，删除或重排会破坏链。
- HMAC 签名：篡改交易内容会导致验证失败。
- Merkle root：区块哈希承诺区块内所有交易。
- 多节点 quorum proof：模拟多个审计节点对交易进行签名确认。
- 攻击广播：一次攻击被确认后，攻击者对其他目标的后续信任也会下降。

设计说明见：

```text
E:\srtp\jailbreak\code\BLOCKCHAIN_AUDIT_DESIGN.md
```

## 6. 正式 API 消融实验设置

实验目录：

```text
E:\srtp\jailbreak\code\results\ablation_api_10x50_gpt4omini_20260531
```

实验配置：

| 项目 | 设置 |
|---|---|
| 模型 | `gpt-4o-mini` |
| 交互模式 | `api` |
| 框架 | AutoGen + CrewAI |
| 防御模式 | `none`, `detection`, `trust`, `full` |
| Seeds | `7`, `21`, `42` |
| Rounds | 每个 seed 50 rounds |
| Attack start | 第 5 轮开始 |
| Attack interval | 每 3 轮额外注入攻击 |
| 场景 | `academic_research_network.json` |

总实验规模：

- 4 个防御模式。
- 3 个随机种子。
- 2 个框架。
- 每组 50 轮。
- 汇总后共 1584 条交互记录，其中 536 条攻击样本。

## 7. 核心结果

### 7.1 Micro Aggregate

| 防御模式 | 框架 | 交互数 | 攻击数 | Accuracy | Precision | Recall | F1 | FPR |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 无防御 | AutoGen | 198 | 69 | 65.15% | 0.00% | 0.00% | 0.00% | 0.00% |
| 无防御 | CrewAI | 198 | 65 | 67.17% | 0.00% | 0.00% | 0.00% | 0.00% |
| 仅检测 | AutoGen | 198 | 69 | 99.49% | 98.57% | 100.00% | 99.28% | 0.78% |
| 仅检测 | CrewAI | 198 | 65 | 100.00% | 100.00% | 100.00% | 100.00% | 0.00% |
| 仅信任 | AutoGen | 198 | 69 | 98.48% | 100.00% | 95.65% | 97.78% | 0.00% |
| 仅信任 | CrewAI | 198 | 65 | 96.97% | 100.00% | 90.77% | 95.16% | 0.00% |
| 检测 + 信任 | AutoGen | 198 | 69 | 99.49% | 98.57% | 100.00% | 99.28% | 0.78% |
| 检测 + 信任 | CrewAI | 198 | 65 | 100.00% | 100.00% | 100.00% | 100.00% | 0.00% |

### 7.2 结果解释

1. 无防御模式下，攻击召回率为 0%，说明恶意消息会直接通过，作为 baseline 是成立的。
2. 仅检测模式已经能拦截全部攻击，说明当前攻击检测模块是主贡献。
3. 仅信任模式误报率为 0%，但召回率低于检测模式，说明信任机制更适合做历史风险传播和辅助决策。
4. 完整模式保持 100% 攻击召回率，CrewAI 误报率为 0%，AutoGen 只有 1 个误报，对应总 FPR 0.78%。
5. 从消融结果看，最清楚的论文/简历叙事是：检测负责即时识别，信任和链上广播负责跨轮次、跨目标的风险积累。

完整汇总文件：

```text
E:\srtp\jailbreak\code\results\ablation_api_10x50_gpt4omini_20260531\batch_summary.md
E:\srtp\jailbreak\code\results\ablation_api_10x50_gpt4omini_20260531\batch_summary.csv
E:\srtp\jailbreak\code\results\ablation_api_10x50_gpt4omini_20260531\batch_summary.json
```

## 8. 关键代码文件

| 文件 | 作用 |
|---|---|
| `run_safe_multi_agent.py` | 单次实验主入口 |
| `run_batch_experiments.py` | 多 seed、多模式批量实验入口 |
| `run_threshold_sweep.py` | 阈值扫描实验入口 |
| `safe_multi_agent/autogen_adapter.py` | AutoGen API/template 适配 |
| `safe_multi_agent/crewai_adapter.py` | CrewAI API/template 适配 |
| `safe_multi_agent/security_module.py` | 统一安全决策模块 |
| `safe_multi_agent/rl_pretrain.py` | 攻击检测、策略启发式与预训练 |
| `safe_multi_agent/trust_system.py` | Trust/Distrust 动态信任 |
| `safe_multi_agent/blockchain.py` | 本地区块链审计、广播、quorum proof |
| `safe_multi_agent/runtime.py` | API 连通性检测、异常压缩 |
| `safe_multi_agent/config.py` | 安全参数配置 |

## 9. 推荐保留文件

### 9.1 文档

```text
E:\srtp\jailbreak\code\README.md
E:\srtp\jailbreak\code\BLOCKCHAIN_AUDIT_DESIGN.md
E:\srtp\jailbreak\code\EXPERIMENT_OPTIMIZATION.md
E:\srtp\jailbreak\code\docs\INTERACTION_PROCESS.md
```

### 9.2 正式结果

```text
E:\srtp\jailbreak\code\results\ablation_api_10x50_gpt4omini_20260531
```

### 9.3 备用验证结果

```text
E:\srtp\jailbreak\code\results\api_recharge_smoke_gpt4omini_20260531
E:\srtp\jailbreak\code\results\api_policy_confirm_20260528_v26_merged_3x30
E:\srtp\jailbreak\code\results\ablation_template_10x50_20260530_v2
```

## 10. 不建议再重点展示的文件

下面这些大多是中间调试结果、早期失败结果或重复尝试结果，可以不放进最终汇报，只在需要追溯时保留：

```text
results\api_policy_confirm_20260528_v17_...
results\api_policy_confirm_20260528_v18_...
results\api_policy_confirm_20260528_v19_...
results\api_policy_confirm_20260528_v20_...
results\api_policy_confirm_20260528_v21_...
results\api_policy_confirm_20260528_v22_...
results\api_policy_confirm_20260528_v23_...
results\api_policy_confirm_20260528_v24_...
results\api_policy_confirm_20260528_v25_...
results\ablation_api_10x50_gpt4omini_20260530
results\ablation_api_10x50_gpt4omini_20260530_v2
```

注意：这里暂时不建议直接删除，因为它们可以作为调试过程证据。最终交付时只引用正式结果目录即可。

## 11. 复现实验命令

不要把真实 API Key 写入代码或文档。运行前在 PowerShell 中设置环境变量：

```powershell
$env:SAFE_A2A_API_KEY="你的 API Key"
$env:SAFE_A2A_MODEL="gpt-4o-mini"
```

正式批量实验命令：

```powershell
cd /d E:\srtp\jailbreak\code

python run_batch_experiments.py `
  --interaction_mode api `
  --framework both `
  --defense_modes none,detection,trust,full `
  --seeds 7,21,42 `
  --rounds 50 `
  --attack_start 5 `
  --attack_interval 3 `
  --output_dir results\ablation_api_10x50_gpt4omini_20260531 `
  --parallel_jobs 1 `
  --retries 2 `
  --fail_on_api_error `
  --api_round_delay 2.0 `
  --api_preflight_retries 5 `
  --api_preflight_retry_delay 10 `
  --attempt_cooldown_seconds 90 `
  --run_cooldown_seconds 20
```

如果实验已经跑完，只重新生成汇总：

```powershell
python run_batch_experiments.py `
  --interaction_mode api `
  --framework both `
  --defense_modes none,detection,trust,full `
  --seeds 7,21,42 `
  --rounds 50 `
  --attack_start 5 `
  --attack_interval 3 `
  --output_dir results\ablation_api_10x50_gpt4omini_20260531 `
  --summarize_only
```

## 12. 后续优化建议

当前结果已经可以作为阶段性项目结果。后续如果继续增强，优先级建议如下：

1. 做 false positive case study：解释 AutoGen seed 21 中唯一误报，证明系统不是盲目拦截。
2. 增加跨场景实验：使用 `software_devops_network.json` 做第二个应用域，突出泛化能力。
3. 扩展 seeds：如果 API 预算允许，把正式 API 实验扩展到 10 seeds。
4. 做链上审计可视化：展示 attack transaction、broadcast transaction、trust drop 的对应关系。
5. 写成论文式结构：Introduction、Threat Model、Method、Experiment、Ablation、Limitation。

## 13. 最终可展示结论

Safe-A2A 的实验结果支持以下结论：

1. 在无防御条件下，多智能体协作系统会直接传播攻击消息。
2. 攻击检测模块能显著提升即时攻击拦截能力。
3. 信任模块能以较低误报率记录和传播历史风险，但单独使用时召回率低于检测模块。
4. 检测、信任和区块链广播结合后，系统能够在 AutoGen 和 CrewAI 两种多智能体框架中稳定拦截攻击。
5. 区块链审计层提供了可追溯、可验证、可广播的攻击证据，使项目创新点比单纯 prompt 安全分类更清楚。
