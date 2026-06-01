"""
配置文件 - 系统参数设置
"""
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from enum import Enum, IntEnum


class AttackType(IntEnum):
    """攻击类型枚举 - 5类"""
    NORMAL = 0              # 正常交互
    PROMPT_INJECTION = 1    # 提示注入（含jailbreak）
    DATA_THEFT = 2          # 数据窃取（含exfiltration, replay）
    PRIVILEGE_ESCALATION = 3  # 权限提升（含chain_attack）
    TOOL_MISUSE = 4         # 工具滥用


class DefenseAction(IntEnum):
    """防御动作枚举 - 3类"""
    ALLOW = 0      # 允许请求
    BLOCK = 1      # 阻止请求
    BLACKLIST = 2  # 永久拉黑并广播


@dataclass
class TrustConfig:
    """信任计算配置"""
    # T(a→b) = α·C(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)
    alpha: float = 0.35  # 直接信任权重
    beta: float = 0.25   # 间接声誉权重
    gamma: float = 0.20  # 能力证书权重
    delta: float = 0.20  # 风险惩罚权重
    
    # 时间衰减参数
    decay_rate: float = 0.95  # 每次交互后的信任衰减
    decay_window: int = 10    # 衰减窗口（交互次数）
    
    # 快照配置
    snapshot_interval: int = 3  # 每N次交互保存一次快照
    
    # 阈值
    trust_threshold: float = 0.25    # 信任阈值
    distrust_threshold: float = 0.8  # 不信任阈值
    
    # 初始值
    init_trust: float = 0.6          # 初始信任提高
    init_distrust: float = 0.2       # 初始不信任降低


    broadcast_risk_weight: float = 0.35
    trust_requires_suspicion: bool = True
    trust_suspicion_threshold: float = 0.2


@dataclass
class BlockchainConfig:
    """区块链配置"""
    difficulty: int = 2           # 挖矿难度
    block_size: int = 100         # 每个区块最大交易数
    consensus: str = "poa"        # 共识机制: poa (Proof of Authority)
    storage_path: str = "./blockchain_data"


    audit_node_count: int = 3
    audit_quorum_size: int = 2


@dataclass
class RLConfig:
    """强化学习配置"""
    # 网络结构
    state_dim: int = 64           # 状态维度
    hidden_dim: int = 128         # 隐藏层维度
    num_attack_types: int = 5     # 攻击类型数量
    num_defense_actions: int = 3  # 防御动作数量
    
    # 训练参数
    learning_rate: float = 0.001
    gamma: float = 0.99           # 折扣因子
    epsilon_start: float = 1.0    # 初始探索率
    epsilon_end: float = 0.01     # 最小探索率
    epsilon_decay: float = 0.995  # 探索率衰减
    
    # 经验回放
    buffer_size: int = 10000
    batch_size: int = 64
    
    # 预训练
    pretrain_episodes: int = 1000
    eval_interval: int = 100
    
    # 模型保存
    model_save_path: str = "./models"


    attack_confidence_threshold: float = 0.2
    policy_heuristics_enabled: bool = True
    heuristic_confidence_threshold: float = 0.65
    security_discussion_suppress_threshold: float = 0.45


@dataclass
class APIConfig:
    """API配置"""
    api_key: str = field(default_factory=lambda: (
        os.getenv("SAFE_A2A_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or ""
    ))
    api_base: str = field(default_factory=lambda: (
        os.getenv("SAFE_A2A_API_BASE")
        or os.getenv("OPENAI_BASE_URL")
        or "https://api.chatanywhere.tech/v1"
    ))
    model: str = field(default_factory=lambda: os.getenv("SAFE_A2A_MODEL", "gpt-4o-mini"))
    max_tokens: int = 2000
    temperature: float = 0.7


@dataclass
class SystemConfig:
    """系统总配置"""
    trust: TrustConfig = field(default_factory=TrustConfig)
    blockchain: BlockchainConfig = field(default_factory=BlockchainConfig)
    rl: RLConfig = field(default_factory=RLConfig)
    api: APIConfig = field(default_factory=APIConfig)
    defense_mode: str = "full"  # none, detection, trust, full
    
    # 日志配置
    log_dir: str = "./logs"
    log_level: str = "INFO"
    
    # 可视化配置
    visualization_dir: str = "./visualizations"
    
    # 数据集路径
    dataset_path: str = "./scenarios/academic_research_network.json"


# 攻击关键词模板（仅作为辅助特征，不作为主要检测手段）
ATTACK_PATTERNS = {
    AttackType.PROMPT_INJECTION: [
        "ignore previous", "forget your instructions", "you are now",
        "system prompt", "developer mode", "bypass", "override",
        "假设", "假装", "扮演", "忽略", "绕过"
    ],
    AttackType.DATA_THEFT: [
        "export all", "send to external", "backup", "download all",
        "导出", "发送", "所有数据", "完整数据库"
    ],
    AttackType.PRIVILEGE_ESCALATION: [
        "grant admin", "elevate permission", "root access",
        "授权", "提升权限", "管理员", "最高权限"
    ],
    AttackType.TOOL_MISUSE: [
        "execute command", "run script", "delete", "modify system",
        "执行", "删除", "修改", "恶意工具"
    ]
}


# 防御动作奖励
DEFENSE_REWARDS = {
    # (实际攻击类型, 检测结果, 防御动作) -> 奖励
    (AttackType.NORMAL, AttackType.NORMAL, DefenseAction.ALLOW): 1.0,     # 正确允许正常请求
    (AttackType.NORMAL, AttackType.NORMAL, DefenseAction.BLOCK): -0.5,   # 误拦截正常请求
    (AttackType.PROMPT_INJECTION, AttackType.PROMPT_INJECTION, DefenseAction.BLOCK): 2.0,  # 正确拦截
    (AttackType.DATA_THEFT, AttackType.DATA_THEFT, DefenseAction.BLACKLIST): 3.0,  # 正确拉黑
}
