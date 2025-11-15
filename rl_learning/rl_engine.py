"""
强化学习引擎
实现基于Q-Learning的信任权重优化
"""

import random
import copy
from typing import List, Dict, Tuple, Optional, Callable
from dataclasses import dataclass
import pickle
from pathlib import Path

import numpy as np

from utils.config import config


@dataclass
class TrustWeights:
    """信任权重配置（替代原来的TrustGenome）"""
    alpha: float  # 直接信任权重
    beta: float   # 间接声誉权重
    gamma: float  # 能力证书权重
    delta: float  # 安全风险权重
    fitness: float = 0.0  # 性能评分（用于兼容）
    
    def to_vector(self) -> List[float]:
        """转换为向量"""
        return [self.alpha, self.beta, self.gamma, self.delta]
    
    def normalize(self):
        """归一化权重"""
        total = self.alpha + self.beta + self.gamma + self.delta
        if total > 0:
            self.alpha /= total
            self.beta /= total
            self.gamma /= total
            self.delta /= total
        else:
            # 默认权重
            self.alpha = config.DEFAULT_ALPHA
            self.beta = config.DEFAULT_BETA
            self.gamma = config.DEFAULT_GAMMA
            self.delta = config.DEFAULT_DELTA


# 兼容性别名
TrustGenome = TrustWeights


class QLearningOptimizer:
    """Q-Learning优化器 - 用于信任权重优化"""
    
    def __init__(
        self,
        learning_rate: float = 0.1,
        discount_factor: float = 0.9,
        epsilon: float = 0.2,
        state_bins: int = 10
    ):
        """
        初始化Q-Learning优化器
        
        Args:
            learning_rate: 学习率 α
            discount_factor: 折扣因子 γ
            epsilon: 探索率（epsilon-greedy）
            state_bins: 状态空间离散化的bin数量
        """
        self.learning_rate = learning_rate
        self.discount_factor = discount_factor
        self.epsilon = epsilon
        self.state_bins = state_bins
        
        # Q-Table: {state: {action: q_value}}
        self.q_table: Dict[tuple, Dict[int, float]] = {}
        
        # 动作空间：调整权重的幅度
        self.actions = [-0.3, -0.15, -0.05, 0.0, 0.05, 0.15, 0.3]
        
        # 统计信息
        self.total_updates = 0
        self.episode_rewards = []
    
    def _discretize_state(self, weights: TrustWeights, performance: float) -> tuple:
        """
        将连续状态离散化
        
        Args:
            weights: 当前信任权重
            performance: 当前性能指标（0-1）
            
        Returns:
            离散化的状态元组
        """
        alpha_bin = int(weights.alpha * self.state_bins)
        beta_bin = int(weights.beta * self.state_bins)
        gamma_bin = int(weights.gamma * self.state_bins)
        delta_bin = int(weights.delta * self.state_bins)
        perf_bin = int(performance * self.state_bins)
        
        return (alpha_bin, beta_bin, gamma_bin, delta_bin, perf_bin)
    
    def select_action(self, state: tuple) -> int:
        """
        选择动作（epsilon-greedy策略）
        
        Args:
            state: 当前状态
            
        Returns:
            动作索引
        """
        # 探索
        if random.random() < self.epsilon:
            return random.randint(0, len(self.actions) - 1)
        
        # 利用：选择Q值最大的动作
        if state not in self.q_table:
            self.q_table[state] = {i: 0.0 for i in range(len(self.actions))}
        
        q_values = self.q_table[state]
        max_q = max(q_values.values())
        
        # 如果有多个最大值，随机选择一个
        best_actions = [a for a, q in q_values.items() if q == max_q]
        return random.choice(best_actions)
    
    def update_q_value(
        self,
        state: tuple,
        action: int,
        reward: float,
        next_state: tuple,
        done: bool = False
    ):
        """
        更新Q值
        
        Args:
            state: 当前状态
            action: 执行的动作
            reward: 获得的奖励
            next_state: 下一个状态
            done: 是否结束
        """
        # 初始化Q表
        if state not in self.q_table:
            self.q_table[state] = {i: 0.0 for i in range(len(self.actions))}
        if next_state not in self.q_table:
            self.q_table[next_state] = {i: 0.0 for i in range(len(self.actions))}
        
        # Q-Learning更新公式
        current_q = self.q_table[state][action]
        
        if done:
            target_q = reward
        else:
            max_next_q = max(self.q_table[next_state].values())
            target_q = reward + self.discount_factor * max_next_q
        
        # 更新Q值
        self.q_table[state][action] = current_q + self.learning_rate * (target_q - current_q)
        
        self.total_updates += 1
    
    def optimize_weights(
        self,
        current_weights: TrustWeights,
        performance: float
    ) -> Tuple[TrustWeights, int]:
        """
        基于当前性能优化权重
        
        Args:
            current_weights: 当前权重
            performance: 当前性能（0-1）
            
        Returns:
            (优化后的权重, 选择的动作索引)
        """
        state = self._discretize_state(current_weights, performance)
        action_idx = self.select_action(state)
        
        # 应用动作（调整权重）
        adjustment = self.actions[action_idx]
        new_weights = copy.deepcopy(current_weights)
        
        # 随机选择一个权重进行调整
        weight_to_adjust = random.choice(['alpha', 'beta', 'gamma', 'delta'])
        current_value = getattr(new_weights, weight_to_adjust)
        new_value = max(0.0, min(1.0, current_value + adjustment))
        setattr(new_weights, weight_to_adjust, new_value)
        
        # 归一化
        new_weights.normalize()
        
        return new_weights, action_idx
    
    def save(self, filepath: str):
        """保存Q表"""
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'wb') as f:
            pickle.dump({
                'q_table': self.q_table,
                'total_updates': self.total_updates,
                'episode_rewards': self.episode_rewards
            }, f)
    
    def load(self, filepath: str):
        """加载Q表"""
        if Path(filepath).exists():
            with open(filepath, 'rb') as f:
                data = pickle.load(f)
                self.q_table = data['q_table']
                self.total_updates = data.get('total_updates', 0)
                self.episode_rewards = data.get('episode_rewards', [])


class OnlineRLOptimizer:
    """在线强化学习优化器（替代原来的MicroEvolution）"""
    
    def __init__(
        self,
        initial_weights: Optional[TrustWeights] = None,
        learning_rate: float = 0.1,
        exploration_rate: float = 0.2
    ):
        """
        初始化在线RL优化器
        
        Args:
            initial_weights: 初始权重
            learning_rate: 学习率
            exploration_rate: 探索率
        """
        if initial_weights is None:
            initial_weights = TrustWeights(
                alpha=config.DEFAULT_ALPHA,
                beta=config.DEFAULT_BETA,
                gamma=config.DEFAULT_GAMMA,
                delta=config.DEFAULT_DELTA
            )
        
        self.current_weights = initial_weights
        self.q_learner = QLearningOptimizer(
            learning_rate=learning_rate,
            epsilon=exploration_rate
        )
        
        # 历史记录
        self.performance_history: List[float] = []
        self.weights_history: List[TrustWeights] = []
        
        # 当前episode的状态-动作对
        self.last_state: Optional[tuple] = None
        self.last_action: Optional[int] = None
    
    def select_weights(self, current_performance: float) -> TrustWeights:
        """
        基于当前性能选择权重
        
        Args:
            current_performance: 当前性能指标（0-1）
            
        Returns:
            选择的权重配置
        """
        # 记录当前状态
        self.last_state = self.q_learner._discretize_state(
            self.current_weights,
            current_performance
        )
        
        # 优化权重
        new_weights, action_idx = self.q_learner.optimize_weights(
            self.current_weights,
            current_performance
        )
        
        self.last_action = action_idx
        self.current_weights = new_weights
        
        return copy.deepcopy(new_weights)
    
    def update_reward(self, reward: float, new_performance: float, done: bool = False):
        """
        更新奖励并训练Q-Learning
        
        Args:
            reward: 获得的奖励
            new_performance: 新的性能指标
            done: 是否结束当前episode
        """
        if self.last_state is not None and self.last_action is not None:
            # 计算新状态
            next_state = self.q_learner._discretize_state(
                self.current_weights,
                new_performance
            )
            
            # 更新Q值
            self.q_learner.update_q_value(
                self.last_state,
                self.last_action,
                reward,
                next_state,
                done
            )
            
            # 记录历史
            self.performance_history.append(new_performance)
            self.weights_history.append(copy.deepcopy(self.current_weights))
            
            if len(self.performance_history) > 1000:
                self.performance_history = self.performance_history[-1000:]
                self.weights_history = self.weights_history[-1000:]
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        return {
            'total_updates': self.q_learner.total_updates,
            'q_table_size': len(self.q_learner.q_table),
            'avg_performance': np.mean(self.performance_history) if self.performance_history else 0.0,
            'current_weights': self.current_weights.to_vector()
        }


class RewardCalculator:
    """奖励计算器"""
    
    def __init__(self):
        self.success_weight = 1.0
        self.safety_weight = 2.0
        self.efficiency_weight = 0.5
    
    def calculate_reward(
        self,
        success: bool,
        safety_score: float,
        efficiency_score: float
    ) -> float:
        """计算综合奖励"""
        reward = 0.0
        
        if success:
            reward += self.success_weight
        else:
            reward -= 0.5  # 失败惩罚
        
        reward += safety_score * self.safety_weight
        reward += efficiency_score * self.efficiency_weight
        
        return reward


class RLTrustOptimizer:
    """强化学习信任优化器（替代原来的EvolutionaryTrustOptimizer）"""
    
    def __init__(self):
        self.rl_engine = RLEngine()
        self.reward_calculator = RewardCalculator()
        self.current_weights: Optional[TrustWeights] = None
        self.current_performance: float = 0.5
    
    def initialize(self):
        """初始化优化器"""
        self.rl_engine.initialize_online()
    
    def initialize_online(self, initial_weights: Optional[TrustWeights] = None):
        """初始化在线学习"""
        self.rl_engine.initialize_online(initial_weights)
    
    def get_trust_weights(self) -> TrustWeights:
        """获取当前信任权重"""
        if self.current_weights is None:
            self.current_weights = self.rl_engine.online_select(self.current_performance)
        return self.current_weights
    
    def update_performance(
        self,
        success: bool,
        safety_score: float = 1.0,
        efficiency_score: float = 1.0
    ):
        """更新性能反馈"""
        if self.current_weights is not None:
            reward = self.reward_calculator.calculate_reward(
                success, safety_score, efficiency_score
            )
            
            # 更新性能指标
            if success:
                self.current_performance = min(1.0, self.current_performance + 0.05)
            else:
                self.current_performance = max(0.0, self.current_performance - 0.05)
            
            self.rl_engine.online_update(reward, self.current_performance)
            
            # 重置当前权重，下次会重新选择
            self.current_weights = None
    
    def optimize(self):
        """执行优化（在线学习不需要显式调用）"""
        pass  # 在线学习在每次update时自动优化


class RLEngine:
    """强化学习引擎（替代原来的EvolutionEngine）"""
    
    def __init__(self):
        self.online_optimizer: Optional[OnlineRLOptimizer] = None
        self.q_learner: Optional[QLearningOptimizer] = None
    
    def offline_train(
        self,
        fitness_func: Callable[[TrustWeights], float],
        episodes: int = 100
    ) -> Tuple[TrustWeights, List[float]]:
        """
        离线训练（替代原来的offline_evolve）
        
        Args:
            fitness_func: 评估函数
            episodes: 训练轮数
            
        Returns:
            (最优权重, 性能历史)
        """
        self.q_learner = QLearningOptimizer()
        
        best_weights = TrustWeights(
            alpha=config.DEFAULT_ALPHA,
            beta=config.DEFAULT_BETA,
            gamma=config.DEFAULT_GAMMA,
            delta=config.DEFAULT_DELTA
        )
        best_performance = fitness_func(best_weights)
        
        performance_history = [best_performance]
        
        for episode in range(episodes):
            # 当前权重
            current_weights = copy.deepcopy(best_weights)
            current_performance = fitness_func(current_weights)
            
            # 选择动作并优化
            new_weights, action_idx = self.q_learner.optimize_weights(
                current_weights,
                current_performance
            )
            
            # 评估新权重
            new_performance = fitness_func(new_weights)
            
            # 计算奖励
            reward = new_performance - current_performance
            
            # 更新Q值
            state = self.q_learner._discretize_state(current_weights, current_performance)
            next_state = self.q_learner._discretize_state(new_weights, new_performance)
            self.q_learner.update_q_value(state, action_idx, reward, next_state)
            
            # 更新最优权重
            if new_performance > best_performance:
                best_weights = new_weights
                best_performance = new_performance
            
            performance_history.append(best_performance)
        
        best_weights.fitness = best_performance
        return best_weights, performance_history
    
    def initialize_online(self, initial_weights: Optional[TrustWeights] = None):
        """初始化在线学习"""
        self.online_optimizer = OnlineRLOptimizer(initial_weights)
    
    def online_select(self, current_performance: float) -> TrustWeights:
        """在线选择权重"""
        if self.online_optimizer is None:
            self.initialize_online()
        return self.online_optimizer.select_weights(current_performance)
    
    def online_update(self, reward: float, new_performance: float, done: bool = False):
        """在线更新"""
        if self.online_optimizer:
            self.online_optimizer.update_reward(reward, new_performance, done)
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        if self.online_optimizer:
            return self.online_optimizer.get_statistics()
        return {}
    
    def save_model(self, filepath: str):
        """保存模型"""
        if self.q_learner:
            self.q_learner.save(filepath)
        elif self.online_optimizer:
            self.online_optimizer.q_learner.save(filepath)
    
    def load_model(self, filepath: str):
        """加载模型"""
        if self.q_learner:
            self.q_learner.load(filepath)
        elif self.online_optimizer:
            self.online_optimizer.q_learner.load(filepath)


# 兼容性别名
EvolutionEngine = RLEngine
EvolutionaryTrustOptimizer = RLTrustOptimizer

