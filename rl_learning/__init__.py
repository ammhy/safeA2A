"""
强化学习模块
提供基于Q-Learning的信任权重优化功能
"""

# 新的强化学习实现
from .rl_engine import (
    RLEngine, 
    TrustWeights, 
    QLearningOptimizer, 
    OnlineRLOptimizer,
    RLTrustOptimizer,
    RewardCalculator
)

# 兼容性别名（保持向后兼容）
from .rl_engine import TrustGenome, EvolutionEngine, EvolutionaryTrustOptimizer

# 旧的进化学习实现（已弃用，保留用于兼容）
try:
    from .evolution_engine import GeneticAlgorithm, MicroEvolution
except ImportError:
    # 如果旧文件不存在，使用空类占位
    class GeneticAlgorithm:
        pass
    class MicroEvolution:
        pass

__all__ = [
    # 新的强化学习API
    'RLEngine',
    'TrustWeights',
    'QLearningOptimizer',
    'OnlineRLOptimizer',
    'RLTrustOptimizer',
    'RewardCalculator',
    # 兼容性别名
    'TrustGenome',
    'EvolutionEngine',
    'EvolutionaryTrustOptimizer',
    # 旧API（已弃用）
    'GeneticAlgorithm',
    'MicroEvolution'
]




