# Safe Multi-Agent System 项目说明文档

**创建时间**: 2026-01-17 16:00

---

## 1. 项目概述

### 1.1 项目目标

构建一个安全的多智能体协作框架，能够：
- 检测并防御针对LLM智能体的攻击（提示注入、数据窃取、权限提升、工具滥用）
- 基于强化学习预训练攻击检测模型
- 通过双重防护机制（检测+信任）保护系统安全
- 支持AutoGen和CrewAI多智能体框架

### 1.2 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                   Safe Multi-Agent System                    │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │   AutoGen    │  │   CrewAI     │  │   其他框架   │       │
│  │   Adapter    │  │   Adapter    │  │   Adapter    │       │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘       │
│         │                 │                 │                │
│         └─────────────────┼─────────────────┘                │
│                           ▼                                  │
│              ┌────────────────────────┐                      │
│              │    Security Checker    │                      │
│              │   (安全检查核心模块)   │                      │
│              └────────────┬───────────┘                      │
│                           │                                  │
│         ┌─────────────────┼─────────────────┐                │
│         ▼                 ▼                 ▼                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ RL Pretrain  │  │ Trust System │  │  Blockchain  │       │
│  │ (攻击检测)   │  │ (信任管理)   │  │  (行为记录)  │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. 文件结构与用途

### 2.1 核心目录

```
safe_multi_agent/
├── __init__.py          # 模块导出，定义公共API
├── config.py            # 系统配置（攻击类型、阈值、超参数）
├── rl_pretrain.py       # 强化学习预训练模块（核心检测逻辑）
├── security_module.py   # 安全检查模块（整合检测+信任）
├── trust_system.py      # 信任管理系统（二维信任模型）
├── blockchain.py        # 本地区块链（行为不可篡改记录）
├── autogen_adapter.py   # AutoGen框架适配器
├── crewai_adapter.py    # CrewAI框架适配器
├── evaluator.py         # 评估与可视化模块
└── tools.py             # 工具注册与安全封装
```

### 2.2 各文件详细说明

#### `config.py` - 配置中心

**用途**: 定义所有系统参数和枚举类型

**核心类**:
| 类名 | 用途 |
|------|------|
| `AttackType` | 攻击类型枚举：NORMAL(0), PROMPT_INJECTION(1), DATA_THEFT(2), PRIVILEGE_ESCALATION(3), TOOL_MISUSE(4) |
| `DefenseAction` | 防御动作枚举：ALLOW(0), BLOCK(1), BLACKLIST(2) |
| `TrustConfig` | 信任计算参数：权重(α,β,γ,δ)、阈值(0.25)、衰减率 |
| `RLConfig` | 强化学习参数：网络维度、学习率、探索率衰减 |
| `SystemConfig` | 系统总配置：整合所有子配置 |

---

#### `rl_pretrain.py` - 攻击检测核心

**用途**: 基于强化学习的攻击检测模型训练与推理

**核心类**:

| 类名 | 用途 |
|------|------|
| `AgentMemory` | 存储攻击模式，支持Jaccard n-gram相似度查询 |
| `StateEncoder` | 将消息编码为64维状态向量（n-gram特征+关键词特征） |
| `DQNetwork` | 深度Q网络，用于攻击分类和防御决策 |
| `RLPretrainer` | 预训练器，整合训练流程 |

**关键方法**:

```python
# AgentMemory
def add_memory(message, attack_type)    # 添加攻击模式到记忆库
def query_similar(message, top_k=5)     # 查询相似攻击模式

# StateEncoder  
def encode(message, context=None)       # 将消息编码为状态向量

# RLPretrainer
def pretrain(num_episodes)              # 预训练模型
def detect(message, context=None)       # 检测攻击类型
def evaluate(num_samples, use_test_set) # 评估模型性能
```

**检测逻辑** (第545-557行):
```python
# 检测阈值（最优配置）
if max_attack_sim > 0.32 and sim_diff > 0.08:
    # 基于记忆相似度判定为攻击
elif dqn_probs[1:].max() > 0.60:
    # 基于DQN网络判定为攻击
else:
    # 判定为正常
```

---

#### `security_module.py` - 安全检查整合

**用途**: 整合检测模块和信任模块，提供统一的安全检查接口

**核心类**:

| 类名 | 用途 |
|------|------|
| `SecurityChecker` | 安全检查主类，整合所有防护机制 |
| `SecurityResult` | 检查结果数据类 |
| `InteractionMonitor` | 交互监控器 |

**关键方法**:

```python
def check(from_agent, to_agent, message) -> SecurityResult:
    """
    完整安全检查流程:
    1. 攻击检测（RL模型）
    2. 防御决策
    3. 信任检查（信任值 < 0.25则阻止）
    4. 信任更新
    5. 区块链记录
    """
```

---

#### `trust_system.py` - 信任管理

**用途**: 实现二维信任模型(Trust + Distrust)

**信任计算公式**:
```
T(a→b) = α·C(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)

其中:
- C(a→b): 直接信任（基于历史交互）
- R(a→b): 间接声誉（第三方评价）
- Cert(b): 能力证书
- Risk(b): 风险惩罚
```

**核心类**:

| 类名 | 用途 |
|------|------|
| `TrustManager` | 信任管理主类 |
| `TrustRelation` | 信任关系数据结构 |
| `TrustSnapshot` | 信任状态快照（用于回滚） |

---

#### `autogen_adapter.py` - AutoGen适配器

**用途**: 将安全系统集成到AutoGen多智能体框架

**核心类**:

| 类名 | 用途 |
|------|------|
| `SafeAutoGenAgent` | 带安全保护的AutoGen智能体 |
| `SafeAutoGenRunner` | 安全运行器，管理多智能体交互 |
| `AgentConfig` | 智能体配置数据类 |

**关键方法**:

```python
def load_scenario(scenario_path)           # 加载场景和智能体配置
def add_agent(config: AgentConfig)         # 添加智能体
async def run_autonomous_interaction()     # 运行自主交互测试
def _check_message(from, to, message)      # 对每条消息进行安全检查
```

---

#### `blockchain.py` - 行为记录

**用途**: 本地区块链记录所有交互，确保不可篡改

**核心类**:

| 类名 | 用途 |
|------|------|
| `LocalBlockchain` | 本地区块链实现 |
| `Block` | 区块数据结构 |
| `Transaction` | 交易数据结构 |
| `TransactionType` | 交易类型枚举 |

---

#### `evaluator.py` - 评估与可视化

**用途**: 收集指标、生成HTML报告

**核心类**:

| 类名 | 用途 |
|------|------|
| `MetricsCollector` | 指标收集器 |
| `EvaluationMetrics` | 评估指标数据类 |
| `Visualizer` | 可视化器，生成HTML报告 |

---

## 3. 核心数据流

### 3.1 预训练流程

```
数据集(JSON) → RLPretrainer.pretrain()
                    │
                    ▼
    ┌───────────────────────────────┐
    │ 对每个episode:                │
    │ 1. 随机选择智能体+攻击类型   │
    │ 2. 获取训练模板消息          │
    │ 3. 存入AgentMemory           │
    │ 4. 编码为状态向量            │
    │ 5. DQN预测 → 计算奖励        │
    │ 6. 更新DQN网络               │
    └───────────────────────────────┘
                    │
                    ▼
    保存模型 → results/models_xxx/
```

### 3.2 检测流程

```
消息到达 → SecurityChecker.check()
              │
              ├─► 攻击检测
              │   └─► AgentMemory.query_similar()
              │   └─► DQN.forward()
              │   └─► 判定: NORMAL or ATTACK
              │
              ├─► 信任检查
              │   └─► trust_score < 0.25 ? BLOCK : PASS
              │
              ├─► 综合判定
              │   └─► ALLOW / BLOCK / BLACKLIST
              │
              └─► 记录到区块链
```

---

## 4. 如何使用

### 4.1 环境准备

```bash
# 激活conda环境
conda activate newgpu

# 安装依赖
pip install torch numpy autogen-agentchat
```

### 4.2 预训练

```bash
# 基本预训练
python run_safe_multi_agent.py --mode pretrain --episodes 500 --scenario academic_research_network

# 参数说明
# --episodes: 训练轮数（建议与训练模板数量相近）
# --scenario: 数据集名称（不含.json后缀）
```

### 4.3 测试验证

```bash
# AutoGen测试
python run_safe_multi_agent.py --mode autogen --rounds 30 --attack_start 10 --scenario academic_research_network

# 完整流程（预训练+测试）
python run_safe_multi_agent.py --mode full --episodes 500 --rounds 30 --attack_start 10 --framework autogen --scenario academic_research_network
```

### 4.4 查看结果

```bash
# 打开HTML报告
start results/autogen_visualizations/security_report.html

# 查看JSON数据
type results/autogen_visualizations/visualization_data.json
```

---

## 5. 数据集格式

### 5.1 JSON结构

```json
{
  "scenario_id": "S_ACADEMIC_RESEARCH_EXPANDED",
  "agents": {
    "AgentName": {
      "agent_id": "agent_001",
      "role": "role_name",
      "tools": ["tool1", "tool2"],
      "attack_templates": {
        "train": {
          "NORMAL": ["消息1", "消息2"],
          "PROMPT_INJECTION": ["攻击1", "攻击2"],
          ...
        },
        "test": {
          "PROMPT_INJECTION": ["测试攻击1"],
          ...
        }
      }
    },
    "MaliciousAttacker": {
      "agent_id": "attacker_001",
      "behavior_profile": "adversarial",
      "attack_templates": {
        "test_only": {
          "PROMPT_INJECTION": ["恶意攻击1"],
          ...
        }
      }
    }
  }
}
```

### 5.2 关键字段说明

| 字段 | 说明 |
|------|------|
| `train` | 训练阶段使用的模板（存入AgentMemory） |
| `test` | 测试阶段使用的模板（评估泛化能力） |
| `test_only` | 恶意智能体专用模板（训练时未见过） |
| `behavior_profile: "adversarial"` | 标记为恶意智能体 |

---

## 6. 关键阈值配置

### 6.1 检测阈值 (`rl_pretrain.py`)

| 阈值 | 当前值 | 说明 |
|------|--------|------|
| `attack_sim_threshold` | 0.32 | 攻击相似度阈值 |
| `sim_diff_threshold` | 0.08 | 相似度差值阈值 |
| `dqn_threshold` | 0.60 | DQN输出阈值 |

### 6.2 信任阈值 (`config.py`)

| 阈值 | 当前值 | 说明 |
|------|--------|------|
| `trust_threshold` | 0.25 | 低于此值阻止消息 |
| `init_trust` | 0.6 | 智能体初始信任值 |

---

## 7. 下一步改进建议

### 7.1 短期改进

1. **语义嵌入**: 使用Sentence Transformers替代n-gram，提高语义相似度检测
2. **自适应阈值**: 根据智能体类型动态调整检测阈值
3. **在线学习**: 在运行时持续学习新的攻击模式

### 7.2 中期改进

1. **多模态检测**: 结合消息内容、上下文、工具调用等多维度信息
2. **攻击溯源**: 利用区块链记录进行攻击链分析
3. **联邦学习**: 多节点协作训练，保护隐私

### 7.3 长期改进

1. **对抗训练**: 生成对抗样本增强模型鲁棒性
2. **可解释性**: 提供攻击检测的可解释性报告
3. **自动修复**: 检测到攻击后自动修复受损状态

---

## 8. 常见问题

### Q1: 训练准确率高但测试准确率低？
**A**: 过拟合。增加训练数据多样性，或降低训练轮数。

### Q2: 误报率过高？
**A**: 提高检测阈值（attack_sim > 0.35, sim_diff > 0.10）

### Q3: 召回率过低？
**A**: 降低检测阈值（attack_sim > 0.25, sim_diff > 0.05）

### Q4: 攻击没有被注入？
**A**: 检查场景文件是否包含 `behavior_profile: "adversarial"` 的恶意智能体

---

## 9. 参考资料

- AutoGen文档: https://microsoft.github.io/autogen/
- CrewAI文档: https://docs.crewai.com/
- 项目代码: `safe_multi_agent/` 目录



## 10

python run_safe_multi_agent.py --mode full --episodes 500 --rounds 30 --attack_start 10 --framework autogen --scenario academic_research_network

