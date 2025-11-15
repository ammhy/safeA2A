# agents 模块说明

本目录包含与信任和能力相关的核心数据结构与管理组件，是整个系统信任/协作机制的基础。

## 目录结构

- `agent_card.py`
- `agent_registry.py`
- `trust_manager.py`
- `trust_rl_agent.py`
- `__init__.py`

## 模块职责

### `agent_card.py`

- **Capability**
  - 表示智能体的一项能力：`name / description / version / parameters`。
  - 提供 `to_openapi_spec()`，用于服务注册中心导出为 OpenAPI 风格能力描述。
- **InteractionRecord**
  - 记录一次跨智能体交互：`from_agent / to_agent / task_input / task_output / result / metadata`。
  - TrustManager 通过它计算直接信任和记录攻击/风险。
- **AgentCard**
  - 智能体的“身份与能力名片”，包含 `agent_id / name / capabilities / certificate_status / blockchain_hash`。
  - `compute_hash()` 使用 `utils.compute_dict_hash` 生成哈希，上链存证。
- **CapabilityCertificateManager**
  - 负责将 AgentCard 上链存证，并管理能力证书状态：`pending / verified / revoked`。
  - `register_agent()`：将 AgentCard 写入区块链并标记为 `verified`。
  - `get_certificate_score(agent_id)`：根据能力数量和证书状态计算证书得分 `Cert(b)`（0–1）。

### `agent_registry.py`

- 提供 A2A 模式下的 **Agent 注册中心**，管理各 Agent 的公开能力信息。
- 维护：
  - Agent 基本信息（id, 名称, 角色）。
  - 能力列表（用于服务发现与路由）。
- dataset_runner 在创建场景智能体时会向这里注册，用于后续“按能力发现协作者”。

### `trust_manager.py`

- **TrustManager**：综合信任计算与风险管理的核心类。
  - 直接信任：`DirectTrustCalculator`
    - 基于历史 `InteractionRecord`，带时间衰减、连续成功加成、多次/近期攻击重罚。
    - 支持基于角色的初始信任（benign / attacker / unknown）。
  - 间接声誉：`IndirectReputationCalculator`
    - 从区块链遍历 `type="interaction"` 的交易，找出与目标 agent 有交互的“推荐者”。
    - 使用推荐者的综合信任 `T(a→k)` 作为权重，`T(k→b)` 作为评分，做加权平均。
  - 风险监控：`RiskMonitor`
    - 结合内存中的风险事件和区块链 `type="security_event"` 交易计算风险惩罚 `Risk(b)`。
    - 最近攻击、攻击次数会提高惩罚，攻击存在时至少惩罚 0.3。
  - 最终公式：
    - `T(a→b) = α·C(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)`，并裁剪到 `[0,1]`。
    - `update_weights()` 中对 α/β/γ/δ 做归一化时使用 `alpha + beta + gamma - delta` 保持公式自洽。
- 集成 RL：`TrustRLManager`
  - 在 `add_interaction()` 中调用，基于交互前后信任值和风险等级做 Q-Learning 学习。
  - 当前代码中 RL 只用于**学习和统计**，最终信任仍由上述解析公式给出。

### `trust_rl_agent.py`

- 实现“基于 Q-Learning 的信任调整智能体”：
  - `TrustQLearningAgent`
    - 状态：`(current_trust, interaction_history_pattern, risk_level)`。
    - 动作：一组离散的信任调整量 `[-0.3, …, +0.3]`。
    - 奖励：综合交互结果、调整方向是否合理、是否防御攻击等因素。
    - 支持经验回放、Q-Table 持久化、统计信息输出。
  - `TrustRLManager`
    - 管理多个 `TrustQLearningAgent` 实例（按 from_agent_id）。
    - `learn_from_interaction()`：由 `TrustManager.add_interaction()` 调用，在线更新策略。
    - `suggest_trust_adjustment()`：可选接口，给出对某一对 (a,b) 的信任调整建议。

## 与顶层模块的关系

- 顶层 `agent.py` 中的 `Agent`：
  - 在构造函数里创建 `TrustManager`，并在每次交互后调用 `trust_manager.add_interaction()`。
  - `process_task()` 通过 `TrustManager.calculate_trust()` 获取本地综合信任，并基于信任阈值做交互门控与信息暴露控制。
- `dataset_runner.py`：
  - 调用 `TrustManager` 计算信任快照，用于场景日志和可视化。

本目录不包含与 LLM 直接交互的逻辑，而是围绕“身份、能力、信任、风险”四个维度提供基础设施。
