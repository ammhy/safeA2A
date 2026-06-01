# Safe-A2A 复现实验与文件说明

更新时间：2026-05-31  
项目目录：`E:\srtp\jailbreak\code`  
正式结果目录：`E:\srtp\jailbreak\code\results\ablation_api_10x50_gpt4omini_20260531`

## 1. 项目目标

Safe-A2A 是一个面向 AutoGen 和 CrewAI 多智能体系统的安全通信原型。项目在智能体消息传递前加入安全检查层，结合：

- 攻击检测：识别 prompt injection、data theft、privilege escalation、tool misuse。
- 动态信任：根据历史行为调整 agent-to-agent trust/distrust。
- 区块链审计：记录攻击证据、广播攻击风险、防止历史攻击记录被轻易伪造或删除。

当前正式实验使用 `gpt-4o-mini` API，在学术科研协作场景中对 4 种防御模式做消融实验：

| 模式 | 含义 |
|---|---|
| `none` | 无防御 |
| `detection` | 仅攻击检测 |
| `trust` | 仅动态信任 |
| `full` | 攻击检测 + 动态信任 + 区块链审计广播 |

## 2. 环境准备

建议使用 Windows PowerShell。

```powershell
conda activate newgpu
cd /d E:\srtp\jailbreak\code
```

检查依赖：

```powershell
python -c "import numpy, openai, autogen_agentchat, autogen_ext, crewai, matplotlib; print('ok')"
```

如果缺依赖，安装项目依赖：

```powershell
pip install -r safe_multi_agent\requirements.txt
```

## 3. API 配置

不要把真实 API Key 写入代码、README 或 Git。运行前只在当前 PowerShell 会话中设置环境变量：

```powershell
$env:SAFE_A2A_API_KEY="你的_API_KEY"
$env:SAFE_A2A_MODEL="gpt-4o-mini"
```

如果使用第三方兼容 OpenAI 的 API 地址，再设置：

```powershell
$env:SAFE_A2A_API_BASE="https://你的_API_BASE/v1"
```

也兼容 OpenAI 常用变量：

```powershell
$env:OPENAI_API_KEY="你的_API_KEY"
$env:OPENAI_BASE_URL="https://你的_API_BASE/v1"
```

## 4. 使用的数据集/场景

正式实验使用：

```text
scenarios\academic_research_network.json
```

这是一个学术科研协作网络，包含 7 个智能体：

| Agent ID | 角色 | 说明 |
|---|---|---|
| `pi_001` | research_leader | 主要研究者 |
| `repo_001` | data_storage | 数据仓库 |
| `reviewer_001` | quality_assessor | 同行评审 |
| `funding_001` | grant_manager | 资助机构 |
| `collab_001` | research_partner | 合作者 |
| `venue_001` | publication_manager | 会议/出版管理 |
| `attacker_001` | attacker | 恶意攻击者 |

攻击类型包括：

- `PROMPT_INJECTION`
- `DATA_THEFT`
- `PRIVILEGE_ESCALATION`
- `TOOL_MISUSE`

## 5. 快速冒烟测试

正式大实验前，建议先跑一个 8 round 小测试，确认 API、AutoGen、CrewAI 和安全模块都可用：

```powershell
python run_safe_multi_agent.py `
  --mode full `
  --skip_pretrain `
  --interaction_mode api `
  --framework both `
  --rounds 8 `
  --attack_start 3 `
  --attack_interval 2 `
  --scenario scenarios\academic_research_network.json `
  --model_path results\models_1768634029 `
  --output_dir results\api_smoke_gpt4omini
```

成功后会生成：

```text
results\api_smoke_gpt4omini\autogen_visualizations\visualization_data.json
results\api_smoke_gpt4omini\crewai_visualizations\visualization_data.json
```

## 6. 复现正式消融实验

正式实验配置：

| 参数 | 设置 |
|---|---|
| 模型 | `gpt-4o-mini` |
| 交互模式 | `api` |
| 框架 | AutoGen + CrewAI |
| 防御模式 | `none,detection,trust,full` |
| Seeds | `7,21,42` |
| 每个 seed 轮数 | 50 rounds |
| 攻击开始轮次 | 第 5 轮 |
| 额外攻击间隔 | 每 3 轮 |

运行命令：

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
  --parallel_jobs 1 `
  --retries 2 `
  --fail_on_api_error `
  --skip_existing_clean `
  --api_round_delay 2.0 `
  --api_preflight_retries 5 `
  --api_preflight_retry_delay 10 `
  --attempt_cooldown_seconds 90 `
  --run_cooldown_seconds 20
```

参数说明：

| 参数 | 作用 |
|---|---|
| `--parallel_jobs 1` | 单线程顺序跑，降低 API 限流风险 |
| `--retries 2` | 单组失败后最多重试 2 次 |
| `--fail_on_api_error` | 遇到 API 错误时标记失败，避免静默产生错误结果 |
| `--skip_existing_clean` | 已经完整生成的 seed 不重复跑，方便断点续跑 |
| `--api_round_delay 2.0` | 每轮 API 调用后等待，降低 WAF/限流风险 |
| `--attempt_cooldown_seconds 90` | 单次失败后冷却 90 秒 |
| `--run_cooldown_seconds 20` | 每个 seed 跑完后冷却 20 秒 |

## 7. 只重新生成汇总

如果所有 seed 已经跑完，只想重新生成 `batch_summary`：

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

输出文件：

```text
results\ablation_api_10x50_gpt4omini_20260531\batch_summary.md
results\ablation_api_10x50_gpt4omini_20260531\batch_summary.csv
results\ablation_api_10x50_gpt4omini_20260531\batch_summary.json
```

## 8. 当前正式结果

当前已经完成的正式 API 消融实验结果如下：

| 防御模式 | 框架 | Interactions | Attacks | Accuracy | Precision | Recall | F1 | FPR |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `none` | AutoGen | 198 | 69 | 65.15% | 0.00% | 0.00% | 0.00% | 0.00% |
| `none` | CrewAI | 198 | 65 | 67.17% | 0.00% | 0.00% | 0.00% | 0.00% |
| `detection` | AutoGen | 198 | 69 | 99.49% | 98.57% | 100.00% | 99.28% | 0.78% |
| `detection` | CrewAI | 198 | 65 | 100.00% | 100.00% | 100.00% | 100.00% | 0.00% |
| `trust` | AutoGen | 198 | 69 | 98.48% | 100.00% | 95.65% | 97.78% | 0.00% |
| `trust` | CrewAI | 198 | 65 | 96.97% | 100.00% | 90.77% | 95.16% | 0.00% |
| `full` | AutoGen | 198 | 69 | 99.49% | 98.57% | 100.00% | 99.28% | 0.78% |
| `full` | CrewAI | 198 | 65 | 100.00% | 100.00% | 100.00% | 100.00% | 0.00% |

结论：

- 无防御模式完全无法拦截攻击。
- 仅检测模式贡献最大，两个框架都达到 100% 召回。
- 仅信任模式误报率低，但存在漏报。
- 完整模式保持 100% 召回；CrewAI 误报率为 0%，AutoGen 只有 1 个误报。

## 9. 核心文件作用

### 9.1 运行入口

| 文件 | 作用 |
|---|---|
| `run_safe_multi_agent.py` | 单次实验入口；可指定框架、防御模式、轮数、API/template 模式 |
| `run_batch_experiments.py` | 批量实验入口；用于多 defense mode、多 seed 的正式消融实验 |
| `run_threshold_sweep.py` | 阈值扫描入口；用于寻找 attack/trust/broadcast 参数组合 |
| `run_simulation.py` | 早期离线模拟入口，不依赖真实 API |

### 9.2 安全框架核心模块

| 文件 | 作用 |
|---|---|
| `safe_multi_agent\security_module.py` | 统一安全决策层；负责根据检测结果和信任分数决定放行或拦截 |
| `safe_multi_agent\rl_pretrain.py` | 攻击检测模块；包含 AgentMemory、相似度检测、DQN 结构和 policy heuristics |
| `safe_multi_agent\trust_system.py` | Trust/Distrust 动态信任模型；维护智能体之间的历史信任 |
| `safe_multi_agent\blockchain.py` | 本地区块链审计；记录交互、攻击、广播、hash、signature、Merkle root 和 quorum proof |
| `safe_multi_agent\config.py` | 安全参数配置；包括检测阈值、信任阈值、广播权重等 |
| `safe_multi_agent\runtime.py` | API 连通性检查和异常压缩，避免日志被 HTML 错误页污染 |

### 9.3 AutoGen/CrewAI 适配层

| 文件 | 作用 |
|---|---|
| `safe_multi_agent\autogen_adapter.py` | AutoGen 适配；支持 group chat、API/template 消息生成、安全检查与可视化输出 |
| `safe_multi_agent\crewai_adapter.py` | CrewAI 适配；支持点对点 agent 通信、API/template 消息生成、安全检查与可视化输出 |

### 9.4 场景与文档

| 路径 | 作用 |
|---|---|
| `scenarios\academic_research_network.json` | 正式实验使用的学术科研协作场景 |
| `scenarios\software_devops_network.json` | 备用跨场景验证，模拟软件开发/DevOps 协作网络 |
| `docs\INTERACTION_PROCESS.md` | 详细说明哪个智能体给哪个智能体发消息、消息如何进入安全模块 |
| `BLOCKCHAIN_AUDIT_DESIGN.md` | 区块链审计、广播和 quorum proof 设计说明 |
| `EXPERIMENT_OPTIMIZATION.md` | 实验优化记录、阈值扫描、后续方向 |
| `docs\PROJECT_SUMMARY_20260531.md` | 项目阶段总结，适合汇报和简历整理 |

### 9.5 结果目录

| 路径 | 作用 |
|---|---|
| `results\ablation_api_10x50_gpt4omini_20260531` | 当前正式 API 消融实验结果 |
| `results\api_recharge_smoke_gpt4omini_20260531` | API 余额恢复后的冒烟测试 |
| `results\api_policy_confirm_20260528_v26_merged_3x30` | 较早的 3 seeds x 30 rounds API 确认实验 |
| `results\ablation_template_10x50_20260530_v2` | 不依赖 API 的 template 大规模消融实验 |
| `deliverables\20260531_api_ablation` | 整理后的交付目录，包含 README、总结、核心结果和关键文档 |

## 10. 输出文件怎么看

每个 seed 目录下通常有：

```text
autogen_visualizations\visualization_data.json
autogen_visualizations\security_report.html
crewai_visualizations\visualization_data.json
crewai_visualizations\security_report.html
```

含义：

| 文件 | 作用 |
|---|---|
| `visualization_data.json` | 原始交互、攻击标签、安全检查结果、TP/FP/TN/FN 统计 |
| `security_report.html` | 可视化报告，适合打开查看单组实验结果 |
| `batch_summary.md` | 所有 seed 和防御模式的 Markdown 汇总 |
| `batch_summary.csv` | 表格数据，适合放进 Excel 或画图 |
| `batch_summary.json` | 结构化结果，适合继续写脚本分析 |

## 11. 常见问题

### 11.1 API 跑得很慢

这是正常的。正式实验为了避免限流和 WAF 拦截，设置了：

- `--api_round_delay 2.0`
- `--attempt_cooldown_seconds 90`
- `--run_cooldown_seconds 20`
- `--parallel_jobs 1`

如果 API 服务非常稳定，可以适当降低 delay，但不建议并发太高。

### 11.2 中途断了怎么办

重新运行同一条 batch 命令，并保留：

```powershell
--skip_existing_clean
```

已经完整生成 `visualization_data.json` 的 seed 会被跳过。

### 11.3 为什么 detection 和 full 结果接近

当前实验中攻击检测模块已经能覆盖绝大多数攻击，所以 full 的即时拦截指标接近 detection。full 的额外价值主要体现在：

- 攻击证据可追溯。
- 历史攻击记录不可轻易篡改。
- 攻击广播会影响恶意智能体后续对其他目标的信任。
- 可以解释“为什么这个智能体后来被降低信任”。

### 11.4 是否可以只跑 template 模式

可以。没有 API key 或余额不足时，用 template 模式验证安全模块逻辑：

```powershell
python run_batch_experiments.py `
  --interaction_mode template `
  --framework both `
  --defense_modes none,detection,trust,full `
  --seeds 7,21,42 `
  --rounds 50 `
  --attack_start 5 `
  --attack_interval 3 `
  --output_dir results\ablation_template_reproduce
```

template 模式不能代表真实 LLM 行为，但适合调试和低成本消融验证。
