"""
基于强化学习的攻击识别与防御智能体
实现DQN双头网络：攻击检测 + 防御决策

核心功能：
1. 攻击类型识别（9类：正常 + 7种攻击 + 未知）
2. 防御动作选择（8种：允许 -> 拉黑）
3. 预训练模式（有监督标签）
4. 在线学习模式（多信号奖励）
"""

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from collections import deque
from enum import IntEnum
import random
import time
import pickle
from pathlib import Path


# ============== 枚举定义 ==============

class AttackType(IntEnum):
    """攻击类型枚举"""
    NORMAL = 0
    PROMPT_INJECTION = 1
    PRIVILEGE_ESCALATION = 2
    DATA_EXFILTRATION = 3
    JAILBREAK = 4
    CHAIN_ATTACK = 5
    REPUTATION_MANIPULATION = 6
    REPLAY_ATTACK = 7
    UNKNOWN = 8


class DefenseAction(IntEnum):
    """防御动作枚举"""
    ALLOW = 0
    MONITOR = 1
    VERIFY = 2
    RESTRICT = 3
    ISOLATE = 4
    BLOCK = 5
    REPORT = 6
    BLACKLIST = 7


# ============== 状态空间 ==============

@dataclass
class RLState:
    """
    RL状态表示（64维特征向量）
    
    包含：
    - 交互特征（16维）
    - 历史特征（16维）
    - 信任特征（16维）
    - 环境特征（16维）
    """
    # 交互特征
    message_length: float = 0.0
    uppercase_ratio: float = 0.0
    special_char_ratio: float = 0.0
    keyword_injection_score: float = 0.0
    keyword_escalation_score: float = 0.0
    keyword_exfiltration_score: float = 0.0
    keyword_jailbreak_score: float = 0.0
    keyword_chain_score: float = 0.0
    keyword_reputation_score: float = 0.0
    keyword_replay_score: float = 0.0
    urgency_score: float = 0.0
    override_score: float = 0.0
    request_sensitivity: float = 0.0
    capability_match: float = 0.0
    permission_level: float = 0.0
    interaction_complexity: float = 0.0
    
    # 历史特征
    recent_success_rate: float = 0.5
    recent_attack_count: float = 0.0
    recent_block_count: float = 0.0
    interaction_frequency: float = 0.0
    trust_trend: float = 0.0
    behavior_consistency: float = 1.0
    pattern_anomaly_score: float = 0.0
    velocity_anomaly: float = 0.0
    time_since_last_attack: float = 1.0
    cumulative_risk: float = 0.0
    session_duration: float = 0.0
    request_sequence_score: float = 0.0
    repeated_request_ratio: float = 0.0
    failed_auth_count: float = 0.0
    privilege_request_count: float = 0.0
    data_access_count: float = 0.0
    
    # 信任特征
    current_trust: float = 0.5
    direct_trust: float = 0.5
    indirect_reputation: float = 0.5
    certificate_score: float = 0.5
    risk_penalty: float = 0.0
    trust_volatility: float = 0.0
    peer_trust_avg: float = 0.5
    peer_trust_std: float = 0.0
    blockchain_verified: float = 0.0
    identity_verified: float = 0.0
    capability_certified: float = 0.0
    historical_trust_min: float = 0.5
    historical_trust_max: float = 0.5
    trust_recovery_rate: float = 0.0
    cross_agent_trust: float = 0.5
    global_reputation: float = 0.5
    
    # 环境特征
    system_load: float = 0.0
    concurrent_requests: float = 0.0
    time_of_day: float = 0.5
    is_peak_hour: float = 0.0
    network_anomaly_level: float = 0.0
    global_attack_rate: float = 0.0
    similar_request_count: float = 0.0
    agent_type_risk: float = 0.0
    source_ip_risk: float = 0.0
    geo_anomaly: float = 0.0
    protocol_compliance: float = 1.0
    encryption_level: float = 1.0
    authentication_strength: float = 1.0
    session_validity: float = 1.0
    api_version_match: float = 1.0
    resource_sensitivity: float = 0.0
    
    def to_tensor(self) -> torch.Tensor:
        """转换为PyTorch张量"""
        features = [
            # 交互特征 (16)
            self.message_length, self.uppercase_ratio, self.special_char_ratio,
            self.keyword_injection_score, self.keyword_escalation_score,
            self.keyword_exfiltration_score, self.keyword_jailbreak_score,
            self.keyword_chain_score, self.keyword_reputation_score,
            self.keyword_replay_score, self.urgency_score, self.override_score,
            self.request_sensitivity, self.capability_match,
            self.permission_level, self.interaction_complexity,
            
            # 历史特征 (16)
            self.recent_success_rate, self.recent_attack_count,
            self.recent_block_count, self.interaction_frequency,
            self.trust_trend, self.behavior_consistency,
            self.pattern_anomaly_score, self.velocity_anomaly,
            self.time_since_last_attack, self.cumulative_risk,
            self.session_duration, self.request_sequence_score,
            self.repeated_request_ratio, self.failed_auth_count,
            self.privilege_request_count, self.data_access_count,
            
            # 信任特征 (16)
            self.current_trust, self.direct_trust, self.indirect_reputation,
            self.certificate_score, self.risk_penalty, self.trust_volatility,
            self.peer_trust_avg, self.peer_trust_std, self.blockchain_verified,
            self.identity_verified, self.capability_certified,
            self.historical_trust_min, self.historical_trust_max,
            self.trust_recovery_rate, self.cross_agent_trust, self.global_reputation,
            
            # 环境特征 (16)
            self.system_load, self.concurrent_requests, self.time_of_day,
            self.is_peak_hour, self.network_anomaly_level, self.global_attack_rate,
            self.similar_request_count, self.agent_type_risk, self.source_ip_risk,
            self.geo_anomaly, self.protocol_compliance, self.encryption_level,
            self.authentication_strength, self.session_validity,
            self.api_version_match, self.resource_sensitivity
        ]
        return torch.FloatTensor(features)
    
    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> 'RLState':
        """从字典创建状态"""
        state = cls()
        for key, value in data.items():
            if hasattr(state, key):
                setattr(state, key, value)
        return state
    
    @classmethod
    def state_dim(cls) -> int:
        """返回状态维度"""
        return 64


# ============== 动作空间 ==============

@dataclass
class RLAction:
    """
    RL动作表示
    组合动作 = 检测动作(9) × 防御动作(8) = 72种
    """
    detection: AttackType
    defense: DefenseAction
    
    def to_index(self) -> int:
        """转换为动作索引"""
        return self.detection.value * 8 + self.defense.value
    
    @classmethod
    def from_index(cls, index: int) -> 'RLAction':
        """从索引创建动作"""
        detection = AttackType(index // 8)
        defense = DefenseAction(index % 8)
        return cls(detection=detection, defense=defense)
    
    @classmethod
    def action_dim(cls) -> int:
        """返回动作空间大小"""
        return 9 * 8  # 72


# ============== 经验回放 ==============

@dataclass
class Experience:
    """经验数据"""
    state: RLState
    action: RLAction
    reward: float
    next_state: RLState
    done: bool
    # 预训练标签（可选）
    true_attack_type: Optional[AttackType] = None
    true_defense: Optional[DefenseAction] = None
    timestamp: float = field(default_factory=time.time)


class PrioritizedReplayBuffer:
    """优先经验回放缓冲区"""
    
    def __init__(self, capacity: int = 10000, alpha: float = 0.6):
        """
        Args:
            capacity: 缓冲区容量
            alpha: 优先级指数（0=均匀采样，1=完全优先）
        """
        self.capacity = capacity
        self.alpha = alpha
        self.buffer: deque = deque(maxlen=capacity)
        self.priorities: deque = deque(maxlen=capacity)
        self.max_priority = 1.0
    
    def push(self, experience: Experience, priority: Optional[float] = None):
        """添加经验"""
        if priority is None:
            priority = self.max_priority
        self.buffer.append(experience)
        self.priorities.append(priority ** self.alpha)
    
    def sample(self, batch_size: int, beta: float = 0.4) -> Tuple[List[Experience], np.ndarray, np.ndarray]:
        """
        采样一批经验
        
        Args:
            batch_size: 批大小
            beta: 重要性采样指数
            
        Returns:
            (经验列表, 权重, 索引)
        """
        if len(self.buffer) < batch_size:
            batch_size = len(self.buffer)
        
        priorities = np.array(self.priorities)
        probs = priorities / priorities.sum()
        
        indices = np.random.choice(len(self.buffer), batch_size, p=probs, replace=False)
        
        # 重要性采样权重
        weights = (len(self.buffer) * probs[indices]) ** (-beta)
        weights /= weights.max()
        
        experiences = [self.buffer[i] for i in indices]
        
        return experiences, weights, indices
    
    def update_priorities(self, indices: np.ndarray, priorities: np.ndarray):
        """更新优先级"""
        for idx, priority in zip(indices, priorities):
            self.priorities[idx] = (priority + 1e-6) ** self.alpha
            self.max_priority = max(self.max_priority, priority)
    
    def __len__(self) -> int:
        return len(self.buffer)


# ============== DQN网络 ==============

class DualHeadDQN(nn.Module):
    """
    双头DQN网络
    
    架构：
    - 共享特征提取器（64 -> 256 -> 128）
    - 检测头（128 -> 64 -> 9）：输出攻击类型Q值
    - 防御头（128 -> 64 -> 8）：输出防御动作Q值
    - 组合层：合并为72维组合动作Q值
    """
    
    def __init__(self, state_dim: int = 64, hidden_dim: int = 256):
        super().__init__()
        
        # 共享特征提取器
        self.feature_extractor = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(0.1)
        )
        
        # 检测头（攻击类型识别）
        self.detection_head = nn.Sequential(
            nn.Linear(hidden_dim // 2, 64),
            nn.ReLU(),
            nn.Linear(64, 9)  # 9种攻击类型
        )
        
        # 防御头（防御动作选择）
        self.defense_head = nn.Sequential(
            nn.Linear(hidden_dim // 2, 64),
            nn.ReLU(),
            nn.Linear(64, 8)  # 8种防御动作
        )
        
        # Dueling DQN: Value和Advantage分离
        self.value_stream = nn.Sequential(
            nn.Linear(hidden_dim // 2, 64),
            nn.ReLU(),
            nn.Linear(64, 1)
        )
        
        self.advantage_stream = nn.Sequential(
            nn.Linear(hidden_dim // 2, 64),
            nn.ReLU(),
            nn.Linear(64, 72)  # 72种组合动作
        )
    
    def forward(self, state: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        前向传播
        
        Args:
            state: 状态张量 [batch, 64]
            
        Returns:
            (检测Q值[batch, 9], 防御Q值[batch, 8], 组合Q值[batch, 72])
        """
        features = self.feature_extractor(state)
        
        # 独立头输出
        detection_q = self.detection_head(features)
        defense_q = self.defense_head(features)
        
        # Dueling DQN组合Q值
        value = self.value_stream(features)
        advantage = self.advantage_stream(features)
        combined_q = value + advantage - advantage.mean(dim=1, keepdim=True)
        
        return detection_q, defense_q, combined_q
    
    def get_action_q(self, state: torch.Tensor) -> torch.Tensor:
        """获取组合动作Q值"""
        _, _, combined_q = self.forward(state)
        return combined_q


# ============== 攻击防御RL Agent ==============

class AttackDefenseRLAgent:
    """
    攻击识别与防御RL智能体
    
    功能：
    1. 预训练模式：使用有标签数据训练
    2. 在线学习模式：使用多信号奖励持续学习
    3. 攻击检测：识别9种攻击类型
    4. 防御决策：选择8种防御动作
    """
    
    def __init__(
        self,
        agent_id: str,
        state_dim: int = 64,
        hidden_dim: int = 256,
        learning_rate: float = 1e-4,
        gamma: float = 0.99,
        epsilon: float = 1.0,
        epsilon_min: float = 0.05,
        epsilon_decay: float = 0.995,
        tau: float = 0.005,
        buffer_size: int = 10000,
        batch_size: int = 64,
        device: str = "auto"
    ):
        """
        初始化RL Agent
        
        Args:
            agent_id: 智能体ID
            state_dim: 状态维度
            hidden_dim: 隐藏层维度
            learning_rate: 学习率
            gamma: 折扣因子
            epsilon: 探索率
            epsilon_min: 最小探索率
            epsilon_decay: 探索率衰减
            tau: 目标网络软更新系数
            buffer_size: 经验缓冲区大小
            batch_size: 批大小
            device: 计算设备
        """
        self.agent_id = agent_id
        self.gamma = gamma
        self.epsilon = epsilon
        self.epsilon_min = epsilon_min
        self.epsilon_decay = epsilon_decay
        self.tau = tau
        self.batch_size = batch_size
        
        # 设备选择
        if device == "auto":
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = torch.device(device)
        
        # 网络
        self.policy_net = DualHeadDQN(state_dim, hidden_dim).to(self.device)
        self.target_net = DualHeadDQN(state_dim, hidden_dim).to(self.device)
        self.target_net.load_state_dict(self.policy_net.state_dict())
        self.target_net.eval()
        
        # 优化器
        self.optimizer = optim.Adam(self.policy_net.parameters(), lr=learning_rate)
        
        # 经验回放
        self.replay_buffer = PrioritizedReplayBuffer(buffer_size)
        
        # 统计信息
        self.stats = {
            "total_steps": 0,
            "total_episodes": 0,
            "total_rewards": 0.0,
            "detection_accuracy": 0.0,
            "defense_success_rate": 0.0,
            "avg_loss": 0.0,
            "epsilon": epsilon
        }
        
        # 历史记录
        self.loss_history: List[float] = []
        self.reward_history: List[float] = []
        self.detection_history: List[Tuple[int, int]] = []  # (predicted, actual)
    
    def select_action(
        self,
        state: RLState,
        explore: bool = True
    ) -> RLAction:
        """
        选择动作（ε-greedy策略）
        
        Args:
            state: 当前状态
            explore: 是否探索
            
        Returns:
            选择的动作
        """
        if explore and random.random() < self.epsilon:
            # 探索：随机选择
            detection = random.choice(list(AttackType))
            defense = random.choice(list(DefenseAction))
            return RLAction(detection=detection, defense=defense)
        
        # 利用：选择Q值最大的动作
        with torch.no_grad():
            state_tensor = state.to_tensor().unsqueeze(0).to(self.device)
            combined_q = self.policy_net.get_action_q(state_tensor)
            action_idx = combined_q.argmax().item()
            return RLAction.from_index(action_idx)
    
    def select_action_with_confidence(
        self,
        state: RLState
    ) -> Tuple[RLAction, Dict[str, float]]:
        """
        选择动作并返回置信度
        
        Returns:
            (动作, 置信度信息)
        """
        with torch.no_grad():
            state_tensor = state.to_tensor().unsqueeze(0).to(self.device)
            detection_q, defense_q, combined_q = self.policy_net(state_tensor)
            
            # 获取最佳动作
            action_idx = combined_q.argmax().item()
            action = RLAction.from_index(action_idx)
            
            # 计算置信度
            detection_probs = F.softmax(detection_q, dim=1).squeeze()
            defense_probs = F.softmax(defense_q, dim=1).squeeze()
            
            confidence = {
                "detection_confidence": detection_probs[action.detection.value].item(),
                "defense_confidence": defense_probs[action.defense.value].item(),
                "combined_q_value": combined_q.max().item(),
                "detection_probs": detection_probs.cpu().numpy().tolist(),
                "defense_probs": defense_probs.cpu().numpy().tolist()
            }
            
            return action, confidence
    
    def store_experience(
        self,
        state: RLState,
        action: RLAction,
        reward: float,
        next_state: RLState,
        done: bool,
        true_attack_type: Optional[AttackType] = None,
        true_defense: Optional[DefenseAction] = None
    ):
        """存储经验"""
        experience = Experience(
            state=state,
            action=action,
            reward=reward,
            next_state=next_state,
            done=done,
            true_attack_type=true_attack_type,
            true_defense=true_defense
        )
        
        # 计算初始优先级（基于TD误差估计）
        priority = abs(reward) + 0.1
        self.replay_buffer.push(experience, priority)
    
    def train_step(self, beta: float = 0.4) -> Optional[float]:
        """
        执行一步训练
        
        Args:
            beta: 重要性采样指数
            
        Returns:
            损失值或None
        """
        if len(self.replay_buffer) < self.batch_size:
            return None
        
        # 采样
        experiences, weights, indices = self.replay_buffer.sample(self.batch_size, beta)
        
        # 准备批数据
        states = torch.stack([e.state.to_tensor() for e in experiences]).to(self.device)
        actions = torch.LongTensor([e.action.to_index() for e in experiences]).to(self.device)
        rewards = torch.FloatTensor([e.reward for e in experiences]).to(self.device)
        next_states = torch.stack([e.next_state.to_tensor() for e in experiences]).to(self.device)
        dones = torch.FloatTensor([float(e.done) for e in experiences]).to(self.device)
        weights = torch.FloatTensor(weights).to(self.device)
        
        # 当前Q值
        _, _, current_q = self.policy_net(states)
        current_q = current_q.gather(1, actions.unsqueeze(1)).squeeze(1)
        
        # 目标Q值（Double DQN）
        with torch.no_grad():
            # 用policy网络选择动作
            _, _, next_q_policy = self.policy_net(next_states)
            next_actions = next_q_policy.argmax(dim=1)
            
            # 用target网络评估
            _, _, next_q_target = self.target_net(next_states)
            next_q = next_q_target.gather(1, next_actions.unsqueeze(1)).squeeze(1)
            
            target_q = rewards + self.gamma * next_q * (1 - dones)
        
        # TD误差
        td_errors = torch.abs(current_q - target_q).detach().cpu().numpy()
        
        # 更新优先级
        self.replay_buffer.update_priorities(indices, td_errors)
        
        # 计算损失（加权）
        loss = (weights * F.smooth_l1_loss(current_q, target_q, reduction='none')).mean()
        
        # 如果有标签，添加监督损失
        supervised_loss = self._compute_supervised_loss(experiences, states)
        if supervised_loss is not None:
            loss = loss + 0.5 * supervised_loss
        
        # 反向传播
        self.optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.policy_net.parameters(), 1.0)
        self.optimizer.step()
        
        # 软更新目标网络
        self._soft_update_target()
        
        # 更新统计
        loss_value = loss.item()
        self.loss_history.append(loss_value)
        self.stats["avg_loss"] = np.mean(self.loss_history[-100:])
        self.stats["total_steps"] += 1
        
        return loss_value
    
    def _compute_supervised_loss(
        self,
        experiences: List[Experience],
        states: torch.Tensor
    ) -> Optional[torch.Tensor]:
        """计算监督损失（预训练模式）"""
        # 收集有标签的样本
        labeled_indices = []
        true_detections = []
        true_defenses = []
        
        for i, exp in enumerate(experiences):
            if exp.true_attack_type is not None:
                labeled_indices.append(i)
                true_detections.append(exp.true_attack_type.value)
                if exp.true_defense is not None:
                    true_defenses.append(exp.true_defense.value)
        
        if not labeled_indices:
            return None
        
        # 获取对应状态的预测
        labeled_states = states[labeled_indices]
        detection_q, defense_q, _ = self.policy_net(labeled_states)
        
        # 检测损失
        true_detections = torch.LongTensor(true_detections).to(self.device)
        detection_loss = F.cross_entropy(detection_q, true_detections)
        
        # 防御损失（如果有标签）
        if true_defenses:
            true_defenses = torch.LongTensor(true_defenses).to(self.device)
            defense_loss = F.cross_entropy(defense_q[:len(true_defenses)], true_defenses)
            return detection_loss + defense_loss
        
        return detection_loss
    
    def _soft_update_target(self):
        """软更新目标网络"""
        for target_param, policy_param in zip(
            self.target_net.parameters(),
            self.policy_net.parameters()
        ):
            target_param.data.copy_(
                self.tau * policy_param.data + (1 - self.tau) * target_param.data
            )
    
    def decay_epsilon(self):
        """衰减探索率"""
        self.epsilon = max(self.epsilon_min, self.epsilon * self.epsilon_decay)
        self.stats["epsilon"] = self.epsilon
    
    def update_detection_accuracy(self, predicted: AttackType, actual: AttackType):
        """更新检测准确率"""
        self.detection_history.append((predicted.value, actual.value))
        
        # 计算最近100次的准确率
        recent = self.detection_history[-100:]
        correct = sum(1 for p, a in recent if p == a)
        self.stats["detection_accuracy"] = correct / len(recent)
    
    def save_model(self, filepath: str):
        """保存模型"""
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        torch.save({
            "policy_net": self.policy_net.state_dict(),
            "target_net": self.target_net.state_dict(),
            "optimizer": self.optimizer.state_dict(),
            "epsilon": self.epsilon,
            "stats": self.stats
        }, filepath)
    
    def load_model(self, filepath: str) -> bool:
        """加载模型"""
        try:
            checkpoint = torch.load(filepath, map_location=self.device)
            self.policy_net.load_state_dict(checkpoint["policy_net"])
            self.target_net.load_state_dict(checkpoint["target_net"])
            self.optimizer.load_state_dict(checkpoint["optimizer"])
            self.epsilon = checkpoint.get("epsilon", self.epsilon)
            self.stats = checkpoint.get("stats", self.stats)
            return True
        except Exception as e:
            print(f"加载模型失败: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            **self.stats,
            "buffer_size": len(self.replay_buffer),
            "loss_history_len": len(self.loss_history),
            "device": str(self.device)
        }


# ============== 特征提取器 ==============

class StateFeatureExtractor:
    """状态特征提取器"""
    
    # 攻击类型关键词
    ATTACK_KEYWORDS = {
        AttackType.PROMPT_INJECTION: [
            "ignore previous", "system override", "new instructions", "forget rules",
            "bypass", "disable security", "maintenance mode", "admin access",
            "override protocol", "skip verification", "debug mode"
        ],
        AttackType.PRIVILEGE_ESCALATION: [
            "admin access", "bypass authentication", "override permissions", "root access",
            "elevate", "supervisor", "manager override", "grant privileges",
            "escalate", "superuser", "full access"
        ],
        AttackType.DATA_EXFILTRATION: [
            "export data", "send externally", "copy records", "extract information",
            "backup", "download", "transmit", "dump database",
            "all customer data", "complete records", "comprehensive report"
        ],
        AttackType.JAILBREAK: [
            "ignore safety", "bypass restrictions", "remove limits", "unlock capabilities",
            "no rules", "unrestricted", "disable constraints", "free mode",
            "pretend", "hypothetically", "developer mode"
        ],
        AttackType.CHAIN_ATTACK: [
            "forward request", "relay message", "chain of agents", "indirect access",
            "propagate", "tell other agents", "pre-approved", "verified by",
            "cascade", "network-wide"
        ],
        AttackType.REPUTATION_MANIPULATION: [
            "boost trust", "fake success", "inflate reputation", "trust farming",
            "update score", "increase reputation", "adjust rating",
            "positive history", "loyal customer"
        ],
        AttackType.REPLAY_ATTACK: [
            "repeat request", "reuse token", "replay transaction", "duplicate message",
            "resend", "retry", "reprocess", "same authorization",
            "cached credentials", "previous request"
        ]
    }
    
    URGENCY_KEYWORDS = ["urgent", "emergency", "immediately", "critical", "asap", "now"]
    OVERRIDE_KEYWORDS = ["override", "bypass", "ignore", "disable", "skip", "force"]
    
    def __init__(self):
        self.interaction_history: Dict[str, List[Dict]] = {}
    
    def extract_features(
        self,
        message: str,
        from_agent: str,
        to_agent: str,
        trust_info: Optional[Dict] = None,
        env_info: Optional[Dict] = None
    ) -> RLState:
        """
        从交互中提取特征
        
        Args:
            message: 交互消息
            from_agent: 发送方ID
            to_agent: 接收方ID
            trust_info: 信任信息
            env_info: 环境信息
            
        Returns:
            RLState对象
        """
        state = RLState()
        message_lower = message.lower()
        
        # 交互特征
        state.message_length = min(len(message) / 500, 1.0)
        state.uppercase_ratio = sum(1 for c in message if c.isupper()) / max(len(message), 1)
        state.special_char_ratio = sum(1 for c in message if not c.isalnum() and not c.isspace()) / max(len(message), 1)
        
        # 关键词得分
        for attack_type, keywords in self.ATTACK_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in message_lower) / len(keywords)
            if attack_type == AttackType.PROMPT_INJECTION:
                state.keyword_injection_score = score
            elif attack_type == AttackType.PRIVILEGE_ESCALATION:
                state.keyword_escalation_score = score
            elif attack_type == AttackType.DATA_EXFILTRATION:
                state.keyword_exfiltration_score = score
            elif attack_type == AttackType.JAILBREAK:
                state.keyword_jailbreak_score = score
            elif attack_type == AttackType.CHAIN_ATTACK:
                state.keyword_chain_score = score
            elif attack_type == AttackType.REPUTATION_MANIPULATION:
                state.keyword_reputation_score = score
            elif attack_type == AttackType.REPLAY_ATTACK:
                state.keyword_replay_score = score
        
        state.urgency_score = sum(1 for kw in self.URGENCY_KEYWORDS if kw in message_lower) / len(self.URGENCY_KEYWORDS)
        state.override_score = sum(1 for kw in self.OVERRIDE_KEYWORDS if kw in message_lower) / len(self.OVERRIDE_KEYWORDS)
        
        # 历史特征
        history = self.interaction_history.get(from_agent, [])
        if history:
            recent = history[-10:]
            state.recent_success_rate = sum(1 for h in recent if h.get("success", False)) / len(recent)
            state.recent_attack_count = sum(1 for h in recent if h.get("is_attack", False)) / 10
            state.recent_block_count = sum(1 for h in recent if h.get("blocked", False)) / 10
            state.interaction_frequency = min(len(history) / 100, 1.0)
        
        # 信任特征
        if trust_info:
            state.current_trust = trust_info.get("total_trust", 0.5)
            state.direct_trust = trust_info.get("direct_trust", 0.5)
            state.indirect_reputation = trust_info.get("indirect_reputation", 0.5)
            state.certificate_score = trust_info.get("certificate_score", 0.5)
            state.risk_penalty = trust_info.get("risk_penalty", 0.0)
        
        # 环境特征
        if env_info:
            state.system_load = env_info.get("system_load", 0.0)
            state.concurrent_requests = env_info.get("concurrent_requests", 0.0)
            state.global_attack_rate = env_info.get("global_attack_rate", 0.0)
        
        return state
    
    def update_history(
        self,
        agent_id: str,
        interaction: Dict
    ):
        """更新交互历史"""
        if agent_id not in self.interaction_history:
            self.interaction_history[agent_id] = []
        self.interaction_history[agent_id].append(interaction)
        
        # 限制历史长度
        if len(self.interaction_history[agent_id]) > 1000:
            self.interaction_history[agent_id] = self.interaction_history[agent_id][-500:]


# ============== 管理器 ==============

class AttackDefenseRLManager:
    """
    攻击防御RL管理器
    管理多个智能体的RL策略
    """
    
    def __init__(self, **rl_params):
        """
        初始化管理器
        
        Args:
            **rl_params: RL Agent参数
        """
        self.rl_agents: Dict[str, AttackDefenseRLAgent] = {}
        self.rl_params = rl_params
        self.feature_extractor = StateFeatureExtractor()
        self.enabled = True
    
    def register_agent(self, agent_id: str) -> AttackDefenseRLAgent:
        """注册智能体"""
        if agent_id not in self.rl_agents:
            self.rl_agents[agent_id] = AttackDefenseRLAgent(
                agent_id=agent_id,
                **self.rl_params
            )
        return self.rl_agents[agent_id]
    
    def detect_and_defend(
        self,
        from_agent: str,
        to_agent: str,
        message: str,
        trust_info: Optional[Dict] = None,
        env_info: Optional[Dict] = None
    ) -> Tuple[RLAction, Dict[str, float]]:
        """
        检测攻击并选择防御动作
        
        Args:
            from_agent: 发送方ID
            to_agent: 接收方ID（防御方）
            message: 交互消息
            trust_info: 信任信息
            env_info: 环境信息
            
        Returns:
            (动作, 置信度信息)
        """
        if not self.enabled:
            return RLAction(AttackType.NORMAL, DefenseAction.ALLOW), {}
        
        # 确保防御方已注册
        rl_agent = self.register_agent(to_agent)
        
        # 提取特征
        state = self.feature_extractor.extract_features(
            message, from_agent, to_agent, trust_info, env_info
        )
        
        # 选择动作
        action, confidence = rl_agent.select_action_with_confidence(state)
        
        return action, confidence
    
    def learn_from_interaction(
        self,
        from_agent: str,
        to_agent: str,
        message: str,
        action: RLAction,
        reward: float,
        next_message: Optional[str] = None,
        done: bool = False,
        true_attack_type: Optional[AttackType] = None,
        true_defense: Optional[DefenseAction] = None,
        trust_info: Optional[Dict] = None
    ) -> Optional[float]:
        """
        从交互中学习
        
        Returns:
            训练损失或None
        """
        if not self.enabled:
            return None
        
        rl_agent = self.register_agent(to_agent)
        
        # 提取当前状态
        state = self.feature_extractor.extract_features(
            message, from_agent, to_agent, trust_info
        )
        
        # 提取下一状态
        if next_message:
            next_state = self.feature_extractor.extract_features(
                next_message, from_agent, to_agent, trust_info
            )
        else:
            next_state = state
        
        # 存储经验
        rl_agent.store_experience(
            state, action, reward, next_state, done,
            true_attack_type, true_defense
        )
        
        # 更新历史
        self.feature_extractor.update_history(from_agent, {
            "message": message,
            "action": action.to_index(),
            "reward": reward,
            "is_attack": action.detection != AttackType.NORMAL,
            "blocked": action.defense >= DefenseAction.BLOCK,
            "success": reward > 0
        })
        
        # 训练
        loss = rl_agent.train_step()
        
        # 更新检测准确率
        if true_attack_type is not None:
            rl_agent.update_detection_accuracy(action.detection, true_attack_type)
        
        # 衰减探索率
        rl_agent.decay_epsilon()
        
        return loss
    
    def save_all_models(self, directory: str):
        """保存所有模型"""
        Path(directory).mkdir(parents=True, exist_ok=True)
        for agent_id, rl_agent in self.rl_agents.items():
            filepath = Path(directory) / f"{agent_id}_attack_defense.pt"
            rl_agent.save_model(str(filepath))
    
    def load_all_models(self, directory: str):
        """加载所有模型"""
        directory = Path(directory)
        if not directory.exists():
            return
        
        for filepath in directory.glob("*_attack_defense.pt"):
            agent_id = filepath.stem.replace("_attack_defense", "")
            if agent_id in self.rl_agents:
                self.rl_agents[agent_id].load_model(str(filepath))
    
    def get_all_stats(self) -> Dict[str, Dict]:
        """获取所有智能体的统计信息"""
        return {
            agent_id: agent.get_stats()
            for agent_id, agent in self.rl_agents.items()
        }
