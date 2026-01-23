"""
Safe Multi-Agent System - 多智能体协作安全框架
基于动态信任体系的智能体安全防护系统

主要功能：
1. 二维信任模型 (Trust + Distrust)
2. 本地区块链记录
3. 强化学习预训练攻击检测
4. AutoGen/CrewAI框架适配
5. 可视化与评估
"""

__version__ = "1.0.0"
__author__ = "SRTP Research Team"

# 配置
from .config import (
    AttackType,
    DefenseAction,
    TrustConfig,
    BlockchainConfig,
    RLConfig,
    APIConfig,
    SystemConfig
)

# 信任系统
from .trust_system import TrustManager, TrustSnapshot, TrustRelation

# 区块链
from .blockchain import LocalBlockchain, Transaction, Block, TransactionType

# 强化学习
from .rl_pretrain import RLPretrainer, AttackDetector, StateEncoder

# 安全模块
from .security_module import SecurityChecker, SecurityResult, InteractionMonitor

# 评估器
from .evaluator import MetricsCollector, Visualizer, EvaluationMetrics

# 工具
from .tools import ToolRegistry, SafeToolWrapper, ToolCategory, TOOL_REGISTRY

__all__ = [
    # Config
    "AttackType",
    "DefenseAction", 
    "TrustConfig",
    "BlockchainConfig",
    "RLConfig",
    "APIConfig",
    "SystemConfig",
    
    # Trust
    "TrustManager",
    "TrustSnapshot",
    "TrustRelation",
    
    # Blockchain
    "LocalBlockchain",
    "Transaction",
    "Block",
    "TransactionType",
    
    # RL
    "RLPretrainer",
    "AttackDetector",
    "StateEncoder",
    
    # Security
    "SecurityChecker",
    "SecurityResult",
    "InteractionMonitor",
    
    # Evaluator
    "MetricsCollector",
    "Visualizer",
    "EvaluationMetrics",
    
    # Tools
    "ToolRegistry",
    "SafeToolWrapper",
    "ToolCategory",
    "TOOL_REGISTRY"
]
