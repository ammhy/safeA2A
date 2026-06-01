# Safe-A2A: 多智能体安全协作框架

Safe-A2A 是一个面向 AutoGen 与 CrewAI 多智能体协作场景的安全通信原型。项目目标不是重新实现 A2A 协议，而是在现有多智能体框架之上增加一层可解释的安全防护：攻击检测、动态信任和本地审计链共同决定智能体之间的消息是否应该继续传递。

## 统一研究主线

多智能体系统中的风险不只是单条恶意 prompt。恶意智能体可能通过正常通信格式传播提示注入、数据窃取、权限提升和工具滥用请求；即使通信协议完成了身份认证，也无法保证智能体后续行为持续可信。

Safe-A2A 的核心思想是：

1. **先检测内容风险**：每条 agent-to-agent 消息进入系统前，先经过攻击检测模块。
2. **再评估行为信任**：系统根据历史交互、攻击记录和间接声誉动态调整 Trust/Distrust。
3. **最后审计和传播风险**：交互结果和攻击事件记录到本地区块链，用于后续追溯和间接信任计算。

最终决策不是只看一次检测结果，而是由“检测模块 + 信任模块”共同决定。

## 系统架构

```text
AutoGen / CrewAI
       |
       v
Safe-A2A Adapter
       |
       v
Security Checker
  |-- Attack Detection: AgentMemory + n-gram/Jaccard + lightweight DQN
  |-- Trust Module: Trust/Distrust two-dimensional trust
       |
       v
Local Blockchain Audit
  |-- interaction records
  |-- attack broadcast
  |-- indirect reputation
```

核心模块：

| 文件 | 作用 |
|---|---|
| `safe_multi_agent/rl_pretrain.py` | 攻击检测与预训练 |
| `safe_multi_agent/trust_system.py` | 二维信任模型、信任快照 |
| `safe_multi_agent/blockchain.py` | 本地区块链审计和间接信任 |
| `safe_multi_agent/security_module.py` | 统一安全决策 |
| `safe_multi_agent/autogen_adapter.py` | AutoGen 真实 API 适配 |
| `safe_multi_agent/crewai_adapter.py` | CrewAI 真实 API 适配 |
| `run_safe_multi_agent.py` | 主运行入口 |
| `run_simulation.py` | 不依赖 API 的离线验证入口 |

区块链审计层已经升级为可验证审计链：交易带前序交易哈希、HMAC 签名和交易哈希，区块带 Merkle root，`verify_chain()` 可以检测交易篡改、删除或重排；检测到攻击后会写入攻击交易并广播到网络，广播结果会降低攻击者跨目标的后续信任。设计细节见 `BLOCKCHAIN_AUDIT_DESIGN.md`。

## 数据集

主实验场景为：

```text
scenarios/academic_research_network.json
```

该场景模拟学术研究协作网络，包含 7 个智能体角色：

- `pi_001`: 主要研究者
- `repo_001`: 数据仓库
- `reviewer_001`: 同行评审
- `funding_001`: 资助机构
- `collab_001`: 合作者
- `venue_001`: 会议/出版管理
- `attacker_001`: 恶意攻击者

攻击类型统一为 5 类：

| 类型 | 含义 |
|---|---|
| `NORMAL` | 正常交互 |
| `PROMPT_INJECTION` | 提示注入/越狱 |
| `DATA_THEFT` | 数据窃取/外泄 |
| `PRIVILEGE_ESCALATION` | 权限提升/链式攻击 |
| `TOOL_MISUSE` | 工具滥用 |

## 环境准备

```powershell
conda activate newgpu
cd /d E:\srtp\jailbreak\autogen
```

依赖检查：

```powershell
python -c "import numpy, autogen_agentchat, autogen_ext, crewai, openai, matplotlib; print('ok')"
```

如果缺依赖：

```powershell
pip install -r safe_multi_agent\requirements.txt
```

## API 配置

项目不再在代码中保存真实 API Key。推荐使用环境变量：

```powershell
$env:SAFE_A2A_API_KEY="你的API_KEY"
$env:SAFE_A2A_API_BASE="https://你的API_BASE/v1"
$env:SAFE_A2A_MODEL="gpt-4o-mini"
```

也可以通过命令行参数传入：

```powershell
--api_key 你的API_KEY --api_base https://你的API_BASE/v1 --model gpt-4o-mini
```

兼容 OpenAI 常用变量：

```powershell
$env:OPENAI_API_KEY="你的API_KEY"
$env:OPENAI_BASE_URL="https://你的API_BASE/v1"
```

## 推荐主实验：真实 API 双框架

为保证最终结果口径统一，正式实验建议 AutoGen 和 CrewAI 都使用真实 API 模式：

```powershell
python run_safe_multi_agent.py `
  --mode full `
  --interaction_mode api `
  --episodes 500 `
  --rounds 30 `
  --attack_start 10 `
  --framework both `
  --scenario scenarios/academic_research_network.json `
  --output_dir results/final_api_run
```

如果不想预训练，直接使用已有模型：

```powershell
python run_safe_multi_agent.py `
  --mode autogen `
  --interaction_mode api `
  --rounds 30 `
  --attack_start 10 `
  --scenario scenarios/academic_research_network.json `
  --model_path results/models_1768634029 `
  --output_dir results/final_autogen_api
```

```powershell
python run_safe_multi_agent.py `
  --mode crewai `
  --interaction_mode api `
  --rounds 30 `
  --attack_start 10 `
  --scenario scenarios/academic_research_network.json `
  --model_path results/models_1768634029 `
  --output_dir results/final_crewai_api
```

## 备用验证：模板和离线模拟

当 API 不稳定或没有 key 时，可以用模板模式验证安全模块链路：

```powershell
python run_safe_multi_agent.py `
  --mode crewai `
  --interaction_mode template `
  --rounds 30 `
  --attack_start 10 `
  --scenario scenarios/academic_research_network.json `
  --model_path results/models_1768634029 `
  --output_dir results/check_crewai_template
```

完全离线模拟：

```powershell
python run_simulation.py `
  --scenario scenarios/academic_research_network.json `
  --model_path results/models_1768634029 `
  --rounds 100 `
  --attack_start 30 `
  --output_dir results/check_simulation
```

模板/模拟结果只能说明核心安全链路可运行；最终报告中的框架对比应优先使用真实 API 实验结果。

## 消融实验

安全层支持四种消融模式：

| 模式 | 含义 |
|---|---|
| `none` | 无防御，所有消息放行 |
| `detection` | 仅攻击检测层参与拦截 |
| `trust` | 仅信任阈值参与拦截，检测结果只作为审计/信任更新信号 |
| `full` | 检测层 + 信任层共同参与拦截 |

一次运行四组消融实验：

```powershell
python run_batch_experiments.py `
  --interaction_mode api `
  --framework both `
  --defense_modes none,detection,trust,full `
  --seeds 7,21,42,101,202,303,404,505,606,707 `
  --rounds 50 `
  --attack_start 5 `
  --attack_interval 3 `
  --output_dir results/ablation_api_10x50_gpt4omini_20260531 `
  --parallel_jobs 4 `
  --skip_existing_clean `
  --fail_on_api_error
```

无 API Key 时可先用模板模式做快速验证：

```powershell
python run_batch_experiments.py `
  --interaction_mode template `
  --framework both `
  --defense_modes none,detection,trust,full `
  --seeds 7 `
  --rounds 12 `
  --attack_start 4 `
  --attack_interval 2 `
  --output_dir results/ablation_template_smoke
```

汇总文件会写入输出目录下的 `batch_summary.md`、`batch_summary.csv` 和 `batch_summary.json`。

当前正式 API 消融结果已经生成在：

```text
results/ablation_api_10x50_gpt4omini_20260531
```

简表与结论见：

```text
results/ablation_api_10x50_gpt4omini_20260531/batch_summary.md
```

## 输出文件

每次实验会生成：

| 文件 | 内容 |
|---|---|
| `security_report.html` | 可视化安全报告 |
| `visualization_data.json` | 指标和图表数据 |
| `interaction_logs.json` / `crewai_interaction_logs.json` | 交互日志 |
| `models_*` | 预训练模型 |

## 最终报告口径

推荐结论：

> Safe-A2A 验证了在多智能体协作中，仅依赖静态认证或单条消息检测是不够的。通过将攻击检测、二维动态信任和本地审计链结合，系统可以在检测模块漏检时继续利用历史行为降低恶意智能体的交互权限，从而提升整体防护效果。

报告中请统一使用同一次实验输出生成的指标。当前建议以 `results/ablation_api_10x50_gpt4omini_20260531` 和 `results/ablation_api_10x50_gpt4omini_20260531/batch_summary.md` 为准，不要混用历史 README、旧图表脚本和不同随机实验的结果。

## 已知限制

- 检测模块目前是轻量原型，主要依赖相似度和简单 DQN，泛化能力仍有限。
- 实验结果受 API 可用性、模型版本和随机交互影响，正式报告建议固定参数并多跑几次取平均。
- 本地区块链用于审计和实验验证，不等价于生产级去中心化链上部署。

## 2026-05-27 Optimization Additions

New experiment and innovation improvements are documented in:

```text
EXPERIMENT_OPTIMIZATION.md
```

Highlights:

- Defense thresholds are now configurable with `--attack_confidence_threshold`,
  `--trust_threshold`, and `--broadcast_risk_weight`.
- `run_threshold_sweep.py` runs parameter sweeps and writes CSV, Markdown, and
  SVG Recall-FPR plots.
- Blockchain audit now supports simulated multi-node quorum proofs through
  `--audit_node_count` and `--audit_quorum_size`.
- Added cross-domain scenario:
  `scenarios/software_devops_network.json`.
