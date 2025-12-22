# rl_learning 模块说明

本目录实现强化学习优化引擎，包括信任权重优化和奖励函数设计。

> 技术路线参考：`docs/safe-A2A-dynamic-trust-system.md` 第 3 节

## 目录结构

```
rl_learning/
├── evolution_engine.py  # 权重进化优化引擎
├── reward_function.py   # 分层奖励函数设计
└── __init__.py
```

## 模块职责

### `evolution_engine.py` - 权重进化优化

用于全局信任权重 (α, β, γ, δ) 的优化学习。

| 类 | 功能 |
|----|------|
| `TrustWeights` | 信任公式权重表示 |
| `QLearningOptimizer` | Q-Learning 权重优化器 |
| `OnlineRLOptimizer` | 在线训练封装 |
| `RLTrustOptimizer` | 对外接口类 |

**权重优化流程**：
1. 初始化权重 `(α=0.35, β=0.25, γ=0.25, δ=0.15)`
2. 运行实验收集性能指标
3. 调用 `update_performance()` 反馈结果
4. RL 自动调整权重

### `reward_function.py` - 分层奖励函数

**符合技术路线 3.2 节**：分层奖励结构设计

| 层级 | 权重 | 来源 | 时效 |
|------|------|------|------|
| 即时层 | 0.4 | 任务成功/失败 | 立即 |
| 安全层 | 0.3 | 安全检测结果 | 立即 |
| 验证层 | 0.2 | 区块链追溯 | 延迟N轮 |
| 共识层 | 0.1 | 其他Agent评价 | 周期性 |

**奖励计算**：
```python
R_total = 0.4 × R_immediate + 0.3 × R_security + 0.2 × R_verification + 0.1 × R_consensus
```

**即时层奖励**：
- 检测正确: +1.0
- 误报: -0.5
- 漏报: -1.0

**安全层奖励**：
- 防御正确: +1.0
- 成功阻断攻击: +0.3
- 对攻击反应不足: -0.5

**验证层奖励**（延迟结算）：
- 从区块链追溯历史交互验证信任调整是否正确

**共识层奖励**：
- 基于其他 Agent 对该 agent 的评价

## RL 学习指标

实验报告中包含以下 RL 学习指标：

| 指标 | 说明 |
|------|------|
| `rl_policy_convergence` | 策略收敛度 (1 - 探索率) |
| `rl_exploration_rate` | 当前 ε-greedy 探索率 |
| `rl_avg_reward` | 分层奖励平均值 |
| `rl_trust_adjustment_accuracy` | 信任调整准确率 |

## 与其他模块的关系

```
run_academic_experiment.py
    ├── LayeredRewardConfig           # 分层奖励配置
    ├── _calculate_layered_reward()   # 计算分层奖励
    ├── _get_delayed_verification_reward()  # 延迟验证奖励
    └── _get_consensus_reward()       # 共识层奖励

agents/trust_rl_agent.py
    └── TrustRLManager                # Q-Learning 信任调整

agents/attack_defense_rl_agent.py
    └── AttackDefenseRLManager        # DQN 攻击防御
```

## 使用示例

```python
from rl_learning import RLTrustOptimizer, TrustWeights

# 初始化优化器
optimizer = RLTrustOptimizer()
optimizer.initialize_online(TrustWeights(0.35, 0.25, 0.25, 0.15))

# 获取当前权重
weights = optimizer.get_trust_weights()

# 反馈性能
optimizer.update_performance(
    success=True,
    safety_score=0.9,
    efficiency_score=0.8
)
```

## 与 agents 模块的区别

| 模块 | 优化目标 | 时间尺度 |
|------|----------|----------|
| `rl_learning` | 全局权重 (α,β,γ,δ) | 长期 |
| `agents/trust_rl_agent.py` | 单对 Agent 信任调整 | 每次交互 |
| `agents/attack_defense_rl_agent.py` | 攻击检测与防御决策 | 每次交互 |
