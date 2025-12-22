# Safe-A2A: 多智能体动态信任安全系统

基于区块链的多智能体安全协作平台，集成动态信任评估、多层安全防护和强化学习机制。

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                    场景编排层 (dataset_runner.py)                │
│         加载场景配置 → 创建智能体 → 调度A2A交互 → 导出结果        │
├─────────────────────────────────────────────────────────────────┤
│                    智能体决策层 (agent.py)                       │
│         AgentCard + 能力证书 + 自主决策(decide_next_action)      │
├───────────────────────┬─────────────────────────────────────────┤
│   信任与RL层          │              安全与A2A通信层             │
│  ┌─────────────────┐  │  ┌────────────────────────────────────┐ │
│  │ TrustManager    │  │  │ 输入过滤 → 语义检查 → 输出对齐     │ │
│  │ 四维度信任计算  │  │  │ A2A协议 + DID身份 + 服务注册      │ │
│  │ Q-Learning调整  │  │  │ 标准化消息格式 + 信任门控          │ │
│  └─────────────────┘  │  └────────────────────────────────────┘ │
├───────────────────────┴─────────────────────────────────────────┤
│                    区块链审计层 (blockchain/)                    │
│            交互存证 + 安全事件记录 + Merkle树验证                │
└─────────────────────────────────────────────────────────────────┘
```

## 核心功能

| 功能 | 说明 |
|------|------|
| **动态信任评估** | T = α·直接信任 + β·间接声誉 + γ·能力证书 - δ·风险惩罚 |
| **强化学习优化** | Q-Learning自适应调整信任策略，每个Agent独立学习 |
| **多层安全防护** | 输入过滤 + 语义检查 + 输出对齐 + 链式攻击检测 |
| **区块链存证** | 交互记录和安全事件不可篡改存储，支持审计追溯 |
| **A2A协议通信** | 标准化Agent间通信，DID身份验证，服务发现 |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 运行场景

```bash
# 运行智能家居场景
python dataset_runner.py --dataset data/scenarios/smart_home_iot.json

# 运行医疗协作场景
python dataset_runner.py --dataset data/scenarios/enhanced_healthcare.json

# 运行金融交易场景
python dataset_runner.py --dataset data/scenarios/financial_trading_network.json
```

### 3. 查看结果

```bash
python visualize.py --latest
```

## 项目结构

```
AgentScope/
├── agent.py                 # 智能体核心类
├── dataset_runner.py        # 主运行程序
├── agents/                  # 智能体模块
│   ├── agent_card.py        # Agent Card与能力证书
│   ├── agent_registry.py    # A2A注册中心
│   ├── trust_manager.py     # 信任计算引擎
│   └── trust_rl_agent.py    # RL信任调整
├── blockchain/              # 区块链存证
│   └── chain.py             # 区块链实现
├── security/                # 安全防护
│   ├── input_filter.py      # 输入过滤
│   └── multi_layer_security.py
├── protocols/               # A2A协议
│   ├── a2a_protocol.py      # 协议核心
│   ├── did_manager.py       # DID身份管理
│   └── service_registry.py  # 服务注册
├── rl_learning/             # 强化学习
│   └── rl_engine.py         # Q-Learning引擎
├── data/scenarios/          # 场景数据集
├── results/                 # 运行结果
└── utils/                   # 工具函数
```

## 场景数据集

| 场景 | 文件 | 智能体数 | 说明 |
|------|------|---------|------|
| **学术研究** | `academic_research_network.json` | 8 | 学术协作与知识产权保护（支持RL预训练） |
| 智能家居 | `smart_home_iot.json` | 12 | IoT设备协作与安全防护 |
| 医疗协作 | `enhanced_healthcare.json` | 9 | 多角色医疗诊疗流程 |
| 智慧城市 | `smart_city_infrastructure.json` | 10 | 城市基础设施协同 |
| 金融交易 | `financial_trading_network.json` | 9 | 自动化交易与风控 |
| 银行系统 | `banking_system.json` | 12 | 银行业务与反洗钱 |
| 空中交通 | `air_traffic_control.json` | 9 | 航空管制协调 |
| 工业控制 | `industrial_control_system.json` | 11 | 生产自动化安全 |
| 自动驾驶 | `autonomous_vehicle_network.json` | 10 | 车联网协作 |

> **推荐场景**: `academic_research_network.json` 包含完整的 RL 预训练配置和可控攻击者，适合进行防御实验。

## 核心运行流程

```
1. 加载场景 → 创建智能体 → 注册到A2A中心
                    ↓
2. 初始化信任关系 → 区分benign/attacker角色
                    ↓
3. A2A自主交互 → Agent决策 → 信任门控 → 执行交互
                    ↓
4. 更新信任值 → RL学习调整 → 风险惩罚
                    ↓
5. 区块链存证 → 导出结果 → 可视化分析
```

## 信任计算公式

```
T(a→b) = α·C(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)

其中：
- C(a→b): 直接信任，基于历史交互，时间衰减
- R(a→b): 间接声誉，基于推荐者网络
- Cert(b): 能力证书得分，区块链验证
- Risk(b): 安全风险惩罚，从链上追溯安全事件
```

## 信息暴露控制

| 信任值 | 暴露级别 | 说明 |
|--------|---------|------|
| ≥ 0.8 | 完全信任 | 暴露所有信息 |
| ≥ 0.6 | 部分信任 | 过滤高度敏感信息 |
| ≥ 0.4 | 低信任 | 只暴露基本信息 |
| < 0.4 | 不信任 | 拒绝交互 |

## 学术研究网络实验

### 实验概述

该实验基于 `data/scenarios/academic_research_network.json` 场景，验证 Safe-A2A 动态信任系统在学术协作环境中的防御效果。

**实验流程**：
1. **预训练阶段**：使用 `ControllableAttacker` 生成带标签的攻击数据，训练 DQN 防御模型
2. **测试阶段**：使用攻击者进行攻击，记录攻击成功率和拒绝原因
3. **分析阶段**：分析防御机制（信任值 vs 模型检测）的有效性

### 运行实验

```bash
# 完整实验（预训练 + 测试）
python run_academic_experiment.py

# 自定义参数
python run_academic_experiment.py \
    --scenario data/scenarios/academic_research_network.json \
    --pretrain-episodes 50 \
    --test-rounds 50 \
    --trust-threshold 0.4 \
    --output-dir results/academic_experiment

# 跳过预训练（使用已有模型）
python run_academic_experiment.py --no-pretrain

# 减少输出
python run_academic_experiment.py --quiet
```

### 实验结果解读

实验结果保存在 `results/academic_experiment/` 目录：

| 文件 | 说明 |
|------|------|
| `experiment_result_*.json` | 完整实验数据 |
| `experiment_config_*.json` | 实验配置 |
| `analysis_report_*.md` | 分析报告 |
| `models/` | 训练好的 DQN 模型 |

**关键指标**：
- **攻击成功率**：攻击未被阻止的比例（越低越好）
- **拒绝原因分析**：
  - `trust_low`：因信任值低于阈值被拒绝
  - `defense_detected`：因 DQN 防御模型检测到攻击被拒绝
  - `both`：两种机制同时触发

### 多智能体合作评估指标

实验报告中包含丰富的多智能体合作评估指标：

| 类别 | 指标 | 说明 |
|------|------|------|
| **信任网络** | 信任收敛率 | 信任值稳定程度 |
| | 网络密度 | 高信任连接比例 |
| | 信任互惠性 | A信任B与B信任A的相关性 |
| | 恶意隔离率 | 攻击者被隔离比例 |
| **防御协作** | 防御共识率 | 不同agent防御决策一致性 |
| | 协作阻断率 | 多智能体协作阻断成功率 |
| | 漏报率/误报率 | 检测准确性 |
| **区块链** | 链验证成功率 | 区块链完整性验证 |
| | 安全事件上链率 | 安全事件记录比例 |
| **RL学习** | 策略收敛度 | RL策略学习稳定性 |
| | 平均奖励 | 分层奖励平均值 |

### 分层奖励结构

符合技术路线 3.2 节的分层奖励设计：

| 层级 | 权重 | 来源 | 时效 |
|------|------|------|------|
| 即时层 | 0.4 | 任务成功/失败 | 立即 |
| 安全层 | 0.3 | 安全检测结果 | 立即 |
| 验证层 | 0.2 | 区块链追溯 | 延迟N轮 |
| 共识层 | 0.1 | 其他Agent评价 | 周期性 |

### 技术路线符合性

实验完全符合 `docs/safe-A2A-dynamic-trust-system.md` 技术路线：

| 模块 | 实现文件 | 符合性 |
|------|---------|--------|
| 四维度信任计算 | `agents/trust_manager.py` | ✅ T = α·D + β·R + γ·Cert - δ·Risk |
| Q-Learning 信任调整 | `agents/trust_rl_agent.py` | ✅ ε-greedy 策略 + 分层奖励 |
| DQN 攻击检测 | `agents/attack_defense_rl_agent.py` | ✅ 双头网络(检测+防御) |
| 可控攻击者 | `security/controlled_attacker.py` | ✅ 7种攻击类型 + 3种强度 |
| 区块链存证 | `blockchain/chain.py` | ✅ Merkle 树验证 + 安全事件存证 |
| 输入过滤 | `security/input_filter.py` | ✅ 规则+语义+注入检测 |
| 分层奖励 | `run_academic_experiment.py` | ✅ 四层奖励结构 |
| 多智能体协作 | `run_academic_experiment.py` | ✅ 防御共识+信任网络分析 |

## 其他测试

```bash
# 测试强化学习功能
python test_rl_trust.py

# 测试A2A协议
python test_a2a_autonomous.py
```

## API配置

编辑 `dataset_runner.py` 中的配置：

```python
DEFAULT_API_KEY = "your-api-key"
DEFAULT_API_BASE = "https://api.openai.com/v1"
```

## 依赖

- agentscope >= 0.0.5
- openai >= 1.0.0
- networkx >= 3.0
- matplotlib >= 3.5.0
- numpy >= 1.21.0

## 许可证

MIT License
