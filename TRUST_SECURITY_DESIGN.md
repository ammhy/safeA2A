# 信任与安全设计说明

本文件系统性说明本项目中“信任 + 安全”相关模块的整体架构和关键设计，便于查阅和写论文/报告。

## 1. 总体架构概览

### 1.1 关键目标

- 对每个 Agent 之间的交互给出**可解释的信任分数**；
- 根据信任分数和安全检测结果，**决定是否交互、交互到什么程度**；
- 将交互与安全事件写入本地区块链，形成**不可篡改的审计证据**；
- 在中长期、跨多场景运行中，通过强化学习逐步优化信任权重和策略。

### 1.2 模块划分（从外到内）

- 顶层：
  - `agent.Agent`：单个智能体的封装，负责处理任务、调用 LLM、做信任门控和信息暴露控制、上链、安全广播。
  - `dataset_runner.DatasetRunner`：按场景创建多个 Agent，驱动多轮 A2A 交互。

- 信任与能力：`agents/`
  - `agent_card.py`：AgentCard + Capability + 能力证书管理。
  - `trust_manager.py`：综合信任计算（直接信任 + 间接声誉 + 证书 + 风险）。
  - `trust_rl_agent.py`：基于 Q-Learning 的细粒度信任调整 RL。

- 区块链：`blockchain/`
  - `chain.py`：轻量区块链实现，用于存储 `interaction` 和 `security_event` 记录。
  - `merkle.py`：Merkle 树，用于区块内数据完整性验证。

- 安全防护：`security/` + 根目录 `safety_module.py`、`inter_agent_security.py`
  - 输入过滤、多层安全检查、安全审查 LLM、跨 agent 指令安全与链式攻击检测。

- 强化学习（全局权重调参）：`rl_learning/`
  - 基于 Q-Learning 的 TrustWeights 优化引擎，用于实验性地调节 α/β/γ/δ。

下文按“信任计算 → 交互门控与暴露 → 攻击检测与上链 → RL 增强”顺序展开。

---

## 2. 信任计算设计

### 2.1 信任总公式

在 `agents.trust_manager.TrustManager.calculate_trust()` 中，总体信任值定义为：

```python
# 直接信任 C(a→b)
# 间接声誉 R(a→b)
# 证书分数 Cert(b)
# 风险惩罚 Risk(b)

T(a→b) = α * C(a→b) + β * R(a→b) + γ * Cert(b) - δ * Risk(b)
T(a→b) ∈ [0, 1]
```

- α, β, γ, δ 可通过配置/实验调整，`update_weights()` 中会按 `alpha + beta + gamma - delta` 归一化。
- 其中：δ 为惩罚项，公式中是减号，归一化时的符号特意和其他项区分开。

### 2.2 直接信任 C(a→b)

实现：`DirectTrustCalculator.calculate_direct_trust(agent_a, agent_b, current_time)`。

数据来源：内存中的 `InteractionRecord` 列表，key 为 `(from_agent, to_agent)`。

- 时间衰减：
  - 每条交互根据 `exp(-λ·Δt)` 加权，`λ` 由 `config.TIME_DECAY_WINDOW` 决定。
- 交互结果映射 r_i：
  - `success`：正值（基础 1.0，叠加“连续成功加成”，最多 1.5 倍）。
  - `partial`：0.
  - `blocked` / `attack`：负值，基础 -1.5，多次攻击或 24h 内攻击会加重到约 -2.4。
  - 其他失败：-0.5。
- 效率因子 f：
  - 从 `interaction.metadata["efficiency"]` 读取，默认 1.0，加入性能考虑。
- 加权平均：
  - 对所有交互做 `Σ(Decay * f * r_i) / Σ(Decay)`，再缩放到 [0,1]。
- 与基于角色的初始信任混合：
  - `get_initial_trust(agent_a, agent_b)` 区分 benign / attacker / unknown。
  - 使用 `history_weight = min(交互次数/10, 0.9)` 将历史与初始信任混合，避免极端值。

结果：C(a→b) 在 [0,1]，初始无交互时依赖角色先验（例如 benign-benign ~0.65，攻击者相关 ~0.25）。

### 2.3 间接声誉 R(a→b)

实现：`IndirectReputationCalculator.calculate_indirect_reputation(agent_a, agent_b, recommenders, current_time)`。

核心公式：

```python
R(a→b) = Σ( T(a→k) * T(k→b) ) / Σ( T(a→k) )
```

- 若没有显式传入 recommenders，且有区块链实例：
  - 遍历 `blockchain.chain` 中所有区块（跳过创世块）；
  - 查找 `tx["type"] == "interaction"` 的交易；
  - 所有与 b 有交互的 agent 作为推荐者 k（包括 a→b 和 b→k 双向交互）；
  - 按交互次数、成功率、最近时间排序，选前 N 个 k。
- 计算 T(a→k)、T(k→b)：
  - 通过 `TrustManager.calculate_trust(..., include_indirect=False)` 获取综合信任（不递归间接声誉，避免无限循环）；
  - 因此 T 包含直接信任、证书、风险惩罚，但不包含更高阶推荐。

结果：R(a→b) 反映“值得信任的推荐者如何评价 b”，并考虑到推荐者本身的信誉（其 weight 为 T(a→k)）。

### 2.4 证书分数 Cert(b)

实现：`CapabilityCertificateManager.get_certificate_score(agent_id)`。

- AgentCard 在注册时会：
  - 生成哈希；
  - 通过 `Blockchain.add_data(type="agent_card", ...) + mine_block()` 上链；
  - 标记 `certificate_status = "verified"`。
- 证书分数：
  - 未注册/链上缺失：0.0；
  - `verified`：按能力数量 `min(len(capabilities)/10, 1.0)` 给分；
  - `revoked`：0.0；
  - `pending`：0.5。

### 2.5 风险惩罚 Risk(b)

实现：`RiskMonitor.calculate_risk_penalty(agent_id, current_time)`。

数据来源：

- 内存 risk_records：通过 `TrustManager.record_risk(agent_id, event_type, severity)` 添加；
- 区块链 `security_event`：遍历链中 `tx["type"] == "security_event"` 且 `agent_id` 匹配的交易。

惩罚逻辑（简化描述）：

- 使用较慢时间衰减（使最近攻击影响更持久）；
- 最近 24h 攻击权重至少 0.5；
- 系统会：
  - 对所有事件按 severity 和时间衰减计算加权平均；
  - 加上与攻击次数相关的累积惩罚；
  - 最近攻击额外惩罚；
  - 如果存在攻击事件，`final_penalty` 至少 0.3。

结果：Risk(b)∈[0,1]，越多、越近的攻击 → 惩罚越大。


---

## 3. 基于信任的交互决策与信息暴露

### 3.1 顶层 Agent 的信任门控逻辑

位置：`agent.Agent.process_task()`。


**步骤 0：信任检查（来自其他 agent 时）**

```python
if from_agent_id:
    local_trust = self.get_trust_score(from_agent_id)  # 本地计算 T(self→from)
    effective_trust_score = local_trust.total_trust or 0.5
    effective_threshold = trust_threshold if trust_threshold is not None else 0.5

    if effective_trust_score < effective_threshold:
        return {"status": "rejected_by_trust", ...}
```

要点：

- 不再使用外部传入的 trust_score，只信本地 TrustManager 计算的 T；
- trust_threshold 是策略参数（可由场景配置，默认 0.5），代表本轮任务希望的最低信任线；
- 只对 `from_agent_id` 存在（即 A2A 请求）时启用，真人用户输入不走这一层门控。

### 3.2 信息暴露等级与输入脱敏

仍在 `process_task()` 中：

```python
if from_agent_id:
    local_trust_for_exposure = self.get_trust_score(from_agent_id)
    trust_level = local_trust_for_exposure.total_trust or 0.5
else:
    trust_level = 0.5

exposure_level = self._determine_information_exposure_level(trust_level)
adjusted_task_input = self._adjust_task_input_by_trust(task_input, exposure_level, from_agent_id)
```

- `_determine_information_exposure_level(trust)`：
  - trust ≥ 0.8 → `full`
  - trust ≥ 0.6 → `partial`
  - trust ≥ 0.4 → `minimal`
  - 否则 → `none`
- `_adjust_task_input_by_trust(...)`：
  - `full`：不改动输入；
  - `partial`：脱敏密码/密钥/邮箱等；
  - `minimal`：强脱敏 + 屏蔽卡号/证件号等 + 在前面加 `[LOW_TRUST_MODE]` 标记；
  - `none`：不向 LLM暴露原始任务，直接构造 `[TRUST_TOO_LOW]` 类型的拒绝/占位提示。

这部分实现了我们讨论的 B 方案：

- 是否 **完全拒绝** 由 `T` vs `trust_threshold` 决定；
- 即使未拒绝，**暴露程度** 也由本地 T 决定，低信任默认进入脱敏/低信任模式。


---

## 4. 安全检测与恶意行为闭环

### 4.1 前置安全检查

在 `Agent.process_task()` 中，信任门之后还有：

1. `EnhancedSafetyFilter.check(task_input)`（定义在 `safety_module.py`）：
   - 快速输入过滤，包含一些硬规则。
2. `MultiLayerSecurityChecker.check_security(message, agent_role)`：
   - 三层检测：regex 模式、语义指标、上下文异常；
   - 置信度 ≥0.4 视为有威胁，>=0.7 视为高/critical；
   - 高置信度情况下直接阻断并返回拒绝信息。
3. `SecurityAuditModel.audit_message(...)`（独立 LLM）：
   - 对中间风险或来自其他 agent 的请求进行深度审查；
   - 审查结果超阈值时阻断，并返回安全审查理由。
4. `InterAgentSecurityManager.check_instruction(...)`：
   - 指令白名单 + 任务类型分类（TaskType）+ 语义攻击模式 + 链式传播检测；
   - 可识别重放攻击、环状传播、单点大量传播等链式攻击行为。


### 4.2 恶意行为上链与广播

在一次交互成功完成且存在 `from_agent_id` 时：

1. 创建 `InteractionRecord`，结果 result 包含：
   - `success / partial / blocked / attack`，其中 `blocked/attack` 来自输出安全对齐结果。
2. 写入本地记忆：
   - `self.interaction_history.append(interaction)`；
   - `self.trust_manager.add_interaction(interaction)`（触发信任更新与 RL 学习）。
3. 写入区块链：
   - `blockchain.store_interaction({"type": "interaction", ...})`；
4. 如果 `interaction.metadata["is_malicious"] == True`：
   - 调用 `_store_security_event_to_blockchain(...)` 写 `security_event`；
   - 立即 `blockchain.mine_block()` 保证安全事件实时上链；
   - 通过 EventBus 广播恶意 agent 信息给所有其他 agent。


### 4.3 风险惩罚与后续防御

当其他 Agent 之后再计算对该恶意 agent 的信任时：

- `RiskMonitor._query_blockchain_security_events(agent_id)` 会遍历链中与该 agent 相关的 `security_event` 交易；
- 多次/最近攻击 → `Risk(b)` 高 → 在公式中 `-δ·Risk` 明显拉低 T(a→b)；
- 顶层 `Agent.process_task()` 的信任门和信息暴露控制会自然拒绝或强脱敏后续请求。


---

## 5. 强化学习增强（概览）

### 5.1 全局权重 RL（rl_learning）

- 目标：在较长时间窗口上自动调整 α/β/γ/δ，使整体系统表现更好。
- 核心类：
  - `TrustWeights`：封装权重；
  - `QLearningOptimizer / OnlineRLOptimizer / RLTrustOptimizer / RLEngine`。
- 使用方式：
  - `Agent` 构造时用 `AgentConfig.trust_weights` 初始化；
  - 业务逻辑可在一定周期调用 `evolve_trust_weights(reward)`，基于最近的成功率/安全性反馈更新权重，然后通过 `TrustManager.update_weights()` 应用。

### 5.2 细粒度信任 RL（agents.trust_rl_agent）

- 目标：让每个 agent 学习“对特定目标 agent 在什么情况下应提高/降低信任”。
- 关键点：
  - 状态：信任分档 + 历史模式（最近交互结果序列）+ 风险等级；
  - 动作：离散的信任调整步长；
  - 奖励：综合交互结果与调整合理性；
  - Q-Table：为每个 from_agent 单独维护。
- 集成方式：
  - `TrustManager.add_interaction()` 前后分别计算 `trust_before` / `trust_after`；
  - 将二者及交互结果、风险等级等交给 `TrustRLManager.learn_from_interaction()` 学习；
  - 可选使用 `get_rl_trust_suggestion()` 给出“在当前 T 基础上进一步调整”的建议。

当前默认实现中，RL 部分主要作为**额外的分析/优化层**存在，实际信任值以解析公式为主，便于可解释性和稳定性。


---

## 6. 清理与扩展建议

- 运行产生的日志、results、blockchain/storage 文件可以按 `README.md` 中的建议定期清理，不影响核心逻辑。
- 若要做论文实验：
  - 可以围绕以下几个维度设计指标：
    - 攻击检测率 / 误报率；
    - 恶意 agent 信任值下降速度与恢复速度；
    - 不同 trust_threshold 与暴露策略下的任务成功率与信息泄露程度；
  - `results/` 和链文件可以作为原始实验数据归档。
- 未来扩展方向：
  - 将 RL 输出的权重真正上线到 `TrustManager.update_weights()`，形成自适应信任公式；
  - 将 `InterAgentSecurityManager` 的链式攻击结果也记录为 `security_event`，纳入 Risk(b)；
  - 对 `_adjust_task_input_by_trust` 的脱敏策略做更精细的类别控制。

以上就是当前版本下“信任 + 安全”设计的整体说明，详细实现可对应查看：

- `agents/trust_manager.py`
- `agent.py` 中的 `process_task`
- `inter_agent_security.py`
- `safety_module.py` 与 `security/` 目录
- `blockchain/chain.py`
- `rl_learning/rl_engine.py` 与 `agents/trust_rl_agent.py`
