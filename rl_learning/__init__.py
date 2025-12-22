"""
强化学习模块
提供基于Q-Learning的信任权重优化功能
"""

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

__all__ = [
    'RLEngine',
    'TrustWeights',
    'QLearningOptimizer',
    'OnlineRLOptimizer',
    'RLTrustOptimizer',
    'RewardCalculator',
    'TrustGenome',
    'EvolutionEngine',
    'EvolutionaryTrustOptimizer',
]




