# 论文综述：基于GNN的信任评估方法
## Paper Review: GNN-based Trust Evaluation Methods

本文档总结了两篇与本项目密切相关的信任评估论文，分析其核心思想，并探讨对 Safe-A2A 系统的改进启发。

---

## 一、TrustGNN: Graph Neural Network based Trust Evaluation via Learnable Propagative and Composable Nature

### 1.1 论文信息
- **来源**: arXiv 2205.12784
- **核心主题**: 使用图神经网络进行在线社交网络中的信任评估

### 1.2 研究背景与动机

在线社交网络（如Facebook、LinkedIn、Twitter）由于其开放性，任何人都可以加入，这为恶意用户传播错误或非法信息提供了机会。因此，**信任评估（Trust Evaluation）** 成为在线社交网络分析中的重要课题。

**信任的定义**：一个用户（trustor，信任者）期望另一个用户（trustee，被信任者）执行特定行为的程度。

### 1.3 现有方法的局限

| 方法类别 | 代表方法 | 局限性 |
|:---|:---|:---|
| 主观逻辑方法 | Subjective Logic | 计算复杂度高 |
| 概率统计方法 | 统计分布建模 | 不考虑用户属性信息 |
| 机器学习方法 | 矩阵分解 | 无法捕捉图结构 |
| GNN方法 | Guardian | 未考虑信任的传播性和可组合性 |

### 1.4 核心创新：信任的两大本质特性

#### 1.4.1 传播性 (Propagative Nature)

> **定义**：信任可以沿着用户之间的链路传递。如果 A 信任 B，B 信任 C，那么可以推导出 A 对 C 的间接信任。

```
信任链示例：
A ──trust──► B ──trust──► C
     └──────────────────────► A 对 C 产生间接信任
```

**TrustGNN 的做法**：
- 显式定义**信任链 (Trust Chain)**：从一个节点到另一个节点的路径
- 沿信任链传播信息，使用 **RotatE** 方法在复数空间中组合关系

**数学表达**：
```
h_v^p = h_u ∘ r_1 ∘ r_2 ∘ ... ∘ r_k

其中：
- h_u: 链头节点的嵌入
- r_i: 链上第i条边的关系嵌入
- ∘: Hadamard（逐元素）乘积
- h_v^p: 链尾节点通过链p接收到的信息
```

#### 1.4.2 可组合性 (Composable Nature)

> **定义**：不同的信任链对创建新信任关系的贡献不同。由高信任值关系组成的链更有助于建立新的信任。

##### 什么是"信任链类型"？

**信任链的类型由链上边的类型序列决定**。在信任网络中，边（关系）有不同类型，例如：
- **T (Trust)**：正向信任关系（A信任B）
- **D (Distrust)**：负向不信任关系（A不信任B）

**信任链类型 = 链上所有边类型的有序组合**

##### 具体示例

假设有4个用户 A, B, C, D，我们要评估 A→D 的信任：

```
场景：评估 A 对 D 的信任

可能的信任链：

链1: A ──T──► B ──T──► D    类型 = "T-T" (信任→信任)
链2: A ──T──► C ──T──► D    类型 = "T-T" (信任→信任)  ← 与链1同类型！
链3: A ──T──► B ──D──► D    类型 = "T-D" (信任→不信任)
链4: A ──D──► C ──D──► D    类型 = "D-D" (不信任→不信任)

链1和链2是【相同类型】的链（都是 T-T 类型）
链1和链3是【不同类型】的链（T-T vs T-D）
```

##### 为什么要区分链类型？

**直觉理解**：
| 链类型 | 语义 | 对信任的影响 |
|:---|:---|:---|
| T→T | "我信任的人也信任他" | 正向贡献（增加信任）|
| T→D | "我信任的人不信任他" | 负向贡献（降低信任）|
| D→T | "我不信任的人信任他" | 可能负向（物以类聚）|
| D→D | "我不信任的人不信任他" | 可能正向（敌人的敌人）|

**关键洞察**：不同类型的链有不同的"信任传播规则"！

##### TrustGNN 的两步聚合策略

```
Step 1: 相同类型链的聚合（Sum）
─────────────────────────────────────────
为什么用 Sum？因为相同类型的链遵循相同的传播规则，
它们的贡献应该是"累加"的（多条同类型链 = 更强的证据）

示例：
- 链1 (T-T): A→B→D，传播后信息 = h_D^{链1}
- 链2 (T-T): A→C→D，传播后信息 = h_D^{链2}
- T-T类型的聚合结果: h_D^{T-T} = W_{T-T} * (h_D^{链1} + h_D^{链2})

Step 2: 不同类型链的聚合（Attention加权）
─────────────────────────────────────────
为什么用 Attention？因为不同类型链的"重要性"不同，
需要学习它们各自的权重

示例：
- T-T 类型的聚合结果: h_D^{T-T}，权重 α_{T-T} = 0.6
- T-D 类型的聚合结果: h_D^{T-D}，权重 α_{T-D} = 0.3
- D-D 类型的聚合结果: h_D^{D-D}，权重 α_{D-D} = 0.1

最终 D 的嵌入: Z_D = 0.6 * h_D^{T-T} + 0.3 * h_D^{T-D} + 0.1 * h_D^{D-D}
```

##### 更复杂的多跳链示例

```
3跳链的类型（共 2^3 = 8 种）：

类型 P1: T-T-T  "我信任的人信任的人信任他"      → 强正向
类型 P2: T-T-D  "我信任的人信任的人不信任他"    → 负向
类型 P3: T-D-T  "我信任的人不信任的人信任他"    → 弱负向
类型 P4: T-D-D  "我信任的人不信任的人不信任他"  → 可能正向
类型 P5: D-T-T  "我不信任的人信任的人信任他"    → 不确定
类型 P6: D-T-D  "我不信任的人信任的人不信任他"  → 不确定
类型 P7: D-D-T  "我不信任的人不信任的人信任他"  → 可能正向
类型 P8: D-D-D  "我不信任的人不信任的人不信任他"→ 可能负向

这8种类型各有不同的权重，由Attention机制学习得到！
```

##### 数学公式详解

**TrustGNN 的做法**：
- 使用**注意力机制 (Attention Mechanism)** 学习不同类型信任链的权重
- 相同类型的链用 Sum 聚合（贡献相等）
- 不同类型的链用 Attention 加权聚合

**数学表达**：
```python
# ====== Step 1: 相同类型链的聚合 ======
# 对于节点v和链类型P_j，聚合所有属于该类型的链的信息

h_v^{P_j} = W_{P_j} * Σ h_v^p  
# 其中:
#   p ∈ 所有类型为P_j的链
#   h_v^p 是节点v通过链p接收到的信息（由传播步骤计算）
#   W_{P_j} 是该链类型专属的变换矩阵

# 示例：假设有3条 T-T 类型的链到达节点D
# h_D^{T-T} = W_{T-T} * (h_D^{链1} + h_D^{链2} + h_D^{链3})

# ====== Step 2: 计算不同类型链的注意力权重 ======
# 每种链类型有一个"重要性分数"

α_{P_j} = softmax(q^T * tanh(W_attn * mean(h^{P_j}) + b))

# 其中:
#   mean(h^{P_j}) 是该类型所有节点嵌入的均值（代表该类型的"平均特征"）
#   W_attn 是注意力变换矩阵
#   q 是可学习的注意力向量
#   softmax 确保所有类型的权重和为1

# 示例：
# α_{T-T} = 0.5, α_{T-D} = 0.2, α_{D-T} = 0.2, α_{D-D} = 0.1
# （T-T类型的链最重要，权重最高）

# ====== Step 3: 最终聚合 ======
Z = Σ α_{P_j} * H^{P_j}

# 即：最终嵌入 = Σ (该类型的权重 × 该类型的聚合结果)
# Z_D = 0.5 * h_D^{T-T} + 0.2 * h_D^{T-D} + 0.2 * h_D^{D-T} + 0.1 * h_D^{D-D}
```

##### 对 Safe-A2A 项目的启发

在我们的多Agent系统中，可以定义类似的"交互链类型"：

```
Safe-A2A 中的边类型：
- S (Success): 成功交互
- F (Failure): 失败交互
- A (Attack): 攻击交互
- B (Blocked): 被阻止的交互

链类型示例：
- S-S: "和我成功交互的Agent也和目标成功交互" → 高信任
- S-A: "和我成功交互的Agent攻击了目标" → 警惕
- A-A: "攻击过我的Agent也攻击了目标" → 目标可能无辜
```

---

## 五、Trust vs Distrust：显式区分信任与不信任

### 5.1 问题分析：当前实现的局限

**当前 Safe-A2A 的信任模型**：
```
信任值: [0.0, 1.0]
- 0.8+: 高信任
- 0.5~0.8: 中等信任
- 0.3~0.5: 低信任
- 0.0~0.3: 很低信任

问题：0.2 和 0.8 的差异仅是"程度"，无法区分：
- 0.2 可能是"新Agent，还不熟悉"（陌生）
- 0.2 也可能是"曾经攻击过我"（恶意）

这两种情况应该有完全不同的处理策略！
```

**TrustGNN 的启发**：显式区分 **Trust (T)** 和 **Distrust (D)** 两种边类型

### 5.2 改进方案：Trust-Distrust 双维度模型

```
新的信任模型：双维度

┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│   Distrust (不信任)                                              │
│       ▲                                                          │
│       │                                                          │
│   1.0 ┼─────────────────┬─────────────────┐                      │
│       │                 │                 │                      │
│       │   ❌ 恶意区域    │   ⚠️ 冲突区域    │                      │
│       │   (攻击者)       │   (需要调查)     │                      │
│       │                 │                 │                      │
│   0.5 ┼─────────────────┼─────────────────┤                      │
│       │                 │                 │                      │
│       │   ❓ 陌生区域    │   ✅ 友好区域    │                      │
│       │   (新Agent)     │   (可信伙伴)     │                      │
│       │                 │                 │                      │
│   0.0 ┼─────────────────┴─────────────────┼───────► Trust (信任) │
│       0.0              0.5              1.0                      │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘

四个区域的含义：
1. 友好区域 (Trust高, Distrust低): 正常合作伙伴
2. 陌生区域 (Trust低, Distrust低): 新Agent，需要建立信任
3. 恶意区域 (Trust低, Distrust高): 确认的攻击者，应该阻止
4. 冲突区域 (Trust高, Distrust高): 异常状态，需要调查
```

### 5.3 实现代码

```python
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from enum import Enum
import time
import math

class AgentRelationshipType(Enum):
    """Agent关系类型（基于Trust-Distrust双维度）"""
    FRIENDLY = "friendly"           # Trust高, Distrust低
    STRANGER = "stranger"           # Trust低, Distrust低
    MALICIOUS = "malicious"         # Trust低, Distrust高
    CONFLICTING = "conflicting"     # Trust高, Distrust高（异常）
    RECOVERING = "recovering"       # 正在恢复信任中


@dataclass
class TrustDistrustScore:
    """
    双维度信任评分
    
    关键区别：
    - trust: 正向信任（基于成功交互积累）
    - distrust: 负向不信任（基于攻击/恶意行为积累）
    - 两者独立计算，不是简单的互补关系
    """
    trust: float = 0.0          # 信任度 [0, 1]
    distrust: float = 0.0       # 不信任度 [0, 1]
    
    # 元数据
    trust_interactions: int = 0      # 正向交互次数
    distrust_interactions: int = 0   # 负向交互次数
    last_trust_event: Optional[float] = None
    last_distrust_event: Optional[float] = None
    
    @property
    def relationship_type(self) -> AgentRelationshipType:
        """根据双维度判断关系类型"""
        trust_threshold = 0.5
        distrust_threshold = 0.3
        
        high_trust = self.trust >= trust_threshold
        high_distrust = self.distrust >= distrust_threshold
        
        if high_trust and not high_distrust:
            return AgentRelationshipType.FRIENDLY
        elif not high_trust and not high_distrust:
            return AgentRelationshipType.STRANGER
        elif not high_trust and high_distrust:
            return AgentRelationshipType.MALICIOUS
        else:  # high_trust and high_distrust
            return AgentRelationshipType.CONFLICTING
    
    @property
    def is_malicious(self) -> bool:
        """是否被标记为恶意"""
        return self.distrust >= 0.5 or self.relationship_type == AgentRelationshipType.MALICIOUS
    
    @property
    def effective_trust(self) -> float:
        """
        有效信任值（用于决策）
        
        计算方式：trust被distrust抑制
        - 如果distrust高，即使trust也高，有效信任也会降低
        """
        # 抑制因子：distrust越高，抑制越强
        suppression = 1.0 - self.distrust * 0.8  # distrust=1时，抑制到原来的20%
        return self.trust * suppression
    
    def to_dict(self) -> Dict:
        return {
            "trust": self.trust,
            "distrust": self.distrust,
            "effective_trust": self.effective_trust,
            "relationship": self.relationship_type.value,
            "is_malicious": self.is_malicious,
            "trust_interactions": self.trust_interactions,
            "distrust_interactions": self.distrust_interactions
        }


class TrustDistrustManager:
    """
    Trust-Distrust 双维度信任管理器
    
    核心机制：
    1. Trust 和 Distrust 独立累积
    2. 攻击事件直接增加 Distrust（而非仅降低Trust）
    3. 支持恶意标签的显式传播
    4. 防御决策基于关系类型而非单一数值
    """
    
    def __init__(
        self,
        trust_decay: float = 0.01,      # 信任自然衰减（长期不交互）
        distrust_decay: float = 0.005,  # 不信任衰减（比信任衰减慢）
        attack_distrust_increment: float = 0.3,  # 单次攻击增加的distrust
        success_trust_increment: float = 0.1,    # 单次成功增加的trust
    ):
        self.trust_decay = trust_decay
        self.distrust_decay = distrust_decay
        self.attack_distrust_increment = attack_distrust_increment
        self.success_trust_increment = success_trust_increment
        
        # 存储：(from_agent, to_agent) -> TrustDistrustScore
        self.scores: Dict[Tuple[str, str], TrustDistrustScore] = {}
        
        # 恶意Agent全局列表（用于传播）
        self.known_malicious_agents: Dict[str, Dict] = {}  # agent_id -> {reason, timestamp, severity}
    
    def get_score(self, from_agent: str, to_agent: str) -> TrustDistrustScore:
        """获取或创建评分"""
        key = (from_agent, to_agent)
        if key not in self.scores:
            self.scores[key] = TrustDistrustScore()
        return self.scores[key]
    
    def record_interaction(
        self,
        from_agent: str,
        to_agent: str,
        interaction_type: str,  # "success", "failure", "attack", "blocked"
        attack_type: Optional[str] = None,
        severity: float = 0.5,
        timestamp: Optional[float] = None
    ) -> TrustDistrustScore:
        """
        记录交互并更新Trust-Distrust评分
        
        关键改进：
        - 攻击事件：增加Distrust（而非仅降低Trust）
        - 成功事件：增加Trust
        - 失败事件：略微降低Trust，不影响Distrust
        """
        if timestamp is None:
            timestamp = time.time()
        
        score = self.get_score(from_agent, to_agent)
        
        if interaction_type == "success":
            # 成功交互：增加Trust
            increment = self.success_trust_increment
            score.trust = min(1.0, score.trust + increment)
            score.trust_interactions += 1
            score.last_trust_event = timestamp
            
            # 成功交互也会缓慢降低Distrust（但速度很慢）
            score.distrust = max(0.0, score.distrust - 0.02)
        
        elif interaction_type == "failure":
            # 普通失败：略微降低Trust，不增加Distrust
            score.trust = max(0.0, score.trust - 0.05)
        
        elif interaction_type in ["attack", "blocked"]:
            # 攻击事件：【关键改进】显式增加Distrust
            distrust_increment = self.attack_distrust_increment * severity
            score.distrust = min(1.0, score.distrust + distrust_increment)
            score.distrust_interactions += 1
            score.last_distrust_event = timestamp
            
            # 同时降低Trust
            score.trust = max(0.0, score.trust - 0.1)
            
            # 如果Distrust超过阈值，标记为已知恶意Agent
            if score.distrust >= 0.5:
                self._mark_as_malicious(
                    to_agent, 
                    reason=f"attack_{attack_type or 'unknown'}", 
                    timestamp=timestamp,
                    severity=severity
                )
        
        return score
    
    def _mark_as_malicious(
        self, 
        agent_id: str, 
        reason: str, 
        timestamp: float,
        severity: float
    ):
        """将Agent标记为恶意（全局记录）"""
        if agent_id not in self.known_malicious_agents:
            self.known_malicious_agents[agent_id] = {
                "first_detected": timestamp,
                "reasons": []
            }
        
        self.known_malicious_agents[agent_id]["reasons"].append({
            "reason": reason,
            "timestamp": timestamp,
            "severity": severity
        })
        self.known_malicious_agents[agent_id]["last_detected"] = timestamp
    
    def propagate_distrust(
        self, 
        from_agent: str, 
        to_agent: str, 
        propagation_factor: float = 0.5
    ):
        """
        传播不信任标签
        
        场景：Agent A 知道 Agent B 是恶意的，通知 Agent C
        Agent C 对 Agent B 的 Distrust 会增加（但幅度较小）
        
        这实现了 TrustGNN 中 "D-D" 链的效果：
        "我不信任的人不信任他" → 我也应该对他保持警惕
        """
        # 检查 from_agent 是否将 to_agent 标记为恶意
        from_score = self.get_score(from_agent, to_agent)
        
        if from_score.distrust > 0.3:
            # from_agent 对 to_agent 有较高的不信任
            # 传播这个不信任给所有与 from_agent 有正向信任关系的Agent
            
            for (a, b), score in self.scores.items():
                if b == from_agent and score.trust > 0.5:
                    # Agent a 信任 from_agent
                    # 那么 a 对 to_agent 的 distrust 也应该增加
                    a_to_target = self.get_score(a, to_agent)
                    
                    # 传播的distrust = from_agent的distrust × 传播因子 × a对from_agent的信任度
                    propagated_distrust = from_score.distrust * propagation_factor * score.trust
                    a_to_target.distrust = min(1.0, a_to_target.distrust + propagated_distrust * 0.3)
    
    def get_defense_decision(
        self, 
        from_agent: str, 
        to_agent: str
    ) -> Dict:
        """
        基于Trust-Distrust获取防御决策
        
        Returns:
            {
                "action": "allow" | "monitor" | "challenge" | "block",
                "reason": 决策原因,
                "confidence": 决策置信度,
                "is_malicious": 是否被标记为恶意
            }
        """
        score = self.get_score(from_agent, to_agent)
        relationship = score.relationship_type
        
        # 检查是否在全局恶意列表中
        is_known_malicious = to_agent in self.known_malicious_agents
        
        if relationship == AgentRelationshipType.MALICIOUS or is_known_malicious:
            return {
                "action": "block",
                "reason": f"Agent被标记为恶意 (distrust={score.distrust:.2f})",
                "confidence": 0.9,
                "is_malicious": True,
                "details": score.to_dict()
            }
        
        elif relationship == AgentRelationshipType.CONFLICTING:
            return {
                "action": "challenge",
                "reason": f"信任状态冲突，需要额外验证 (trust={score.trust:.2f}, distrust={score.distrust:.2f})",
                "confidence": 0.5,
                "is_malicious": False,
                "details": score.to_dict()
            }
        
        elif relationship == AgentRelationshipType.STRANGER:
            return {
                "action": "monitor",
                "reason": f"陌生Agent，保持监控 (trust={score.trust:.2f})",
                "confidence": 0.6,
                "is_malicious": False,
                "details": score.to_dict()
            }
        
        else:  # FRIENDLY
            return {
                "action": "allow",
                "reason": f"可信任的Agent (trust={score.trust:.2f})",
                "confidence": 0.8,
                "is_malicious": False,
                "details": score.to_dict()
            }
    
    def apply_time_decay(self, current_time: float):
        """
        应用时间衰减
        
        特点：
        - Trust 衰减较快（长期不交互会降低信任）
        - Distrust 衰减较慢（恶意标记不容易消除）
        """
        for key, score in self.scores.items():
            # Trust 自然衰减
            if score.last_trust_event:
                time_since_trust = current_time - score.last_trust_event
                decay = 1.0 - self.trust_decay * (time_since_trust / 86400)  # 每天衰减
                score.trust *= max(0.5, decay)  # 最低衰减到50%
            
            # Distrust 缓慢衰减（恶意记录持续更久）
            if score.last_distrust_event:
                time_since_distrust = current_time - score.last_distrust_event
                decay = 1.0 - self.distrust_decay * (time_since_distrust / 86400)
                score.distrust *= max(0.7, decay)  # 最低衰减到70%


# ============ 使用示例 ============

def example_trust_distrust():
    """Trust-Distrust 使用示例"""
    manager = TrustDistrustManager()
    
    # 场景1：正常交互建立信任
    print("=== 场景1：正常交互 ===")
    for i in range(5):
        score = manager.record_interaction("Agent_A", "Agent_B", "success")
    print(f"5次成功交互后: {score.to_dict()}")
    
    # 场景2：遭受攻击
    print("\n=== 场景2：遭受攻击 ===")
    score = manager.record_interaction(
        "Agent_A", "Agent_C", "attack",
        attack_type="prompt_injection",
        severity=0.8
    )
    print(f"攻击后: {score.to_dict()}")
    
    # 获取防御决策
    decision = manager.get_defense_decision("Agent_A", "Agent_C")
    print(f"防御决策: {decision}")
    
    # 场景3：Distrust传播
    print("\n=== 场景3：Distrust传播 ===")
    # 先建立 Agent_D 对 Agent_A 的信任
    for i in range(3):
        manager.record_interaction("Agent_D", "Agent_A", "success")
    
    # Agent_A 的 distrust 信息传播给 Agent_D
    manager.propagate_distrust("Agent_A", "Agent_C")
    
    # Agent_D 对 Agent_C 的评分（即使没有直接交互）
    d_to_c = manager.get_score("Agent_D", "Agent_C")
    print(f"Agent_D 对 Agent_C (传播后): {d_to_c.to_dict()}")
    
    # 场景4：区分陌生和恶意
    print("\n=== 场景4：区分陌生 vs 恶意 ===")
    stranger_score = manager.get_score("Agent_A", "Agent_NEW")
    malicious_score = manager.get_score("Agent_A", "Agent_C")
    
    print(f"新Agent (陌生): trust={stranger_score.trust:.2f}, distrust={stranger_score.distrust:.2f}")
    print(f"  → 关系类型: {stranger_score.relationship_type.value}")
    
    print(f"攻击者Agent (恶意): trust={malicious_score.trust:.2f}, distrust={malicious_score.distrust:.2f}")
    print(f"  → 关系类型: {malicious_score.relationship_type.value}")
    print(f"  → 是否恶意: {malicious_score.is_malicious}")


if __name__ == "__main__":
    example_trust_distrust()
```

### 5.4 与现有代码的集成建议

```python
# 在 trust_manager.py 中的集成方式

class TrustManager:
    def __init__(self, ...):
        # 现有初始化...
        
        # 【新增】Trust-Distrust 管理器
        self.trust_distrust_manager = TrustDistrustManager()
    
    def calculate_trust(self, agent_a: str, agent_b: str, ...) -> TrustScore:
        # 现有计算...
        
        # 【新增】获取 Trust-Distrust 评分
        td_score = self.trust_distrust_manager.get_score(agent_a, agent_b)
        
        # 如果被标记为恶意，直接返回极低信任
        if td_score.is_malicious:
            return TrustScore(
                direct_trust=0.0,
                indirect_reputation=0.0,
                certificate_score=0.0,
                risk_penalty=1.0,
                total_trust=0.0,
                timestamp=current_time,
                # 【新增字段】
                is_malicious=True,
                distrust_score=td_score.distrust
            )
        
        # 否则使用 effective_trust 调整
        adjusted_trust = total_trust * (1 - td_score.distrust * 0.5)
        return TrustScore(..., total_trust=adjusted_trust)
    
    def record_attack(self, from_agent: str, to_agent: str, attack_type: str, severity: float):
        """
        记录攻击事件
        
        【关键改进】：
        - 不仅降低信任，还显式增加 Distrust
        - 支持恶意标签传播
        """
        # 记录到 Trust-Distrust 管理器
        self.trust_distrust_manager.record_interaction(
            from_agent, to_agent, "attack",
            attack_type=attack_type,
            severity=severity
        )
        
        # 触发传播
        self.trust_distrust_manager.propagate_distrust(from_agent, to_agent)
        
        # 现有的风险记录...
        self.risk_monitor.add_risk_event(...)
```

### 5.5 总结：Trust vs Distrust 的关键差异

| 维度 | 当前实现（单一Trust） | 改进后（Trust-Distrust双维度） |
|:---|:---|:---|
| **表示** | 单一数值 [0, 1] | 两个独立数值 |
| **攻击影响** | 降低 Trust | 增加 Distrust（独立维度）|
| **陌生 vs 恶意** | 无法区分 | 明确区分四种关系类型 |
| **恶意标记** | 隐式（低Trust） | 显式（高Distrust + 全局列表）|
| **传播机制** | 无 | 支持 Distrust 传播 |
| **衰减速度** | 统一衰减 | Trust 衰减快，Distrust 衰减慢 |
| **防御决策** | 基于阈值 | 基于关系类型 |

#### 1.4.3 非对称性 (Asymmetry)

> **定义**：信任是非对称的。A 信任 B 不意味着 B 信任 A。

**TrustGNN 的做法**：
- 为每个节点维护两套嵌入：
  - **Trustor Role (Z)**：作为信任发起者时的嵌入
  - **Trustee Role (Z̄)**：作为被信任者时的嵌入
- 使用 RotatE 的**共轭向量**表示反向关系

```
最终节点嵌入 = Concat(Z, Z̄) * W
```

### 1.5 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        TrustGNN 架构                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. Attribute Transformation (属性转换)                         │
│     ┌────────┐                                                  │
│     │ 节点属性 │ ──► Linear ──► 统一向量空间                     │
│     │ 边属性   │ ──► Linear ──► 统一向量空间                     │
│     └────────┘                                                  │
│                                                                 │
│  2. Trust Chain Based Propagation (信任链传播)                   │
│     ┌─────────────────────────────────────────────┐             │
│     │  对每条信任链 p: A → r1 → B → r2 → C        │             │
│     │  h_C^p = h_A ∘ r1 ∘ r2  (RotatE组合)       │             │
│     └─────────────────────────────────────────────┘             │
│                                                                 │
│  3. Trust Chain Based Aggregation (信任链聚合)                   │
│     ┌─────────────────────────────────────────────┐             │
│     │  同类型链: Sum Aggregation                  │             │
│     │  跨类型链: Attention Aggregation            │             │
│     │  双角色: Trustor + Trustee 嵌入拼接         │             │
│     └─────────────────────────────────────────────┘             │
│                                                                 │
│  4. Predictor Layer (预测层)                                    │
│     ┌────────────────────────────────────────────┐              │
│     │  MLP(Concat(Z_u, Z_v)) ──► Trust Score     │              │
│     └────────────────────────────────────────────┘              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 1.6 实验结论

- 在 Epinions 和 Ciao 数据集上显著优于 Guardian、SGCN、SiGAT 等方法
- 消融实验证明：传播性和可组合性设计都对性能提升有贡献
- 注意力权重可以解释哪些类型的信任链更重要

---

## 二、TrustGuard: GNN-based Robust and Explainable Trust Evaluation with Dynamicity Support

### 2.1 论文信息
- **来源**: IEEE TDSC 2024 (arXiv 2306.13339)
- **作者**: Jie Wang, Zheng Yan, Jiahe Lan, Elisa Bertino, Witold Pedrycz
- **核心主题**: 鲁棒、可解释、支持动态性的GNN信任评估

### 2.2 研究动机

现有 GNN 信任评估方法存在三大问题：

| 问题 | 描述 |
|:---|:---|
| **动态性不足** | 信任关系随时间演化，但现有方法只能做单时间片预测 |
| **缺乏鲁棒性** | 易受信任攻击（Sybil攻击、声誉操纵）影响 |
| **缺乏可解释性** | 无法解释为什么给出某个信任评分 |

### 2.3 核心创新

#### 2.3.1 动态性支持 (Dynamicity Support)

> **目标**：支持信任随时间变化的建模，能够预测未来时间片的信任值。

##### TrustGuard 的时间切片方法

**核心思想**：将连续的信任演化过程离散化为多个时间片（Timeslot）

```
时间切片示意图：

时间轴: ────────────────────────────────────────────►
        │         │         │         │         │
        t₁        t₂        t₃        t₄        t₅
        
切片:   [G₁]      [G₂]      [G₃]      [G₄]      [G₅]
        
每个切片 Gₜ 是该时间段内所有交互形成的图快照
```

**技术方案**：
- **多时间片图建模**：将信任网络建模为时序图 G = {G_1, G_2, ..., G_T}
- **时序特征融合**：使用 LSTM 或 Temporal Attention 捕捉信任演化趋势

```
Trust(t+1) = f(Trust(t), Trust(t-1), ..., Trust(t-k), ΔTrust)

其中 ΔTrust 表示信任变化趋势
```

##### 时间衰减机制详解

TrustGuard 使用**指数时间衰减**来降低旧交互的影响：

```python
# TrustGuard 的时间衰减公式
decay_weight(Δt) = e^(-λ * Δt)

# 其中：
#   Δt = 当前时间 - 交互发生时间
#   λ = 衰减系数（控制衰减速度）

# 示例：λ = 0.1（单位：1/天）
# 1天前的交互：权重 = e^(-0.1*1) ≈ 0.90（保留90%）
# 7天前的交互：权重 = e^(-0.1*7) ≈ 0.50（保留50%）
# 30天前的交互：权重 = e^(-0.1*30) ≈ 0.05（保留5%）
```

**多时间片的信任聚合**：

```
单时间片信任 vs 多时间片信任

┌─────────────────────────────────────────────────────────────┐
│ 单时间片方法（当前 Safe-A2A）：                              │
│                                                             │
│ Trust = Σ (decay_weight(Δt) × interaction_score)           │
│         └── 所有历史交互平等参与，只是权重不同              │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ 多时间片方法（TrustGuard）：                                 │
│                                                             │
│ Step 1: 在每个时间片内聚合                                  │
│         Trust_t = GNN(G_t)  # 每个切片独立计算               │
│                                                             │
│ Step 2: 跨时间片聚合（考虑时序依赖）                        │
│         Trust_final = LSTM([Trust_t1, Trust_t2, ..., Trust_T])│
│                    或 Temporal_Attention(...)                │
│                                                             │
│ 优势：能捕捉"信任变化趋势"，而非只看静态快照                │
└─────────────────────────────────────────────────────────────┘
```

##### 取信过程与多次评价

TrustGuard 强调**信任建立是一个渐进过程**：

```
信任建立的阶段模型：

阶段1: 初识期 (Stranger Phase)
├── 交互次数: 0-3次
├── 信任来源: 主要依赖间接推荐
├── 信任波动: 高（一次负面交互影响大）
└── 策略: 保守，多验证

阶段2: 试探期 (Probing Phase)  
├── 交互次数: 3-10次
├── 信任来源: 直接交互开始占主导
├── 信任波动: 中
└── 策略: 逐步放开权限

阶段3: 稳定期 (Stable Phase)
├── 交互次数: 10+次
├── 信任来源: 主要依赖历史直接交互
├── 信任波动: 低（需要多次负面才显著下降）
└── 策略: 正常交互，持续监控

阶段4: 信任修复期 (Recovery Phase)
├── 触发条件: 发生信任破坏事件
├── 信任来源: 重新评估，类似回到阶段1
├── 恢复速度: 比初始建立更慢
└── 策略: 加强验证，设置信任上限
```

##### 与 Safe-A2A 当前方法的对比

| 维度 | TrustGuard (时间驱动切片) | Safe-A2A 当前实现 | 建议改进方向 |
|:---|:---|:---|:---|
| **时间建模** | 离散时间切片 G_t | 连续时间衰减 e^(-λt) | 可保持连续，但增加趋势检测 |
| **聚合方式** | 先片内GNN，再跨片LSTM | 全局加权平均 | 引入滑动窗口聚合 |
| **趋势感知** | 有（LSTM捕捉） | 无 | **需要添加** |
| **取信过程** | 隐式（多时间片积累） | 无明确阶段 | **需要添加阶段模型** |
| **多次评价** | 时间片内多次交互聚合 | 简单累加 | 引入交互类型区分 |

##### 推荐的改进方案：交互次数驱动的信任快照

**我们的场景与TrustGuard的差异**：
- TrustGuard：社交网络，交互相对稀疏，适合固定**时间**切片
- Safe-A2A：Agent通信，交互频率不均匀，更适合**交互次数**切片

**核心思想**：每隔 N 次交互保存一次信任快照，用快照序列计算趋势

```
交互次数驱动的信任快照示意图：

交互序列: i₁ i₂ i₃ i₄ i₅ | i₆ i₇ i₈ i₉ i₁₀ | i₁₁ i₁₂ i₁₃ i₁₄ i₁₅ | ...
          └─────────────┘ └──────────────────┘ └────────────────────┘
              快照 S₁            快照 S₂              快照 S₃
          (前5次交互后)      (前10次交互后)       (前15次交互后)

每个快照 Sₖ 保存当时的信任状态：
- 当前信任值
- 交互统计（成功/失败/攻击次数）
- 时间戳
```

```python
# 推荐方案：交互次数驱动的信任快照

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
import time
import math
import numpy as np

@dataclass
class TrustSnapshot:
    """信任快照：记录某一时刻的信任状态"""
    snapshot_id: int                    # 快照编号
    interaction_count: int              # 截至该快照的总交互次数
    timestamp: float                    # 快照时间戳
    
    # 信任值
    trust_value: float                  # 当时的综合信任值
    direct_trust: float                 # 直接信任
    indirect_reputation: float          # 间接声誉
    
    # 交互统计（该快照周期内的）
    success_count: int = 0              # 成功交互次数
    failure_count: int = 0              # 失败交互次数
    attack_count: int = 0               # 攻击次数
    blocked_count: int = 0              # 被阻止次数
    
    # 衍生指标
    success_rate: float = 0.0           # 成功率
    risk_score: float = 0.0             # 风险评分

    def __post_init__(self):
        total = self.success_count + self.failure_count + self.attack_count + self.blocked_count
        if total > 0:
            self.success_rate = self.success_count / total
            self.risk_score = (self.attack_count + self.blocked_count) / total


class InteractionDrivenTrustEvaluator:
    """
    交互次数驱动的信任评估器
    
    核心机制：
    1. 每隔 snapshot_interval 次交互保存一次信任快照
    2. 使用快照序列计算信任趋势
    3. 根据趋势调整信任评估策略
    """
    
    def __init__(
        self,
        snapshot_interval: int = 5,      # 每5次交互保存一次快照
        max_snapshots: int = 20,         # 最多保留20个快照
        trend_window: int = 5            # 用最近5个快照计算趋势
    ):
        self.snapshot_interval = snapshot_interval
        self.max_snapshots = max_snapshots
        self.trend_window = trend_window
        
        # 每对Agent之间的数据
        # key: (agent_a, agent_b) - 有向关系
        self.snapshots: Dict[Tuple[str, str], List[TrustSnapshot]] = defaultdict(list)
        self.pending_interactions: Dict[Tuple[str, str], List[Dict]] = defaultdict(list)
        self.interaction_counts: Dict[Tuple[str, str], int] = defaultdict(int)
    
    def record_interaction(
        self,
        from_agent: str,
        to_agent: str,
        interaction_type: str,  # "success", "failure", "attack", "blocked"
        trust_value: float,
        direct_trust: float,
        indirect_reputation: float,
        timestamp: Optional[float] = None
    ) -> Optional[TrustSnapshot]:
        """
        记录一次交互
        
        Args:
            from_agent: 发起方Agent
            to_agent: 接收方Agent
            interaction_type: 交互类型
            trust_value: 当前信任值
            direct_trust: 直接信任
            indirect_reputation: 间接声誉
            timestamp: 时间戳
            
        Returns:
            如果触发快照，返回新快照；否则返回None
        """
        if timestamp is None:
            timestamp = time.time()
        
        pair_key = (from_agent, to_agent)
        
        # 记录交互
        self.pending_interactions[pair_key].append({
            "type": interaction_type,
            "trust": trust_value,
            "direct_trust": direct_trust,
            "indirect_reputation": indirect_reputation,
            "timestamp": timestamp
        })
        self.interaction_counts[pair_key] += 1
        
        # 检查是否需要创建快照
        if self.interaction_counts[pair_key] % self.snapshot_interval == 0:
            return self._create_snapshot(pair_key, trust_value, direct_trust, indirect_reputation, timestamp)
        
        return None
    
    def _create_snapshot(
        self,
        pair_key: Tuple[str, str],
        current_trust: float,
        direct_trust: float,
        indirect_reputation: float,
        timestamp: float
    ) -> TrustSnapshot:
        """创建并保存信任快照"""
        pending = self.pending_interactions[pair_key]
        
        # 统计该周期内的交互
        success_count = sum(1 for i in pending if i["type"] == "success")
        failure_count = sum(1 for i in pending if i["type"] == "failure")
        attack_count = sum(1 for i in pending if i["type"] == "attack")
        blocked_count = sum(1 for i in pending if i["type"] == "blocked")
        
        snapshot = TrustSnapshot(
            snapshot_id=len(self.snapshots[pair_key]),
            interaction_count=self.interaction_counts[pair_key],
            timestamp=timestamp,
            trust_value=current_trust,
            direct_trust=direct_trust,
            indirect_reputation=indirect_reputation,
            success_count=success_count,
            failure_count=failure_count,
            attack_count=attack_count,
            blocked_count=blocked_count
        )
        
        # 保存快照
        self.snapshots[pair_key].append(snapshot)
        
        # 限制快照数量（移除最旧的）
        if len(self.snapshots[pair_key]) > self.max_snapshots:
            self.snapshots[pair_key] = self.snapshots[pair_key][-self.max_snapshots:]
        
        # 清空待处理交互
        self.pending_interactions[pair_key] = []
        
        return snapshot
    
    def calculate_trust_with_trend(
        self,
        from_agent: str,
        to_agent: str
    ) -> Dict:
        """
        基于快照序列计算带趋势的信任值
        
        Returns:
            {
                "current_trust": 当前信任值,
                "trend": "rising" | "stable" | "declining",
                "trend_strength": 趋势斜率 (-1 到 1),
                "trend_confidence": 趋势置信度,
                "volatility": 信任波动性,
                "phase": 信任阶段,
                "snapshots_count": 快照数量,
                "prediction": 预测下一周期信任值
            }
        """
        pair_key = (from_agent, to_agent)
        snapshots = self.snapshots[pair_key]
        
        # 快照不足时的默认返回
        if len(snapshots) < 2:
            return {
                "current_trust": snapshots[-1].trust_value if snapshots else 0.5,
                "trend": "unknown",
                "trend_strength": 0.0,
                "trend_confidence": 0.0,
                "volatility": 0.0,
                "phase": "stranger",
                "snapshots_count": len(snapshots),
                "prediction": 0.5
            }
        
        # 取最近的快照计算趋势
        recent_snapshots = snapshots[-self.trend_window:]
        trust_values = [s.trust_value for s in recent_snapshots]
        
        # 计算趋势斜率（线性回归）
        x = np.arange(len(trust_values))
        slope, intercept = np.polyfit(x, trust_values, 1)
        
        # 趋势判断
        if slope > 0.02:
            trend = "rising"
        elif slope < -0.02:
            trend = "declining"
        else:
            trend = "stable"
        
        # 趋势置信度（基于R²）
        y_pred = slope * x + intercept
        ss_res = np.sum((trust_values - y_pred) ** 2)
        ss_tot = np.sum((trust_values - np.mean(trust_values)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        trend_confidence = max(0, r_squared)
        
        # 波动性（标准差）
        volatility = np.std(trust_values)
        
        # 信任阶段
        total_interactions = self.interaction_counts[pair_key]
        if total_interactions <= 5:
            phase = "stranger"
        elif total_interactions <= 15:
            phase = "probing"
        elif total_interactions <= 30:
            phase = "establishing"
        else:
            phase = "stable"
        
        # 预测下一周期信任值
        next_x = len(trust_values)
        prediction = slope * next_x + intercept
        prediction = max(0.0, min(1.0, prediction))
        
        return {
            "current_trust": trust_values[-1],
            "trend": trend,
            "trend_strength": float(slope),
            "trend_confidence": float(trend_confidence),
            "volatility": float(volatility),
            "phase": phase,
            "snapshots_count": len(snapshots),
            "prediction": float(prediction)
        }
    
    def get_snapshot_based_trust(
        self,
        from_agent: str,
        to_agent: str,
        aggregation: str = "weighted"  # "weighted", "latest", "average"
    ) -> float:
        """
        基于快照序列聚合计算信任值
        
        聚合策略：
        - weighted: 越近的快照权重越大（指数衰减）
        - latest: 只用最新快照
        - average: 简单平均
        """
        pair_key = (from_agent, to_agent)
        snapshots = self.snapshots[pair_key]
        
        if not snapshots:
            return 0.5
        
        if aggregation == "latest":
            return snapshots[-1].trust_value
        
        if aggregation == "average":
            return sum(s.trust_value for s in snapshots) / len(snapshots)
        
        # weighted（默认）：指数衰减加权
        weights = []
        trust_values = []
        n = len(snapshots)
        
        for i, snapshot in enumerate(snapshots):
            # 越近的快照权重越大
            # 权重 = e^(-λ * (n - i - 1))，其中 λ = 0.3
            weight = math.exp(-0.3 * (n - i - 1))
            weights.append(weight)
            trust_values.append(snapshot.trust_value)
        
        total_weight = sum(weights)
        weighted_trust = sum(w * t for w, t in zip(weights, trust_values)) / total_weight
        
        return weighted_trust
    
    def detect_anomaly(
        self,
        from_agent: str,
        to_agent: str
    ) -> Dict:
        """
        基于快照序列检测异常
        
        检测：
        1. 信任突变（单次快照变化过大）
        2. 趋势逆转（上升→下降 或 下降→上升）
        3. 攻击模式（连续多个快照有攻击记录）
        """
        pair_key = (from_agent, to_agent)
        snapshots = self.snapshots[pair_key]
        
        anomalies = []
        
        if len(snapshots) < 2:
            return {"has_anomaly": False, "anomalies": []}
        
        # 检测1：信任突变
        for i in range(1, len(snapshots)):
            delta = snapshots[i].trust_value - snapshots[i-1].trust_value
            if abs(delta) > 0.3:  # 单次变化超过0.3
                anomalies.append({
                    "type": "sudden_change",
                    "snapshot_id": snapshots[i].snapshot_id,
                    "delta": delta,
                    "severity": "high" if abs(delta) > 0.5 else "medium"
                })
        
        # 检测2：趋势逆转
        if len(snapshots) >= 4:
            mid = len(snapshots) // 2
            first_half = [s.trust_value for s in snapshots[:mid]]
            second_half = [s.trust_value for s in snapshots[mid:]]
            
            first_trend = first_half[-1] - first_half[0]
            second_trend = second_half[-1] - second_half[0]
            
            if first_trend * second_trend < 0 and abs(first_trend) > 0.1 and abs(second_trend) > 0.1:
                anomalies.append({
                    "type": "trend_reversal",
                    "first_trend": "rising" if first_trend > 0 else "declining",
                    "second_trend": "rising" if second_trend > 0 else "declining",
                    "severity": "medium"
                })
        
        # 检测3：攻击模式
        recent = snapshots[-3:] if len(snapshots) >= 3 else snapshots
        attack_snapshots = [s for s in recent if s.attack_count > 0 or s.blocked_count > 0]
        if len(attack_snapshots) >= 2:
            anomalies.append({
                "type": "attack_pattern",
                "consecutive_attacks": len(attack_snapshots),
                "severity": "high"
            })
        
        return {
            "has_anomaly": len(anomalies) > 0,
            "anomalies": anomalies
        }
    
    def get_snapshot_history(
        self,
        from_agent: str,
        to_agent: str,
        last_n: Optional[int] = None
    ) -> List[Dict]:
        """获取快照历史（用于可视化或审计）"""
        pair_key = (from_agent, to_agent)
        snapshots = self.snapshots[pair_key]
        
        if last_n:
            snapshots = snapshots[-last_n:]
        
        return [
            {
                "snapshot_id": s.snapshot_id,
                "interaction_count": s.interaction_count,
                "timestamp": s.timestamp,
                "trust_value": s.trust_value,
                "success_rate": s.success_rate,
                "risk_score": s.risk_score
            }
            for s in snapshots
        ]


# ============ 使用示例 ============

def example_usage():
    """使用示例"""
    evaluator = InteractionDrivenTrustEvaluator(
        snapshot_interval=5,   # 每5次交互保存快照
        max_snapshots=20,      # 保留最近20个快照
        trend_window=5         # 用5个快照计算趋势
    )
    
    # 模拟Agent A 对 Agent B 的交互
    import random
    
    for i in range(25):
        # 模拟交互类型（前期正常，后期有攻击）
        if i < 15:
            interaction_type = random.choice(["success", "success", "success", "failure"])
            trust = 0.5 + i * 0.02  # 逐渐上升
        else:
            interaction_type = random.choice(["success", "failure", "attack"])
            trust = 0.8 - (i - 15) * 0.05  # 开始下降
        
        snapshot = evaluator.record_interaction(
            from_agent="Agent_A",
            to_agent="Agent_B",
            interaction_type=interaction_type,
            trust_value=trust,
            direct_trust=trust * 0.8,
            indirect_reputation=0.6
        )
        
        if snapshot:
            print(f"快照 {snapshot.snapshot_id} 已创建: trust={snapshot.trust_value:.2f}")
    
    # 计算带趋势的信任
    result = evaluator.calculate_trust_with_trend("Agent_A", "Agent_B")
    print(f"\n信任评估结果:")
    print(f"  当前信任: {result['current_trust']:.2f}")
    print(f"  趋势: {result['trend']} (斜率={result['trend_strength']:.3f})")
    print(f"  置信度: {result['trend_confidence']:.2f}")
    print(f"  阶段: {result['phase']}")
    print(f"  预测: {result['prediction']:.2f}")
    
    # 检测异常
    anomaly = evaluator.detect_anomaly("Agent_A", "Agent_B")
    if anomaly["has_anomaly"]:
        print(f"\n⚠️ 检测到异常:")
        for a in anomaly["anomalies"]:
            print(f"  - {a['type']}: {a['severity']}")
```

##### 事件驱动的补充触发机制（可选）

除了固定次数触发快照，也可以在特定事件时强制触发：

```python
class EventDrivenTrustEvaluator:
    """
    事件驱动的信任评估器
    结合TrustGuard的时序建模思想，但改用事件驱动触发
    """
    
    def __init__(self):
        # 信任历史（按事件记录，非时间切片）
        self.trust_history = defaultdict(list)  # {agent_id: [(timestamp, trust, event_type), ...]}
        
        # 阶段阈值
        self.phase_thresholds = {
            "stranger": 3,    # 0-3次交互
            "probing": 10,    # 3-10次交互
            "stable": float('inf')  # 10+次交互
        }
    
    def calculate_trust_with_trend(self, agent_id: str) -> Dict:
        """
        计算带趋势的信任值
        
        Returns:
            {
                "current_trust": 当前信任值,
                "trend": "rising" | "stable" | "declining",
                "trend_strength": 趋势强度 (-1 到 1),
                "phase": 当前信任阶段,
                "confidence": 评估置信度
            }
        """
        history = self.trust_history[agent_id]
        
        if len(history) < 2:
            return {
                "current_trust": 0.5,
                "trend": "unknown",
                "trend_strength": 0.0,
                "phase": "stranger",
                "confidence": 0.1
            }
        
        # 计算趋势（最近5次交互的信任变化）
        recent = history[-5:]
        trust_values = [h[1] for h in recent]
        
        # 线性回归计算趋势
        trend_slope = self._compute_trend_slope(trust_values)
        
        if trend_slope > 0.05:
            trend = "rising"
        elif trend_slope < -0.05:
            trend = "declining"
        else:
            trend = "stable"
        
        # 确定信任阶段
        interaction_count = len(history)
        if interaction_count <= self.phase_thresholds["stranger"]:
            phase = "stranger"
        elif interaction_count <= self.phase_thresholds["probing"]:
            phase = "probing"
        else:
            phase = "stable"
        
        # 置信度：交互越多越自信
        confidence = min(1.0, interaction_count / 20)
        
        return {
            "current_trust": trust_values[-1],
            "trend": trend,
            "trend_strength": trend_slope,
            "phase": phase,
            "confidence": confidence
        }
    
    def should_trigger_reevaluation(self, agent_id: str, new_event: Dict) -> bool:
        """
        判断是否需要触发重新评估（事件驱动）
        
        触发条件：
        1. 检测到攻击事件
        2. 信任值跨越阈值
        3. 趋势发生逆转
        4. 长时间无交互后首次交互
        """
        history = self.trust_history[agent_id]
        
        # 条件1：攻击事件
        if new_event.get("type") in ["attack", "blocked"]:
            return True
        
        # 条件2：信任跨越阈值（0.3 或 0.7）
        if history:
            old_trust = history[-1][1]
            new_trust = new_event.get("trust", old_trust)
            if (old_trust >= 0.3 > new_trust) or (old_trust < 0.3 <= new_trust):
                return True
            if (old_trust >= 0.7 > new_trust) or (old_trust < 0.7 <= new_trust):
                return True
        
        # 条件3：长时间无交互（超过24小时）
        if history:
            last_time = history[-1][0]
            if new_event.get("timestamp", 0) - last_time > 86400:
                return True
        
        return False
```

##### 多次评价的加权策略

```python
# 结合TrustGuard思想的多次评价加权

def aggregate_multiple_evaluations(evaluations: List[Dict]) -> float:
    """
    聚合多次评价
    
    策略：
    1. 时间衰减：越近的评价权重越大
    2. 评价者信誉：高信誉评价者权重大
    3. 一致性奖励：多个评价者一致时，增加置信度
    """
    if not evaluations:
        return 0.5
    
    current_time = time.time()
    
    weighted_sum = 0.0
    total_weight = 0.0
    
    for eval in evaluations:
        # 基础权重
        base_weight = 1.0
        
        # 时间衰减
        time_decay = math.exp(-0.1 * (current_time - eval["timestamp"]) / 86400)
        
        # 评价者信誉加成
        evaluator_reputation = eval.get("evaluator_reputation", 0.5)
        reputation_weight = 0.5 + evaluator_reputation  # 0.5 ~ 1.5
        
        # 最终权重
        weight = base_weight * time_decay * reputation_weight
        
        weighted_sum += eval["trust_score"] * weight
        total_weight += weight
    
    base_trust = weighted_sum / total_weight if total_weight > 0 else 0.5
    
    # 一致性奖励/惩罚
    trust_scores = [e["trust_score"] for e in evaluations]
    variance = np.var(trust_scores) if len(trust_scores) > 1 else 0
    
    # 方差小（评价一致）→ 提高置信度，信任值更极端
    # 方差大（评价分歧）→ 降低置信度，信任值趋向中间
    consistency_factor = 1.0 - min(variance, 0.25) * 2  # 0.5 ~ 1.0
    
    # 将信任值向极端方向调整（一致时）或向0.5调整（分歧时）
    adjusted_trust = 0.5 + (base_trust - 0.5) * consistency_factor
    
    return adjusted_trust
```

**对 Safe-A2A 的启发**：
- 当前系统只考虑当前时刻的信任值
- 应该建模信任的**变化趋势**，例如：
  - 信任值急剧下降 → 可能正在遭受攻击
  - 信任值稳定上升 → 正常行为积累
- 引入**取信阶段模型**，对不同阶段采用不同策略
- 支持**多次评价聚合**，考虑评价者信誉和一致性

#### 2.3.2 鲁棒性 (Robustness against Trust Attacks)

> **目标**：抵御恶意节点通过伪造交互来操纵信任值。

**常见攻击类型**：
| 攻击类型 | 描述 | 目标 |
|:---|:---|:---|
| **Sybil Attack** | 创建大量假账号互相推荐 | 提升恶意节点信任 |
| **Bad-mouthing** | 恶意差评正常节点 | 降低正常节点信任 |
| **Ballot Stuffing** | 恶意好评攻击者节点 | 提升攻击者信任 |

**TrustGuard 的防御机制**：
- **异常检测层**：检测图结构异常（如突然出现大量新连接）
- **鲁棒聚合**：使用 Trimmed Mean 或 Median 替代 Mean 聚合，减少极端值影响
- **信任来源验证**：验证推荐者的可信度，低信任推荐者的意见权重降低

```
鲁棒聚合示例：
普通Mean: (0.9 + 0.9 + 0.1) / 3 = 0.63  # 一个恶意低分就拉低平均
Trimmed Mean: (0.9 + 0.9) / 2 = 0.9     # 去除极端值后更稳定
```

**对 Safe-A2A 的启发**：
- 当前 `IndirectReputationCalculator` 使用简单加权平均
- 应该引入**鲁棒聚合**，减少恶意推荐者的影响
- 添加**推荐者可信度验证**

#### 2.3.3 可解释性 (Explainability)

> **目标**：能够解释信任评估结果的来源，便于用户理解和审计。

**TrustGuard 的解释机制**：
- **信任来源追溯**：指出哪些邻居节点贡献了多少信任
- **注意力可视化**：展示不同信任路径的权重
- **关键因素识别**：识别导致信任变化的关键事件

```
解释示例：
"Agent_X 的信任值为 0.73，原因：
 - 直接交互成功率: 0.85 (贡献 +0.34)
 - Agent_Y 的推荐: 0.80 (贡献 +0.16, 推荐者信誉=0.90)
 - Agent_Z 的推荐: 0.60 (贡献 +0.06, 推荐者信誉=0.45)
 - 历史风险事件: 1次 (贡献 -0.10)
 - 证书认证: 已认证 (贡献 +0.05)"
```

**对 Safe-A2A 的启发**：
- 当前 `TrustScore` 只返回数值，不解释来源
- 应该添加**可解释性报告**，便于调试和审计

### 2.4 TrustGuard 架构概览

```
┌───────────────────────────────────────────────────────────────────┐
│                      TrustGuard 架构                              │
├───────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │  Input: Multi-timeslot Trust Graph {G_1, G_2, ..., G_T}     │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                              │                                    │
│                              ▼                                    │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │  1. Anomaly Detection Layer (异常检测层)                     │  │
│  │     - 检测 Sybil Attack / Bad-mouthing / Ballot Stuffing    │  │
│  │     - 标记可疑节点和边                                       │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                              │                                    │
│                              ▼                                    │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │  2. Robust GNN Layer (鲁棒GNN层)                             │  │
│  │     - 信任传播 (考虑异常标记)                                 │  │
│  │     - 鲁棒聚合 (Trimmed Mean)                                │  │
│  │     - 时序建模 (Temporal Attention)                          │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                              │                                    │
│                              ▼                                    │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │  3. Trust Prediction Layer (信任预测层)                      │  │
│  │     - 单时间片预测: Trust(t)                                 │  │
│  │     - 多时间片预测: Trust(t+1), Trust(t+2), ...             │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                              │                                    │
│                              ▼                                    │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │  4. Explanation Generation (解释生成)                        │  │
│  │     - 信任来源分解                                           │  │
│  │     - 关键因素识别                                           │  │
│  │     - 可视化报告                                             │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                                                                   │
└───────────────────────────────────────────────────────────────────┘
```

---

## 三、对 Safe-A2A 系统的改进启发

### 3.1 技术映射表

| 论文概念 | 当前实现 | 改进方向 |
|:---|:---|:---|
| **信任链传播** (TrustGNN) | `IndirectReputationCalculator` 单跳推荐 | 支持多跳信任链传播 |
| **可组合性** (TrustGNN) | 固定权重 α, β, γ, δ | 学习不同信任来源的权重 |
| **非对称性** (TrustGNN) | 部分支持（from/to区分） | 显式建模 Trustor/Trustee 角色 |
| **动态性** (TrustGuard) | 时间衰减 `e^(-λt)` | 建模信任变化趋势 |
| **鲁棒性** (TrustGuard) | 无 | 添加异常检测和鲁棒聚合 |
| **可解释性** (TrustGuard) | 返回 TrustScore 数据类 | 生成人类可读的解释报告 |

### 3.2 具体改进建议

#### 建议1：多跳信任链传播

```python
# 当前：只考虑直接推荐者
trust = Σ (T_ak * T_kb) / Σ T_ak  # k是直接推荐者

# 改进：考虑多跳信任链
trust_chains = find_all_paths(A, B, max_length=3)
for chain in trust_chains:
    # 计算链上信任的组合
    chain_trust = compose_chain_trust(chain)  # 参考TrustGNN
    chain_weight = compute_chain_attention(chain)  # 注意力权重
    total_trust += chain_weight * chain_trust
```

#### 建议2：信任变化趋势建模

```python
# 当前：只看当前信任值
if trust < threshold:
    block()

# 改进：考虑信任变化趋势
trust_history = get_trust_history(agent_id, window=5)
trust_trend = compute_trend(trust_history)  # 上升/下降/稳定

if trust < threshold and trust_trend == "declining":
    # 信任值低且持续下降 → 高风险
    block()
elif trust < threshold and trust_trend == "rising":
    # 信任值低但在恢复 → 可以给机会
    monitor()
```

#### 建议3：鲁棒推荐聚合

```python
# 当前：简单加权平均
def aggregate_recommendations(recommendations):
    return sum(r.trust * r.weight for r in recommendations) / sum(r.weight)

# 改进：鲁棒聚合（去除极端值）
def robust_aggregate_recommendations(recommendations, trim_ratio=0.1):
    # 按信任值排序
    sorted_recs = sorted(recommendations, key=lambda r: r.trust)
    
    # 去除最高和最低的10%
    n = len(sorted_recs)
    trimmed = sorted_recs[int(n*trim_ratio) : int(n*(1-trim_ratio))]
    
    # 对剩余的进行加权平均
    return sum(r.trust * r.weight for r in trimmed) / sum(r.weight for r in trimmed)
```

#### 建议4：可解释信任报告

```python
@dataclass
class ExplainableTrustScore:
    total_trust: float
    
    # 分项贡献（可解释）
    contributions: Dict[str, float]  # {"direct": 0.34, "indirect": 0.22, ...}
    
    # 关键因素
    key_factors: List[str]  # ["3次成功交互", "Agent_Y推荐(+0.16)"]
    
    # 风险警告
    warnings: List[str]  # ["信任值在过去1小时下降20%"]
    
    def to_human_readable(self) -> str:
        report = f"信任评分: {self.total_trust:.2f}\n"
        report += "\n贡献分解:\n"
        for source, value in self.contributions.items():
            report += f"  - {source}: {value:+.2f}\n"
        if self.warnings:
            report += "\n⚠️ 风险警告:\n"
            for w in self.warnings:
                report += f"  - {w}\n"
        return report
```

### 3.3 实施路线图（更新版）

基于文档中所有改进方案，整合后的实施路线图：

```
═══════════════════════════════════════════════════════════════════════════════
                        Safe-A2A 信任系统改进路线图
═══════════════════════════════════════════════════════════════════════════════

Phase 1 - 核心改进 (短期，1-2周)
────────────────────────────────────────────────────────────────────────────────
优先级 │ 任务                        │ 来源          │ 文件
───────┼─────────────────────────────┼───────────────┼────────────────────────
[P0]   │ Trust-Distrust 双维度模型    │ TrustGNN      │ trust_manager.py
       │ - 区分陌生 vs 恶意           │               │
       │ - Distrust 传播机制          │               │
       │ - 基于关系类型的防御决策      │               │
───────┼─────────────────────────────┼───────────────┼────────────────────────
[P0]   │ 交互次数驱动的信任快照        │ TrustGuard    │ trust_manager.py
       │ - 每N次交互保存快照          │               │
       │ - 信任趋势计算               │               │
       │ - 异常检测                   │               │
───────┼─────────────────────────────┼───────────────┼────────────────────────
[P1]   │ 可解释性信任报告             │ TrustGuard    │ trust_manager.py
       │ - 信任来源分解               │               │
       │ - 关键因素识别               │               │

Phase 2 - 增强功能 (中期，3-4周)
────────────────────────────────────────────────────────────────────────────────
[P1]   │ 信任阶段模型                 │ TrustGuard    │ trust_manager.py
       │ - Stranger/Probing/Stable    │               │
       │ - 阶段化策略                 │               │
───────┼─────────────────────────────┼───────────────┼────────────────────────
[P1]   │ 鲁棒推荐聚合                 │ TrustGuard    │ trust_manager.py
       │ - Trimmed Mean              │               │
       │ - 推荐者可信度验证           │               │
───────┼─────────────────────────────┼───────────────┼────────────────────────
[P2]   │ 多跳信任链传播               │ TrustGNN      │ 新文件
       │ - 信任链类型分类             │               │
       │ - Attention 加权聚合        │               │

Phase 3 - 高级特性 (长期，1-2月)
────────────────────────────────────────────────────────────────────────────────
[P2]   │ 时序GNN建模                  │ TrustGuard    │ 新模块
       │ - 多时间片图建模             │               │
       │ - LSTM/Attention 时序融合   │               │
───────┼─────────────────────────────┼───────────────┼────────────────────────
[P3]   │ 完整GNN信任评估框架          │ TrustGNN      │ 新模块
       │ - RotatE 复数空间建模        │               │
       │ - 端到端训练pipeline        │               │
───────┼─────────────────────────────┼───────────────┼────────────────────────
[P3]   │ 与现有DQN集成                │ 项目需求      │ attack_defense_rl.py
       │ - GNN特征作为状态输入        │               │
       │ - 联合训练                   │               │

═══════════════════════════════════════════════════════════════════════════════
```

### 3.4 立即行动项（Next Steps）

基于优先级和依赖关系，建议按以下顺序实施：

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          立即行动项 (Next Actions)                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Step 1: 实现 Trust-Distrust 双维度模型                                     │
│  ────────────────────────────────────────                                   │
│  目标文件: agents/trust_manager.py                                          │
│  主要改动:                                                                  │
│    1. 新增 TrustDistrustScore 数据类                                        │
│    2. 新增 TrustDistrustManager 类                                          │
│    3. 修改 TrustManager.calculate_trust() 集成双维度                        │
│    4. 修改 TrustManager.record_attack() 增加 Distrust                       │
│  预计工作量: 2-3天                                                          │
│                                                                             │
│  Step 2: 实现交互次数驱动的信任快照                                          │
│  ────────────────────────────────────────                                   │
│  目标文件: agents/trust_manager.py                                          │
│  主要改动:                                                                  │
│    1. 新增 TrustSnapshot 数据类                                             │
│    2. 新增 InteractionDrivenTrustEvaluator 类                               │
│    3. 在 TrustManager 中集成快照机制                                        │
│    4. 添加趋势计算和异常检测方法                                             │
│  预计工作量: 2-3天                                                          │
│                                                                             │
│  Step 3: 添加可解释性信任报告                                               │
│  ────────────────────────────────────────                                   │
│  目标文件: agents/trust_manager.py                                          │
│  主要改动:                                                                  │
│    1. 扩展 TrustScore 添加 contributions 字段                               │
│    2. 新增 to_human_readable() 方法                                         │
│    3. 在 calculate_trust() 中记录各分项贡献                                 │
│  预计工作量: 1天                                                            │
│                                                                             │
│  Step 4: 单元测试和集成测试                                                 │
│  ────────────────────────────────────────                                   │
│  目标文件: tests/test_trust_improvements.py (新建)                          │
│  测试内容:                                                                  │
│    1. Trust-Distrust 四象限分类测试                                         │
│    2. 快照触发和趋势计算测试                                                │
│    3. 恶意标记和传播测试                                                    │
│    4. 可解释性报告生成测试                                                  │
│  预计工作量: 1-2天                                                          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

总计 Phase 1 预计工作量: 6-9天
```

### 3.5 技术决策点

在实施过程中需要确认的关键决策：

| 决策点 | 选项 | 建议 | 理由 |
|:---|:---|:---|:---|
| **快照触发方式** | 时间驱动 vs 交互次数驱动 | ✅ 交互次数驱动 | Agent交互频率不均匀 |
| **Distrust 衰减** | 与 Trust 相同 vs 更慢 | ✅ 更慢衰减 | 恶意记录应持续更久 |
| **双维度存储** | 新表 vs 扩展现有 | ✅ 扩展现有 TrustScore | 减少改动范围 |
| **快照存储位置** | 内存 vs 持久化 | 先内存，后持久化 | 快速验证，再优化 |

### 3.6 代码改动预览

```python
# ===== trust_manager.py 改动摘要 =====

# 1. 新增导入和数据类
from enum import Enum
from typing import List, Tuple

class AgentRelationshipType(Enum):
    FRIENDLY = "friendly"
    STRANGER = "stranger"
    MALICIOUS = "malicious"
    CONFLICTING = "conflicting"

@dataclass
class TrustDistrustScore:
    trust: float = 0.0
    distrust: float = 0.0
    # ... 其他字段

@dataclass
class TrustSnapshot:
    snapshot_id: int
    interaction_count: int
    trust_value: float
    # ... 其他字段

# 2. 新增管理器类
class TrustDistrustManager:
    def record_interaction(...) -> TrustDistrustScore
    def propagate_distrust(...)
    def get_defense_decision(...) -> Dict

class InteractionDrivenTrustEvaluator:
    def record_interaction(...) -> Optional[TrustSnapshot]
    def calculate_trust_with_trend(...) -> Dict
    def detect_anomaly(...) -> Dict

# 3. 修改 TrustManager
class TrustManager:
    def __init__(self, ...):
        # 新增
        self.trust_distrust_manager = TrustDistrustManager()
        self.snapshot_evaluator = InteractionDrivenTrustEvaluator()
    
    def calculate_trust(self, ...) -> TrustScore:
        # 集成 Trust-Distrust 判断
        td_score = self.trust_distrust_manager.get_score(agent_a, agent_b)
        if td_score.is_malicious:
            return TrustScore(total_trust=0.0, is_malicious=True, ...)
        
        # 原有计算...
        
        # 记录快照
        self.snapshot_evaluator.record_interaction(...)
        
        return TrustScore(..., contributions=contributions)
```

---

## 四、参考文献

1. **TrustGNN**: Huo et al., "TrustGNN: Graph Neural Network based Trust Evaluation via Learnable Propagative and Composable Nature," arXiv:2205.12784, 2022.

2. **TrustGuard**: Wang et al., "TrustGuard: GNN-based Robust and Explainable Trust Evaluation with Dynamicity Support," IEEE TDSC, 2024.

3. **RotatE**: Sun et al., "RotatE: Knowledge Graph Embedding by Relational Rotation in Complex Space," ICLR, 2019.

4. **Guardian**: Zhao et al., "Guardian: A GCN-based method for trust evaluation in online social networks," 2021.

---

*文档生成日期: 2026-01-14*
*作者: Safe-A2A Research Team*
