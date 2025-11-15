"""
全局配置文件
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class GlobalConfig:
    """全局配置"""
    
    # 信任权重默认值
    DEFAULT_ALPHA: float = 0.35  # 直接信任权重（降低，给风险惩罚更多空间）
    DEFAULT_BETA: float = 0.25   # 间接声誉权重（降低）
    DEFAULT_GAMMA: float = 0.15  # 能力证书权重（降低）
    DEFAULT_DELTA: float = 0.25  # 安全风险权重（提升，确保攻击后信任值显著降低）
    
    # 时间衰减参数
    TIME_DECAY_FACTOR: float = 0.95  # 时间衰减系数
    TIME_DECAY_WINDOW: float = 86400.0  # 衰减时间窗口（秒，默认1天）
    
    # 区块链配置
    BLOCKCHAIN_STORAGE_PATH: str = "./blockchain/storage/data.json"
    MERKLE_ANCHOR_INTERVAL: int = 100  # 每100条记录执行一次Merkle锚定
    
    # 安全配置
    MAX_RISK_SCORE: float = 1.0  # 最大风险评分
    MALICIOUS_THRESHOLD: float = 0.7  # 恶意行为阈值
    
    # 强化学习配置（原进化学习配置）
    POPULATION_SIZE: int = 20  # 种群大小（用于兼容）
    MUTATION_RATE: float = 0.1  # 变异率（用于兼容）
    CROSSOVER_RATE: float = 0.7  # 交叉率
    ELITE_SIZE: int = 2  # 精英个体数量
    MAX_GENERATIONS: int = 50  # 最大迭代代数
    
    # 强化学习配置（Q-Learning信任调整）
    RL_LEARNING_RATE: float = 0.1  # 学习率 α
    RL_DISCOUNT_FACTOR: float = 0.95  # 折扣因子 γ
    RL_EPSILON: float = 0.2  # 初始探索率
    RL_EPSILON_DECAY: float = 0.995  # 探索率衰减
    RL_EPSILON_MIN: float = 0.05  # 最小探索率
    RL_VERBOSE: bool = False  # 是否显示RL学习详情
    RL_MODEL_SAVE_DIR: str = "./rl_models"  # RL模型保存目录
    
    # API配置
    DEFAULT_API_TIMEOUT: int = 30  # 默认超时时间（秒）
    DEFAULT_MAX_RETRIES: int = 3   # 默认最大重试次数
    
    # 日志配置
    LOG_FILE: str = "agent_interactions.log"
    LOG_LEVEL: str = "INFO"  # DEBUG, INFO, WARNING, ERROR
    
    # 模拟环境配置
    DEFAULT_NUM_AGENTS: int = 5  # 默认智能体数量
    DEFAULT_NUM_INTERACTIONS: int = 30  # 默认交互次数
    
    
# 全局配置实例
config = GlobalConfig()




