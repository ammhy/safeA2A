# Safe-A2A: 安全的Agent-to-Agent通信框架

Safe-A2A是一个用于保护多智能体系统免受恶意攻击的安全框架，结合了强化学习攻击检测、二维信任系统和本地区块链记录。

## 核心功能

- **RL攻击检测** - 基于记忆相似度匹配的攻击检测器
- **二维信任系统** - 独立追踪信任和不信任，支持快照历史
- **本地区块链** - 不可篡改的交互记录和间接信任计算
- **多框架支持** - 适配AutoGen和CrewAI

## 快速开始

```bash
# 1. 激活环境
conda activate newgpu

# 2. 预训练攻击检测器
python run_pretrain.py --scenario scenarios/academic_research_network.json

# 3. 运行真实API测试
python run_autogen_with_api.py --scenario academic_research_network --max_messages 30
```

## 项目结构

```
├── safe_multi_agent/           # 核心模块
│   ├── rl_pretrain.py          # RL预训练和攻击检测
│   ├── trust_system.py         # 二维信任系统
│   ├── blockchain.py           # 本地区块链
│   ├── security_module.py      # 安全检查器集成
│   ├── autogen_adapter.py      # AutoGen框架适配器
│   └── config.py               # 配置定义
├── scenarios/                   # 实验场景
├── results/                     # 实验结果和模型
├── docs/                        # 文档
│   └── EXPERIMENT_GUIDE.md     # 详细实验指南
├── run_pretrain.py             # 预训练脚本
├── run_simulation.py           # 模拟测试脚本
└── run_autogen_with_api.py     # 真实API测试脚本
```

## 实验指标

| 指标 | 最新结果 |
|------|----------|
| 准确率 | 100% |
| 召回率 | 100% |
| 误报率 | 0% |
| 攻击成功率 | 0% |

## 文档

- [实验指南](docs/EXPERIMENT_GUIDE.md) - 如何运行实验
- [信任系统计算](docs/trust_system/TRUST_CALCULATION.md) - 信任计算详解
- [系统架构](docs/SYSTEM_DOCUMENTATION.md) - 整体架构说明

## 技术栈

- Python 3.11+
- AutoGen 0.7+
- NumPy (纯NumPy实现的DQN)
