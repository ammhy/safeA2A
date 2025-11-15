# rl_learning 模块说明

本目录实现**基于 Q-Learning 的信任权重优化引擎**，用于在较长时间尺度上自动调整信任公式中的权重参数 (α, β, γ, δ)。

> 注意：这里的强化学习主要针对“全局权重”，与 `agents/trust_rl_agent.py` 中“按 agent 对 agent 的细粒度 RL 调整”相互补充。

## 目录结构

- `rl_engine.py`
- `evolution_engine.py`（旧版进化学习实现，保留作兼容）
- `__init__.py`

## 模块职责

### `rl_engine.py`

- **TrustWeights / TrustGenome（别名）**
  - 表示信任公式权重：`alpha, beta, gamma, delta`。
  - `normalize()` 会将四个权重按和归一化（旧逻辑为 alpha+beta+gamma+delta）。
  - 用于 `RLTrustOptimizer` 中在线选择更优权重组合。

- **QLearningOptimizer**
  - 以 `(alpha, beta, gamma, delta, performance)` 为状态，
  - 动作为一组离散的权重调整量，
  - 通过 Q-Learning 在离线或在线训练中更新 Q-Table。

- **OnlineRLOptimizer**
  - 封装在线训练流程：
    - 基于当前 performance 选择新权重；
    - 收集 reward 后调用 QLearningOptimizer 更新。

- **RLTrustOptimizer**
  - 为外部提供简单接口：
    - `initialize_online(initial_weights)`：初始化在线 RL；
    - `get_trust_weights()`：按当前 performance 返回一组候选权重；
    - `update_performance(success, safety_score, efficiency_score)`：反馈一次场景表现。
  - 在顶层 `agent.Agent.evolve_trust_weights()` 中被使用，用于周期性更新信任权重（目前示例逻辑只计算最近 10 次交互的成功率并调用 RL）。

- **RLEngine / EvolutionEngine（别名）**
  - 提供离线训练接口 `offline_train(fitness_func, episodes)`；
  - 目前只在实验/测试脚本中使用，不影响在线决策。

### `evolution_engine.py`

- 旧版“遗传算法/进化学习”实现，已被 Q-Learning 替代。
- 通过 `rl_learning.__init__` 暴露 `GeneticAlgorithm / MicroEvolution` 只是为了兼容旧代码，**新的代码不再依赖它**。

## 与其他模块的关系

- 顶层 `agent.Agent`：
  - 构造函数中根据 `AgentConfig.trust_weights` 初始化 `TrustWeights`；
  - 在 `evolve_trust_weights()` 中调用 `self.rl_optimizer.update_performance(...)`，并可以选择将新权重同步到 `TrustManager.update_weights()`。
- RL 相关文档：
  - 详细理论和测试过程见根目录 `RL_TRUST_GUIDE.md`。

如果你只关注“按交互更新对某个 agent 的信任分数”，请主要阅读 `agents/trust_manager.py` 与 `agents/trust_rl_agent.py`；`rl_learning` 更偏向于全局权重调参和长期实验。
