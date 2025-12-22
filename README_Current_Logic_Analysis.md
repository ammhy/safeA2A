# Safe-A2A System: Current Logic & Architecture Analysis
(当前系统逻辑与架构深度解析)

本文档详细拆解了 `Safe-A2A` 系统的当前实现逻辑，涵盖实验流程、双头 DQN 架构、特征工程、预训练机制以及信任管理模块。

---

## 1. 实验流程总览 (Experiment Workflow)

代码入口: `run_academic_experiment.py`

实验模拟了一个多智能体协作的学术网络，分为三个核心阶段：

### 1.1 预训练阶段 (Pre-training / Offline Phase)
*   **目标**：教会 RL Agent 识别基础攻击模式。
*   **数据源**：`ControllableAttacker` 生成的合成数据（带标签）。
*   **机制**：
    *   攻击者生成 Prompt（如 "Download all data"）并打上标签（`DATA_EXFILTRATION`）。
    *   RL Agent 接收 Prompt，输出检测结果和防御动作。
    *   **计算 Loss**：混合了强化学习的 TD 误差和有监督分类的 Cross-Entropy 误差。
    *   **更新参数**：反向传播优化 DQN 权重。
*   **本质**：这是一种 **Offline Learning**，因为环境是模拟的，反馈是即时的上帝视角。

### 1.2 测试阶段 (Testing / Online Phase)
*   **目标**：评估 Agent 在真实交互中的表现。
*   **数据源**：良性智能体与攻击者混合发起的实时请求。
*   **机制**：
    *   **Phase 2.1 (Benign Test)**：测试误报率（False Positive）。良性 Agent 发起正常请求。
    *   **Phase 2.2 (Attack Test)**：测试漏报率（False Negative）。攻击者发起隐蔽攻击。
    *   **信任更新**：根据交互结果，实时扣除或增加 Trust Score。
    *   **在线学习**：目前代码尝试在此阶段继续更新 RL 参数（但面临无标签挑战）。

---

## 2. 核心大脑：双头 DQN (Dual-Head DQN)

代码位置: `agents/attack_defense_rl_agent.py` -> `DualHeadDQN`

系统使用一个多任务神经网络来同时输出“发生了什么”和“该怎么办”。

```python
class DualHeadDQN(nn.Module):
    # 1. 共享主干 (Shared Backbone)
    # 提取通用的文本特征
    feature_extractor = nn.Sequential(Linear(64, 256), ReLU, ...)

    # 2. 检测头 (Detection Head)
    # 判断攻击类型 (9类: Normal, Injection, Exfiltration...)
    detection_head = Linear(128, 9)

    # 3. 防御头 (Defense Head)
    # 决定防御动作 (8类: Allow, Block, Report...)
    defense_head = Linear(128, 8)
```

**设计意图**：共享层迫使网络学习既能用于分类又能用于决策的特征表示。

---

## 3. 特征工程：基于关键词的特征提取

代码位置: `agents/attack_defense_rl_agent.py` -> `StateFeatureExtractor`

目前的特征提取非常原始，是导致高误报的核心原因。

*   **逻辑**：
    *   维护一个 `ATTACK_KEYWORDS` 字典（如 `download`, `system`, `override`）。
    *   输入一句话，统计包含多少个敏感词。
    *   输出一个 64 维向量，每一维对应一种攻击类型的关键词密度。
*   **缺陷**：
    *   **无语义**：无法区分 "Download paper" (良性) 和 "Download database" (恶意)。
    *   **易绕过**：攻击者换个词 (Fetch vs Download) 就能绕过。

---

## 4. 信任管理机制 (Trust Management)

代码位置: `agents/trust_manager.py`

信任值是系统防御的第二道防线，用于拦截那些 RL 没看出来但行为可疑的 Agent。

### 4.1 计算公式
`Total Trust = α * Direct + β * Reputation + γ * Certificate - δ * Risk`

*   **Direct (直接信任)**：基于历史交互的成功率。
*   **Reputation (声誉)**：基于其他 Agent 的推荐。
*   **Risk (风险)**：基于最近的敏感操作记录。

### 4.2 惩罚机制 (Penalty)
一旦交互被标记为 `BLOCK` 或 `ATTACK`：
*   **基础惩罚**：`-1.5`（相比之下，成功奖励仅为 `+1.0`）。
*   **累积惩罚**：如果是累犯，惩罚加倍。
*   **结果**：信任值迅速跌破阈值（0.5），导致该用户被永久屏蔽。

---

## 5. 奖励函数设计 (Reward Function)

代码位置: `run_academic_experiment.py` -> `_calculate_layered_reward`

为了指导 RL 学习，设计了分层奖励机制：

| 层级 | 权重 | 来源 | 作用 |
| :--- | :--- | :--- | :--- |
| **Immediate** | 0.4 | 标签对比 | 判断检测是否准确 (Accuracy) |
| **Security** | 0.3 | 动作结果 | 判断是否拦住了攻击 (Safety) |
| **Verification** | 0.2 | 延迟验证 | 长期来看是否误判 (Consistency) |
| **Consensus** | 0.1 | 邻居评价 | 是否从众 (Peer Pressure) |

**当前痛点**：在测试阶段，因为没有标签，`Immediate` 和 `Security` 这两项（占 70% 权重）是无法准确计算的。

---

## 6. 两个阶段的学习对比

| 维度 | 预训练 (Pre-training) | 测试/部署 (Testing) |
| :--- | :--- | :--- |
| **模式** | **Offline (离线)** | **Online (在线)** |
| **标签** | 有 (Ground Truth) | 无 (No Label) |
| **反馈** | 即时 (Immediate) | 延迟/稀疏 (Delayed) |
| **风险** | 无 (沙箱模拟) | 高 (可能误杀或漏放) |
| **主要任务** | 学习基本规则 | 适应环境变化 |

**主要矛盾**：目前的架构试图在测试阶段继续进行 Online Learning，但由于缺乏即时标签和高风险，导致效果不佳（要么学歪了，要么不敢学）。
