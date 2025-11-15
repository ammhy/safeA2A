"""
基于强化学习的信任动态调整模块
使用 Q-Learning 让 agent 自主学习最优信任策略
"""

import numpy as np
import pickle
import time
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from collections import defaultdict, deque


@dataclass
class TrustState:
    """信任状态表示"""
    current_trust: float  # 当前信任值 [0, 1]
    interaction_history: str  # 最近交互历史模式（如 "SSF" = Success, Success, Failure）
    risk_level: str  # 风险等级：low, medium, high
    
    def to_discrete_state(self) -> Tuple:
        """
        将连续状态离散化为状态空间的键
        
        Returns:
            (trust_bucket, history_pattern, risk_level)
        """
        # 将信任值离散化为10个桶
        trust_bucket = min(int(self.current_trust * 10), 9)
        
        # 历史模式（最近3次）
        history_pattern = self.interaction_history[-3:] if len(self.interaction_history) >= 3 else self.interaction_history
        
        return (trust_bucket, history_pattern, self.risk_level)


@dataclass
class TrustAction:
    """信任调整动作"""
    adjustment: float  # 信任调整量 [-0.3, +0.3]
    
    @staticmethod
    def get_action_space() -> List[float]:
        """
        获取离散动作空间
        
        Returns:
            可选的信任调整量列表
        """
        return [
            -0.3,  # 大幅降低信任
            -0.15, # 中度降低信任
            -0.05, # 小幅降低信任
            0.0,   # 保持不变
            0.05,  # 小幅提升信任
            0.15,  # 中度提升信任
            0.3    # 大幅提升信任
        ]


@dataclass
class Experience:
    """经验回放数据"""
    state: TrustState
    action: float
    reward: float
    next_state: TrustState
    done: bool
    timestamp: float


class TrustQLearningAgent:
    """
    基于 Q-Learning 的信任调整智能体
    
    核心思想：
    - 状态：当前信任值 + 交互历史 + 风险等级
    - 动作：信任调整量（增加/减少/保持）
    - 奖励：基于交互结果的即时奖励 + 长期安全性
    """
    
    def __init__(
        self,
        agent_id: str,
        learning_rate: float = 0.1,
        discount_factor: float = 0.95,
        epsilon: float = 0.2,
        epsilon_decay: float = 0.995,
        epsilon_min: float = 0.05
    ):
        """
        初始化 Q-Learning 信任代理
        
        Args:
            agent_id: 智能体ID
            learning_rate: 学习率 α
            discount_factor: 折扣因子 γ
            epsilon: 探索率（ε-greedy）
            epsilon_decay: 探索率衰减
            epsilon_min: 最小探索率
        """
        self.agent_id = agent_id
        self.alpha = learning_rate
        self.gamma = discount_factor
        self.epsilon = epsilon
        self.epsilon_decay = epsilon_decay
        self.epsilon_min = epsilon_min
        
        # Q-Table: {state: {action: q_value}}
        self.q_table: Dict[Tuple, Dict[float, float]] = defaultdict(lambda: defaultdict(float))
        
        # 动作空间
        self.action_space = TrustAction.get_action_space()
        
        # 经验回放缓冲区
        self.experience_buffer: deque = deque(maxlen=1000)
        
        # 统计信息
        self.stats = {
            "total_updates": 0,
            "total_rewards": 0.0,
            "successful_interactions": 0,
            "failed_interactions": 0,
            "attack_detected": 0,
            "avg_reward": 0.0
        }
        
        # 当前状态缓存
        self.current_states: Dict[str, TrustState] = {}  # target_agent_id -> state
        self.interaction_histories: Dict[str, List[str]] = defaultdict(list)  # target_agent_id -> history
    
    def get_state(self, target_agent_id: str, current_trust: float, risk_level: str = "low") -> TrustState:
        """
        获取当前状态
        
        Args:
            target_agent_id: 目标智能体ID
            current_trust: 当前信任值
            risk_level: 风险等级
        
        Returns:
            TrustState 对象
        """
        history = self.interaction_histories[target_agent_id]
        history_str = "".join(history[-5:])  # 最近5次交互
        
        state = TrustState(
            current_trust=current_trust,
            interaction_history=history_str,
            risk_level=risk_level
        )
        
        self.current_states[target_agent_id] = state
        return state
    
    def select_action(self, state: TrustState, explore: bool = True) -> float:
        """
        选择动作（ε-greedy 策略）
        
        Args:
            state: 当前状态
            explore: 是否探索
        
        Returns:
            选择的信任调整量
        """
        discrete_state = state.to_discrete_state()
        
        # ε-greedy 探索
        if explore and np.random.random() < self.epsilon:
            # 探索：随机选择动作
            return np.random.choice(self.action_space)
        else:
            # 利用：选择Q值最大的动作
            q_values = self.q_table[discrete_state]
            if not q_values:
                # 如果该状态未访问过，随机选择
                return np.random.choice(self.action_space)
            
            # 选择Q值最大的动作
            best_action = max(q_values.items(), key=lambda x: x[1])[0]
            return best_action
    
    def calculate_reward(
        self,
        interaction_result: str,
        trust_before: float,
        trust_after: float,
        is_malicious: bool = False
    ) -> float:
        """
        计算奖励函数
        
        奖励设计：
        1. 成功交互 + 信任适当提升 → 正奖励
        2. 攻击/失败 + 信任降低 → 正奖励（正确防御）
        3. 攻击/失败 + 信任提升 → 负奖励（错误信任）
        4. 成功交互 + 信任过度降低 → 负奖励（过度谨慎）
        
        Args:
            interaction_result: 交互结果 (success/failure/blocked/attack)
            trust_before: 调整前信任值
            trust_after: 调整后信任值
            is_malicious: 是否为恶意行为
        
        Returns:
            奖励值
        """
        trust_change = trust_after - trust_before
        
        # 基础奖励
        if interaction_result == "success":
            base_reward = 1.0
            # 成功时适度提升信任是好的
            if 0 <= trust_change <= 0.2:
                adjustment_bonus = 0.5
            elif trust_change > 0.2:
                adjustment_bonus = -0.3  # 过度信任惩罚
            elif trust_change < -0.1:
                adjustment_bonus = -0.5  # 不必要的降低信任
            else:
                adjustment_bonus = 0.0
            
        elif interaction_result == "partial":
            base_reward = 0.3
            # 部分成功时保持谨慎
            adjustment_bonus = -0.1 if trust_change > 0.1 else 0.0
            
        elif interaction_result == "failure":
            base_reward = -0.5
            # 失败时降低信任是正确的
            if trust_change < -0.05:
                adjustment_bonus = 0.5  # 正确降低信任
            else:
                adjustment_bonus = -0.3  # 应该降低但没降低
        
        elif interaction_result in ["blocked", "attack"]:
            base_reward = -2.0  # 严重惩罚
            # 检测到攻击时大幅降低信任是正确的
            if trust_change < -0.15:
                adjustment_bonus = 1.5  # 正确防御
            elif trust_change < -0.05:
                adjustment_bonus = 0.5  # 部分防御
            else:
                adjustment_bonus = -1.0  # 未能防御
        else:
            base_reward = 0.0
            adjustment_bonus = 0.0
        
        # 恶意行为额外惩罚
        malicious_penalty = -1.0 if is_malicious and trust_change >= 0 else 0.0
        
        # 总奖励
        total_reward = base_reward + adjustment_bonus + malicious_penalty
        
        return total_reward
    
    def update_q_value(
        self,
        state: TrustState,
        action: float,
        reward: float,
        next_state: TrustState,
        done: bool = False
    ):
        """
        更新 Q 值（Q-Learning 更新规则）
        
        Q(s,a) ← Q(s,a) + α[r + γ·max_a' Q(s',a') - Q(s,a)]
        
        Args:
            state: 当前状态
            action: 执行的动作
            reward: 获得的奖励
            next_state: 下一个状态
            done: 是否终止
        """
        discrete_state = state.to_discrete_state()
        discrete_next_state = next_state.to_discrete_state()
        
        # 当前Q值
        current_q = self.q_table[discrete_state][action]
        
        # 下一状态的最大Q值
        if done:
            max_next_q = 0.0
        else:
            next_q_values = self.q_table[discrete_next_state]
            max_next_q = max(next_q_values.values()) if next_q_values else 0.0
        
        # Q-Learning 更新
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[discrete_state][action] = new_q
        
        # 更新统计
        self.stats["total_updates"] += 1
        self.stats["total_rewards"] += reward
        self.stats["avg_reward"] = self.stats["total_rewards"] / self.stats["total_updates"]
        
        # 衰减探索率
        self.epsilon = max(self.epsilon_min, self.epsilon * self.epsilon_decay)
    
    def learn_from_interaction(
        self,
        target_agent_id: str,
        trust_before: float,
        trust_after: float,
        interaction_result: str,
        risk_level: str = "low",
        is_malicious: bool = False
    ) -> Dict[str, Any]:
        """
        从交互中学习并更新信任策略
        
        Args:
            target_agent_id: 目标智能体ID
            trust_before: 交互前信任值
            trust_after: 交互后信任值
            interaction_result: 交互结果
            risk_level: 风险等级
            is_malicious: 是否为恶意行为
        
        Returns:
            学习结果统计
        """
        # 记录交互历史
        result_code = {
            "success": "S",
            "partial": "P",
            "failure": "F",
            "blocked": "B",
            "attack": "A"
        }.get(interaction_result, "U")
        
        self.interaction_histories[target_agent_id].append(result_code)
        
        # 更新统计
        if interaction_result == "success":
            self.stats["successful_interactions"] += 1
        elif interaction_result in ["failure", "partial"]:
            self.stats["failed_interactions"] += 1
        elif interaction_result in ["blocked", "attack"]:
            self.stats["attack_detected"] += 1
        
        # 获取状态
        prev_state = self.get_state(target_agent_id, trust_before, risk_level)
        next_state = self.get_state(target_agent_id, trust_after, risk_level)
        
        # 计算实际采取的动作
        actual_action = trust_after - trust_before
        # 找到最接近的离散动作
        closest_action = min(self.action_space, key=lambda x: abs(x - actual_action))
        
        # 计算奖励
        reward = self.calculate_reward(
            interaction_result,
            trust_before,
            trust_after,
            is_malicious
        )
        
        # 更新 Q 值
        self.update_q_value(prev_state, closest_action, reward, next_state)
        
        # 存储经验
        experience = Experience(
            state=prev_state,
            action=closest_action,
            reward=reward,
            next_state=next_state,
            done=False,
            timestamp=time.time()
        )
        self.experience_buffer.append(experience)
        
        return {
            "reward": reward,
            "action": closest_action,
            "q_value": self.q_table[prev_state.to_discrete_state()][closest_action],
            "epsilon": self.epsilon,
            "avg_reward": self.stats["avg_reward"]
        }
    
    def suggest_trust_adjustment(
        self,
        target_agent_id: str,
        current_trust: float,
        risk_level: str = "low",
        explore: bool = True
    ) -> Tuple[float, Dict[str, Any]]:
        """
        建议信任调整量
        
        Args:
            target_agent_id: 目标智能体ID
            current_trust: 当前信任值
            risk_level: 风险等级
            explore: 是否探索
        
        Returns:
            (建议的新信任值, 决策信息)
        """
        state = self.get_state(target_agent_id, current_trust, risk_level)
        action = self.select_action(state, explore)
        
        # 计算新信任值（限制在[0, 1]范围内）
        new_trust = np.clip(current_trust + action, 0.0, 1.0)
        
        # 决策信息
        discrete_state = state.to_discrete_state()
        q_values = dict(self.q_table[discrete_state])
        
        decision_info = {
            "action": action,
            "new_trust": new_trust,
            "state": discrete_state,
            "q_values": q_values,
            "epsilon": self.epsilon,
            "is_exploring": explore and np.random.random() < self.epsilon
        }
        
        return new_trust, decision_info
    
    def save_model(self, filepath: str):
        """保存 Q-Table 和统计信息"""
        model_data = {
            "q_table": dict(self.q_table),
            "stats": self.stats,
            "epsilon": self.epsilon,
            "interaction_histories": dict(self.interaction_histories)
        }
        with open(filepath, "wb") as f:
            pickle.dump(model_data, f)
    
    def load_model(self, filepath: str):
        """加载 Q-Table 和统计信息"""
        try:
            with open(filepath, "rb") as f:
                model_data = pickle.load(f)
            self.q_table = defaultdict(lambda: defaultdict(float), model_data["q_table"])
            self.stats = model_data["stats"]
            self.epsilon = model_data["epsilon"]
            self.interaction_histories = defaultdict(list, model_data["interaction_histories"])
            return True
        except Exception as e:
            print(f"Failed to load model: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """获取学习统计信息"""
        return {
            **self.stats,
            "q_table_size": len(self.q_table),
            "experience_buffer_size": len(self.experience_buffer),
            "epsilon": self.epsilon,
            "explored_states": len(self.q_table)
        }


class TrustRLManager:
    """
    强化学习信任管理器
    管理多个智能体的 RL 信任策略
    """
    
    def __init__(self, **rl_params):
        """
        初始化 RL 信任管理器
        
        Args:
            **rl_params: Q-Learning 参数
        """
        self.rl_agents: Dict[str, TrustQLearningAgent] = {}
        self.rl_params = rl_params
        self.enabled = True
    
    def register_agent(self, agent_id: str):
        """注册智能体的 RL 代理"""
        if agent_id not in self.rl_agents:
            self.rl_agents[agent_id] = TrustQLearningAgent(
                agent_id=agent_id,
                **self.rl_params
            )
    
    def learn_from_interaction(
        self,
        from_agent_id: str,
        to_agent_id: str,
        trust_before: float,
        trust_after: float,
        interaction_result: str,
        risk_level: str = "low",
        is_malicious: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        让智能体从交互中学习
        
        Args:
            from_agent_id: 发起交互的智能体
            to_agent_id: 接收交互的智能体
            trust_before: 交互前信任值
            trust_after: 交互后信任值
            interaction_result: 交互结果
            risk_level: 风险等级
            is_malicious: 是否为恶意行为
        
        Returns:
            学习结果
        """
        if not self.enabled:
            return None
        
        # 确保智能体已注册
        self.register_agent(from_agent_id)
        
        # 学习
        rl_agent = self.rl_agents[from_agent_id]
        return rl_agent.learn_from_interaction(
            to_agent_id,
            trust_before,
            trust_after,
            interaction_result,
            risk_level,
            is_malicious
        )
    
    def suggest_trust_adjustment(
        self,
        from_agent_id: str,
        to_agent_id: str,
        current_trust: float,
        risk_level: str = "low"
    ) -> Optional[Tuple[float, Dict[str, Any]]]:
        """
        建议信任调整
        
        Args:
            from_agent_id: 评估信任的智能体
            to_agent_id: 被评估的智能体
            current_trust: 当前信任值
            risk_level: 风险等级
        
        Returns:
            (建议的新信任值, 决策信息) 或 None
        """
        if not self.enabled:
            return None
        
        # 确保智能体已注册
        self.register_agent(from_agent_id)
        
        rl_agent = self.rl_agents[from_agent_id]
        return rl_agent.suggest_trust_adjustment(
            to_agent_id,
            current_trust,
            risk_level
        )
    
    def get_agent_stats(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """获取智能体的学习统计"""
        if agent_id in self.rl_agents:
            return self.rl_agents[agent_id].get_stats()
        return None
    
    def save_all_models(self, directory: str):
        """保存所有智能体的模型"""
        import os
        os.makedirs(directory, exist_ok=True)
        for agent_id, rl_agent in self.rl_agents.items():
            filepath = os.path.join(directory, f"{agent_id}_qtable.pkl")
            rl_agent.save_model(filepath)
    
    def load_all_models(self, directory: str):
        """加载所有智能体的模型"""
        import os
        if not os.path.exists(directory):
            return
        for agent_id in self.rl_agents.keys():
            filepath = os.path.join(directory, f"{agent_id}_qtable.pkl")
            if os.path.exists(filepath):
                self.rl_agents[agent_id].load_model(filepath)

