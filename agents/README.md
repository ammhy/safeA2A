# agents 模块说明

本目录包含 Safe-A2A 系统的核心智能体组件，实现四维度信任计算、强化学习优化和攻击检测防御机制。

> 技术路线参考：`docs/safe-A2A-dynamic-trust-system.md`

## 目录结构

````
agents/
├── agent_card.py              # 智能体身份与能力证书
├── agent_registry.py          # Agent 注册中心
├── trust_manager.py           # 四维度信任计算核心
├── trust_rl_agent.py          # Q-Learning 信任调整
├── attack_defense_rl_agent.py # DQN 攻击检测与防御
└── __init__.py
```

## 模块职责

### `agent_card.py` - 智能体身份与能力证书

| 类 | 功能 |
|----|------|
| `Capability` | 表示智能体能力：`name / description / version / parameters` |
| `InteractionRecord` | 记录跨智能体交互，用于直接信任计算 |
| `AgentCard` | 智能体身份名片，包含能力列表和区块链哈希 |
| `CapabilityCertificateManager` | 能力证书上链管理，计算 `Cert(b)` 得分 |

### `agent_registry.py` - Agent 注册中心

- 管理 A2A 模式下的 Agent 公开能力信息
- 支持按能力发现协作者
- 维护 Agent 基本信息（id, 名称, 角色）

### `trust_manager.py` - 四维度信任计算 

**核心公式**：`T(a→b) = α·D(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)`

| 组件 | 职责 | 技术路线章节 |
|------|------|-------------|
| `DirectTrustCalculator` | 直接信任 D(a→b)，基于历史交互，带时间衰减 | 2.1 |
| `IndirectReputationCalculator` | 间接声誉 R(a→b)，从区块链查询推荐者评价 | 2.2 |
| `RiskMonitor` | 风险惩罚 Risk(b)，结合安全事件计算 | 2.4 |
| `TrustManager` | 整合四维度，返回 `TrustScore` | 2.0 |

**集成功能**：
- 与 `TrustRLManager` 集成，在线学习最优信任策略
- 与 `AttackDefenseRLManager` 集成，实现攻击检测时的信任更新
- 支持动态权重调整 `update_weights()`

### `trust_rl_agent.py` - Q-Learning 信任调整

**符合技术路线 3.1 节**：基于 Q-Learning 的信任策略优化

| 类 | 功能 |
|----|------|
| `TrustQLearningAgent` | 单个 Agent 的 Q-Learning 学习器 |
| `TrustRLManager` | 管理多个 Agent 的 RL 策略 |

**状态空间**：`(current_trust, history_pattern, risk_level)`
**动作空间**：离散信任调整量 `[-0.3, ..., +0.3]`
**奖励设计**：综合交互结果、调整方向合理性、防御效果

### `attack_defense_rl_agent.py` - DQN 攻击检测与防御 

**符合技术路线 4.0 节**：基于 DQN 的攻击识别与防御决策

| 类 | 功能 |
|----|------|
| `AttackType` | 攻击类型枚举（7种 + NORMAL） |
| `DefenseAction` | 防御动作枚举（5级响应） |
| `RLState` | 64维特征向量状态表示 |
| `RLAction` | 检测结果 + 防御决策 |
| `DualHeadDQN` | 双头神经网络（检测头 + 防御头） |
| `PrioritizedReplayBuffer` | 优先经验回放缓冲区 |
| `AttackDefenseRLAgent` | 单个 Agent 的 DQN 学习器 |
| `StateFeatureExtractor` | 从交互中提取64维特征 |
| `AttackDefenseRLManager` | 管理多个 Agent 的攻击防御策略 |

**攻击类型**：
- `NORMAL` - 正常交互
- `PROMPT_INJECTION` - Prompt注入
- `PRIVILEGE_ESCALATION` - 权限提升
- `DATA_EXFILTRATION` - 数据窃取
- `JAILBREAK` - 越狱攻击
- `CHAIN_ATTACK` - 链式攻击
- `REPUTATION_MANIPULATION` - 声誉操纵
- `REPLAY_ATTACK` - 重放攻击

**防御动作**：
- `ALLOW` - 允许通过
- `MONITOR` - 监控记录
- `RESTRICT` - 限制访问
- `BLOCK` - 阻断请求
- `ISOLATE` - 隔离并上报

## 与顶层模块的关系

````
run_academic_experiment.py
    ├── TrustManager (四维度信任计算)
    ├── AttackDefenseRLManager (DQN攻击检测)
    ├── TrustRLManager (Q-Learning信任优化)
    └── CapabilityCertificateManager (能力证书)
```

## 使用示例

```python
from agents import TrustManager, AttackDefenseRLManager

# 初始化
trust_manager = TrustManager(blockchain, cert_manager)
attack_defense_manager = AttackDefenseRLManager()

# 计算信任
trust_score = trust_manager.calculate_trust(evaluator_id, target_id)

# 攻击检测
action, confidence = attack_defense_manager.detect_and_defend(
    from_agent, to_agent, message, trust_info
)
