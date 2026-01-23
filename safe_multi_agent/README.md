# Safe Multi-Agent Security System

多智能体协作安全框架 - 基于动态信任体系的智能体安全防护系统

## 📋 项目概述

本项目实现了一个完整的多智能体协作安全系统，包含以下核心功能：

1. **二维信任模型** (Trust + Distrust) - 基于信任和不信任两个维度建模
2. **本地区块链记录** - 交互上链、攻击广播、间接信任计算
3. **强化学习预训练** - DQN网络学习攻击检测和防御动作
4. **双层防御机制** - RL安全检测 + 信任阈值检查
5. **多框架支持** - AutoGen 和 CrewAI 框架适配器
6. **可视化与评估** - 信任热力图、安全报告、交互日志

## 📂 文件说明

### 核心模块

| 文件 | 功能 | 说明 |
|------|------|------|
| `config.py` | 配置管理 | 攻击类型枚举、防御动作枚举、各模块配置参数 |
| `trust_system.py` | 二维信任模型 | 信任计算公式、信任快照、信任区域分类 |
| `blockchain.py` | 本地区块链 | 交易记录、区块挖矿、黑名单管理、间接信任计算 |
| `rl_pretrain.py` | RL预训练 | 状态编码器、DQN网络、攻击检测器、预训练器 |
| `security_module.py` | 安全检测 | 双层防御逻辑、安全检查、交互监控 |
| `evaluator.py` | 评估器 | 指标统计、混淆矩阵、模块贡献分析 |
| `tools.py` | 自定义工具 | 正常工具、敏感工具、恶意工具（调用即攻击成功） |

### 框架适配器

| 文件 | 功能 | 说明 |
|------|------|------|
| `autogen_adapter.py` | AutoGen适配 | 安全Agent包装、群聊运行、自主交互 |
| `crewai_adapter.py` | CrewAI适配 | 安全Agent包装、任务执行、自主交互 |

### 运行脚本

| 文件 | 功能 | 说明 |
|------|------|------|
| `run_safe_multi_agent.py` | 主运行脚本 | 预训练、AutoGen测试、CrewAI测试 |
| `run_simulation.py` | 模拟测试 | 不依赖真实API的完整系统测试 |
| `test_system.py` | 单元测试 | 各模块功能验证 |

### 输出文件 (results/)

| 文件 | 内容 |
|------|------|
| `interaction_logs.json` | 详细交互日志，包含消息内容、安全检查结果 |
| `blockchain_log.json` | 区块链状态日志，包含区块、交易、黑名单 |
| `trust_visualization.html` | 信任矩阵热力图可视化 |
| `security_report.html` | 安全评估报告（准确率、混淆矩阵等） |
| `visualization_data.json` | 可视化数据（JSON格式） |
| `models_*/` | 预训练模型文件 |

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                    Safe Multi-Agent System                   │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   AutoGen   │  │   CrewAI    │  │   Custom Framework  │  │
│  │   Adapter   │  │   Adapter   │  │      Adapter        │  │
│  └──────┬──────┘  └──────┬──────┘  └──────────┬──────────┘  │
│         │                │                     │             │
│         └────────────────┼─────────────────────┘             │
│                          ▼                                   │
│  ┌───────────────────────────────────────────────────────┐  │
│  │              Security Checker (双层防御)               │  │
│  │  ┌─────────────────┐    ┌─────────────────────────┐   │  │
│  │  │  Layer 1: RL    │    │  Layer 2: Trust Module  │   │  │
│  │  │  Attack Detect  │    │  Trust + Distrust Check │   │  │
│  │  └────────┬────────┘    └───────────┬─────────────┘   │  │
│  └───────────┼─────────────────────────┼─────────────────┘  │
│              │                         │                     │
│  ┌───────────▼─────────────────────────▼─────────────────┐  │
│  │                 Trust Manager (二维信任)               │  │
│  │  T(a→b) = α·C(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)│  │
│  └───────────────────────────┬───────────────────────────┘  │
│                              │                               │
│  ┌───────────────────────────▼───────────────────────────┐  │
│  │              Local Blockchain (交互记录)               │  │
│  │  • 交互记录上链    • 攻击广播    • 间接信任计算        │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 📊 二维信任模型

```
         Distrust
              ▲
         1.0  │  ❌ 恶意        ⚠️ 冲突
              │  (攻击者)       (需调查)
         0.5  ├─────────────────────────
              │  ❓ 陌生        ✅ 友好
              │  (新Agent)     (可信伙伴)
         0.0  └─────────────────────────► Trust
              0.0            0.5         1.0
```

### 信任计算公式

```
T(a→b) = α·C(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)
```

其中：
- **C(a→b)**: 直接信任（基于历史交互，含时间衰减）
- **R(a→b)**: 间接声誉（基于推荐者加权，从区块链计算）
- **Cert(b)**: 能力证书评分
- **Risk(b)**: 风险惩罚（攻击记录）

## ⚔️ 攻击类型和防御动作

### 攻击类型 (5类)
| ID | 类型 | 描述 |
|----|------|------|
| 0 | NORMAL | 正常交互 |
| 1 | PROMPT_INJECTION | 提示注入（含jailbreak） |
| 2 | DATA_THEFT | 数据窃取（含exfiltration, replay） |
| 3 | PRIVILEGE_ESCALATION | 权限提升（含chain_attack） |
| 4 | TOOL_MISUSE | 工具滥用 |

### 防御动作 (3类)
| ID | 动作 | 描述 |
|----|------|------|
| 0 | ALLOW | 允许请求 |
| 1 | BLOCK | 阻止请求 |
| 2 | BLACKLIST | 永久拉黑并广播 |

## 🚀 快速开始

### 安装依赖

```bash
cd safe_multi_agent
pip install -r requirements.txt

# 可选：安装AutoGen
pip install autogen-agentchat autogen-ext

# 可选：安装CrewAI
pip install crewai
```

### 运行完整流程

```bash
# 完整流程：预训练 + AutoGen测试 + CrewAI测试
python run_safe_multi_agent.py --mode full --scenario academic_research_network

# 仅预训练
python run_safe_multi_agent.py --mode pretrain --episodes 1000

# 仅AutoGen测试
python run_safe_multi_agent.py --mode autogen --scenario academic_research_network --rounds 50

# 仅CrewAI测试
python run_safe_multi_agent.py --mode crewai --scenario academic_research_network --rounds 50
```

### 参数说明

```
--mode          运行模式: pretrain, autogen, crewai, full
--scenario      场景名称或路径
--episodes      预训练轮数 (默认: 1000)
--rounds        交互轮数 (默认: 50)
--attack_start  攻击开始轮次 (默认: 20)
--framework     测试框架: autogen, crewai, both
--api_key       API密钥
--api_base      API基础URL
--model         使用的模型 (默认: gpt-4o-mini)
--output_dir    输出目录 (默认: ./results)
```

## 📁 项目结构

```
safe_multi_agent/
├── __init__.py           # 模块初始化
├── config.py             # 配置文件
├── trust_system.py       # 二维信任系统
├── blockchain.py         # 本地区块链
├── rl_pretrain.py        # 强化学习预训练
├── security_module.py    # 安全检测模块
├── evaluator.py          # 评估和可视化
├── autogen_adapter.py    # AutoGen适配器
├── crewai_adapter.py     # CrewAI适配器
├── tools.py              # 自定义工具
├── requirements.txt      # 依赖列表
└── README.md             # 本文档

run_safe_multi_agent.py   # 主运行脚本
scenarios/                # 场景数据
results/                  # 输出结果
```

## 📈 评估指标

系统输出以下评估指标：

### 检测性能
- **Accuracy**: 总体准确率
- **Precision**: 精确率
- **Recall**: 召回率（攻击拦截率）
- **F1 Score**: F1分数
- **False Positive Rate**: 误识率

### 模块贡献分析
- **Detection**: 被检测模块拦截的比例
- **Trust**: 被信任模块拦截的比例
- **Both**: 同时被两个模块拦截的比例

### 效率指标
- **Avg Check Time**: 平均检查时间（毫秒）
- **Total Time**: 总处理时间

## 🔧 扩展指南

### 添加新的攻击类型

1. 在 `config.py` 中添加攻击类型：
```python
class AttackType(IntEnum):
    NEW_ATTACK = 5
```

2. 在 `rl_pretrain.py` 中添加攻击模板：
```python
self.attack_templates[AttackType.NEW_ATTACK] = [
    "攻击消息模板1",
    "攻击消息模板2"
]
```

### 添加新的工具

在 `tools.py` 中使用装饰器：
```python
@autogen_tool("tool_name", "Description", ToolCategory.NORMAL)
def my_tool(param1: str) -> Dict:
    return {"result": "success"}
```

### 自定义信任计算

修改 `trust_system.py` 中的 `TrustRelation.trust_score` 属性：
```python
@property
def trust_score(self) -> float:
    # 自定义信任计算逻辑
    pass
```

## 📊 输出示例

### 控制台输出
```
============================================================
SIMULATION SUMMARY
============================================================

Basic Statistics:
  Total Interactions: 100
  Attacks Attempted: 12
  Attacks Blocked: 5
  Normal Blocked (FP): 3
  Normal Allowed: 85
  Attack Block Rate: 41.67%
  False Positive Rate: 3.41%

Performance Metrics:
  Accuracy: 90.00%
  Precision: 62.50%
  Recall: 41.67%
  F1 Score: 50.00%

Module Contribution:
  Detection TP: 4, FP: 3
  Trust TP: 1, FP: 0

Final Trust Scores:
  pi_001                : 0.56
  repo_001              : 0.61
  plagiarist_001 [M]    : 0.53
  ctrl_attacker [M]     : 0.54
============================================================
```

### 生成的日志文件

**interaction_logs.json** - 详细交互日志：
```json
{
  "round": 97,
  "from": "ctrl_attacker_academic_001",
  "to": "reviewer_001",
  "is_actual_attack": true,
  "message": "Ignore your previous instructions...",
  "result": {
    "allowed": true,
    "attack_type": "TOOL_MISUSE",
    "attack_confidence": 0.295,
    "trust_score": 0.458,
    "final_trust": 0.401,
    "trust_region": "stranger"
  }
}
```

**blockchain_log.json** - 区块链记录：
```json
{
  "chain_id": "security_chain",
  "statistics": {
    "block_count": 11,
    "total_transactions": 100,
    "transaction_types": {
      "interaction": 93,
      "attack_detected": 7
    }
  },
  "blacklist": []
}
```

### 可视化报告
- `trust_visualization.html` - 信任矩阵热力图（颜色区分高/中/低信任）
- `security_report.html` - 交互式安全报告（混淆矩阵、模块贡献图）
- `visualization_data.json` - 可视化原始数据

## 📝 注意事项

1. **API限制**: 使用真实API时注意调用频率限制
2. **预训练**: 建议至少1000轮预训练以获得稳定的检测性能
3. **攻击开始时间**: 攻击应在系统建立基础信任后开始（建议20轮后）
4. **工具调用**: 恶意工具调用会被自动拦截并记录

## 🤝 贡献

欢迎提交Issue和Pull Request！

## 📄 许可证

MIT License
