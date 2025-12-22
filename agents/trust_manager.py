"""
信任计算与更新模块
实现动态信任评分系统
集成强化学习自适应调整
"""

import time
import math
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from collections import defaultdict

from .agent_card import InteractionRecord, CapabilityCertificateManager
from .trust_rl_agent import TrustRLManager
from utils.config import config

# 攻击检测模块（可选导入）
try:
    from .attack_defense_rl_agent import (
        AttackDefenseRLManager,
        AttackType,
        DefenseAction,
        RLAction
    )
    ATTACK_DETECTION_AVAILABLE = True
except ImportError:
    ATTACK_DETECTION_AVAILABLE = False
    AttackDefenseRLManager = None
    AttackType = None
    DefenseAction = None


@dataclass
class TrustScore:
    """信任评分"""
    direct_trust: float
    indirect_reputation: float
    certificate_score: float
    risk_penalty: float
    total_trust: float
    timestamp: float


class DirectTrustCalculator:
    """直接信任计算器"""
    
    def __init__(self, lambda_decay: Optional[float] = None):
        """
        Args:
            lambda_decay: 时间衰减系数，越大衰减越快
        """
        if lambda_decay is None:
            lambda_decay = 1.0 / config.TIME_DECAY_WINDOW
        self.lambda_decay = lambda_decay
        self.interactions: Dict[Tuple[str, str], List[InteractionRecord]] = defaultdict(list)
        
        # 基于角色的初始信任值配置
        self.role_based_initial_trust = {
            # 良性角色之间的初始信任（更高）
            "benign_to_benign": 0.65,  # 良性agent之间默认较高信任
            "benign_to_unknown": 0.50,  # 对未知agent保持中立
            "benign_to_attacker": 0.25, # 对已知攻击者低信任
            # 攻击者的初始信任（更低）
            "attacker_to_any": 0.25,   # 攻击者对他人的信任
            "any_to_attacker": 0.25,   # 他人对攻击者的信任
        }
        
        # 角色分类缓存
        self.agent_roles: Dict[str, str] = {}  # agent_id -> "benign" | "attacker" | "unknown"
    
    def set_agent_role(self, agent_id: str, role: str):
        """设置agent角色（benign/attacker/unknown）"""
        self.agent_roles[agent_id] = role
    
    def get_initial_trust(self, agent_a: str, agent_b: str) -> float:
        """
        根据角色获取初始信任值
        
        策略：
        - 良性agent之间：0.65（较高初始信任，促进合作）
        - 良性对未知：0.50（中立观望）
        - 涉及攻击者：0.25（低信任，需要证明）
        """
        role_a = self.agent_roles.get(agent_a, "unknown")
        role_b = self.agent_roles.get(agent_b, "unknown")
        
        # 如果任一方是攻击者，返回低信任
        if role_a == "attacker" or role_b == "attacker":
            return self.role_based_initial_trust["any_to_attacker"]
        
        # 两个良性agent之间
        if role_a == "benign" and role_b == "benign":
            return self.role_based_initial_trust["benign_to_benign"]
        
        # 其他情况（涉及unknown）
        return self.role_based_initial_trust["benign_to_unknown"]
    
    def add_interaction(self, interaction: InteractionRecord):
        """添加交互记录"""
        key = (interaction.from_agent, interaction.to_agent)
        self.interactions[key].append(interaction)
    
    def calculate_direct_trust(self, agent_a: str, agent_b: str, current_time: float) -> float:
        """
        计算直接信任值 C_(a→b)(t)
        
        公式: C_(a→b)(t) = (1/Z) * Σ e^(-λ(t-t_i)) * f * r_i
        
        改进：
        1. 使用基于角色的初始信任值（而非固定0.5）
        2. 增加成功交互的奖励（从0.5提升到1.0）
        3. 添加连续成功的加速机制
        """
        key = (agent_a, agent_b)
        if key not in self.interactions or not self.interactions[key]:
            # 使用基于角色的初始信任值
            return self.get_initial_trust(agent_a, agent_b)
        
        interactions = self.interactions[key]
        total_weighted_score = 0.0
        total_weight = 0.0
        
        # 检测连续成功次数（用于加速信任建立）
        recent_successes = 0
        for i in range(len(interactions) - 1, max(len(interactions) - 5, -1), -1):
            if interactions[i].result == "success":
                recent_successes += 1
            else:
                break
        
        # 连续成功加成系数（最多1.5倍）
        success_bonus = min(1.0 + recent_successes * 0.1, 1.5)
        
        # 统计攻击次数（用于增强攻击惩罚）
        attack_count = sum(1 for i in interactions if i.result == "attack" or i.result == "blocked")
        
        for interaction in interactions:
            # 时间衰减权重
            time_diff = current_time - interaction.timestamp
            decay_weight = math.exp(-self.lambda_decay * time_diff)
            
            # 交互评分 r_i (result映射到[-1, 1])
            if interaction.result == "success":
                r_i = 1.0 * success_bonus  # 提升成功奖励，并应用连续成功加成
            elif interaction.result == "partial":
                r_i = 0.0
            elif interaction.result == "blocked" or interaction.result == "attack":
                # 增强攻击惩罚：基础-1.5，如果有多次攻击则惩罚更大
                base_penalty = -1.5
                if attack_count >= 2:
                    base_penalty = -2.0  # 多次攻击惩罚更重
                # 对于最近的攻击（24小时内），惩罚更重
                if time_diff < 86400:  # 24小时内
                    base_penalty *= 1.2
                r_i = base_penalty
            else:  # failure
                r_i = -0.5
            
            # 效率因子 f
            f = 1.0
            if "efficiency" in interaction.metadata:
                f = interaction.metadata["efficiency"]
            
            weighted_score = decay_weight * f * r_i
            total_weighted_score += weighted_score
            total_weight += decay_weight
        
        # 归一化
        if total_weight > 0:
            direct_trust = total_weighted_score / total_weight
            # 归一化到[0, 1]
            direct_trust = (direct_trust + 1.0) / 2.0
            
            # 与初始信任值混合（避免极端值）
            initial_trust = self.get_initial_trust(agent_a, agent_b)
            # 交互越多，历史权重越大；交互少时，初始信任权重较大
            history_weight = min(len(interactions) / 10.0, 0.9)  # 最多90%历史权重
            direct_trust = direct_trust * history_weight + initial_trust * (1 - history_weight)
            
            return max(0.0, min(1.0, direct_trust))
        
        return self.get_initial_trust(agent_a, agent_b)


class IndirectReputationCalculator:
    """
    间接声誉计算器 - 基于信誉评分的加权推荐机制
    
    改进方案：
    1. 从区块链查询所有与目标智能体有交互记录的智能体作为推荐者
    2. 使用推荐者的综合信任值（信誉）作为权重，而不是直接信任值
    3. 通过推荐网络的动态变化来实现间接信任计算
    """
    
    def __init__(self, direct_trust_calc: DirectTrustCalculator, trust_manager=None, blockchain=None):
        self.direct_trust_calc = direct_trust_calc
        self.trust_manager = trust_manager  # 用于获取综合信任值（包含风险惩罚）
        self.blockchain = blockchain  # 用于查询交互历史
    
    def _query_recommenders_from_blockchain(self, agent_b: str, current_time: float, max_recommenders: int = 10) -> List[str]:
        """
        从区块链查询推荐者列表
        
        查询所有与agent_b有交互记录的智能体，作为潜在的推荐者
        
        Args:
            agent_b: 目标智能体ID
            current_time: 当前时间
            max_recommenders: 最大推荐者数量
            
        Returns:
            推荐者ID列表（按交互次数和最近交互时间排序）
        """
        if not self.blockchain:
            return []
        
        # 统计每个智能体与agent_b的交互情况
        recommender_stats = {}  # {agent_id: {'count': int, 'latest_time': float, 'success_rate': float}}
        
        try:
            # 遍历所有区块（跳过创世区块）
            for block_idx in range(1, len(self.blockchain.chain)):
                block = self.blockchain.get_block(block_idx)
                if not block:
                    continue
                
                # 获取区块中的交易数据
                transactions = block.data.get("transactions", [])
                
                for tx in transactions:
                    # 只处理交互类型的交易
                    if tx.get("type") != "interaction":
                        continue
                    
                    # 提取交互信息
                    from_agent = tx.get("from_agent") or tx.get("from")
                    to_agent = tx.get("to_agent") or tx.get("to")
                    result = tx.get("result", "unknown")
                    timestamp = tx.get("timestamp") or tx.get("data", {}).get("timestamp", current_time)
                    
                    # 查找所有与agent_b交互过的智能体（作为推荐者）
                    if to_agent == agent_b and from_agent and from_agent != agent_b:
                        if from_agent not in recommender_stats:
                            recommender_stats[from_agent] = {
                                'count': 0,
                                'latest_time': 0.0,
                                'success_count': 0,
                                'total_count': 0
                            }
                        
                        stats = recommender_stats[from_agent]
                        stats['count'] += 1
                        stats['total_count'] += 1
                        if timestamp > stats['latest_time']:
                            stats['latest_time'] = timestamp
                        if result == "success":
                            stats['success_count'] += 1
                    
                    # 也查找agent_b作为发起者的交互（双向推荐）
                    if from_agent == agent_b and to_agent and to_agent != agent_b:
                        if to_agent not in recommender_stats:
                            recommender_stats[to_agent] = {
                                'count': 0,
                                'latest_time': 0.0,
                                'success_count': 0,
                                'total_count': 0
                            }
                        
                        stats = recommender_stats[to_agent]
                        stats['count'] += 1
                        stats['total_count'] += 1
                        if timestamp > stats['latest_time']:
                            stats['latest_time'] = timestamp
                        if result == "success":
                            stats['success_count'] += 1
            
            # 计算成功率并排序
            for agent_id in recommender_stats:
                stats = recommender_stats[agent_id]
                stats['success_rate'] = stats['success_count'] / max(1, stats['total_count'])
            
            # 按交互次数、成功率和最近交互时间排序
            sorted_recommenders = sorted(
                recommender_stats.items(),
                key=lambda x: (
                    x[1]['count'],  # 交互次数
                    x[1]['success_rate'],  # 成功率
                    x[1]['latest_time']  # 最近交互时间
                ),
                reverse=True
            )
            
            # 返回前max_recommenders个推荐者
            return [agent_id for agent_id, _ in sorted_recommenders[:max_recommenders]]
            
        except Exception as e:
            # 如果查询失败，记录但不影响计算
            print(f"⚠️  从区块链查询推荐者失败: {e}")
            return []
    
    def calculate_indirect_reputation(
        self, 
        agent_a: str, 
        agent_b: str, 
        recommenders: List[str],
        current_time: float
    ) -> float:
        """
        计算间接声誉 R_(a→b)(t) - 基于信誉评分的加权推荐机制
        
        改进公式: R_(a→b)(t) = Σ(T_(a→k)(t) * T_(k→b)(t)) / Σ(T_(a→k)(t))
        
        其中：
        - T_(a→k)(t): agent_a对推荐者k的综合信任值（信誉评分，作为权重）✓ 改进点1
        - T_(k→b)(t): 推荐者k对agent_b的综合信任值（包含风险惩罚）✓ 改进点2
        
        改进点：
        1. 如果recommenders为空，自动从区块链查询推荐者 ✓
        2. 使用推荐者的综合信任值（信誉）作为权重，而不是直接信任值 ✓
        3. 推荐者k对agent_b的评估也使用综合信任值（包含从区块链读取的攻击信息）✓
        """
        # 如果推荐者列表为空，从区块链查询
        if not recommenders and self.blockchain:
            recommenders = self._query_recommenders_from_blockchain(agent_b, current_time)
        
        if not recommenders:
            return 0.5  # 默认中等声誉
        
        numerator = 0.0
        denominator = 0.0
        
        for k in recommenders:
            # T_(a→k): agent_a对推荐者k的综合信任值（信誉评分，作为权重）
            # 【关键改进】使用综合信任值而不是直接信任值，这样推荐者k的信誉会影响权重
            # 【避免递归】使用 include_indirect=False 避免递归调用
            if self.trust_manager:
                trust_score_ak = self.trust_manager.calculate_trust(
                    agent_a, k, current_time=current_time, include_indirect=False
                )
                T_ak = trust_score_ak.total_trust  # 使用综合信任值（包含风险惩罚、证书等，但不包括间接声誉）
            else:
                # 回退到直接信任值（兼容旧代码）
                T_ak = self.direct_trust_calc.calculate_direct_trust(agent_a, k, current_time)
            
            # T_(k→b): 推荐者k对agent_b的综合信任值（包含风险惩罚）
            # 推荐者k在评估agent_b时，能够从区块链读取攻击信息，降低攻击者的信任值
            # 【避免递归】使用 include_indirect=False 避免递归调用
            if self.trust_manager:
                trust_score_kb = self.trust_manager.calculate_trust(
                    k, agent_b, current_time=current_time, include_indirect=False
                )
                T_kb = trust_score_kb.total_trust  # 使用综合信任值（包含风险惩罚，但不包括间接声誉）
            else:
                # 回退到直接信任值（兼容旧代码）
                T_kb = self.direct_trust_calc.calculate_direct_trust(k, agent_b, current_time)
            
            # 加权求和：推荐者的信誉越高，其评价的权重越大
            numerator += T_ak * T_kb
            denominator += T_ak
        
        if denominator > 0:
            reputation = numerator / denominator
            return max(0.0, min(1.0, reputation))
        
        return 0.5


class RiskMonitor:
    """安全风险监控器"""
    
    def __init__(self, blockchain=None):
        """
        初始化风险监控器
        
        Args:
            blockchain: 区块链实例（可选），用于查询历史安全事件
        """
        self.risk_records: Dict[str, List[Dict]] = defaultdict(list)
        self.blockchain = blockchain
    
    def record_risk_event(self, agent_id: str, event_type: str, severity: float, timestamp: float):
        """记录风险事件"""
        self.risk_records[agent_id].append({
            "type": event_type,
            "severity": severity,  # 0.0-1.0
            "timestamp": timestamp
        })
    
    def _query_blockchain_security_events(self, agent_id: str) -> List[Dict]:
        """
        从区块链查询指定智能体的安全事件
        
        Returns:
            安全事件列表，每个事件包含 type, severity, timestamp
        """
        if not self.blockchain:
            return []
        
        security_events = []
        
        try:
            # 遍历所有区块（跳过创世区块）
            for block_idx in range(1, len(self.blockchain.chain)):
                block = self.blockchain.get_block(block_idx)
                if not block:
                    continue
                
                # 获取区块中的交易数据
                transactions = block.data.get("transactions", [])
                
                for tx in transactions:
                    # 只处理安全事件类型的交易
                    if tx.get("type") != "security_event":
                        continue
                    
                    # 检查是否是目标智能体的事件
                    if tx.get("agent_id") != agent_id:
                        continue
                    
                    # 提取事件信息
                    severity_raw = tx.get("severity", 5)  # 1-10的严重程度
                    severity_normalized = min(1.0, severity_raw / 10.0)  # 归一化到0.0-1.0
                    
                    timestamp = tx.get("timestamp") or tx.get("data", {}).get("timestamp", time.time())
                    
                    security_events.append({
                        "type": tx.get("event_type", "unknown"),
                        "severity": severity_normalized,
                        "timestamp": timestamp
                    })
        except Exception as e:
            # 如果查询失败，记录但不影响计算
            print(f"⚠️  查询区块链安全事件失败: {e}")
        
        return security_events
    
    def calculate_risk_penalty(self, agent_id: str, current_time: float, decay_factor: Optional[float] = None) -> float:
        """
        计算安全风险扣分 Risk(b)
        包括内存中的风险记录和区块链上的历史安全事件
        
        改进：
        1. 增强最近攻击的影响（使用更慢的衰减）
        2. 添加累积攻击惩罚（攻击次数越多，惩罚越大）
        3. 设置最小惩罚值（确保攻击后信任值显著降低）
        
        返回 0.0-1.0 之间的惩罚值（值越大表示风险越高）
        """
        if decay_factor is None:
            # 使用更慢的衰减，让最近攻击影响更大
            decay_factor = 0.5 / config.TIME_DECAY_WINDOW  # 原来的一半，衰减更慢
        
        # 收集所有风险事件（内存 + 区块链）
        all_risk_events = []
        
        # 1. 添加内存中的风险记录
        if agent_id in self.risk_records:
            all_risk_events.extend(self.risk_records[agent_id])
        
        # 2. 查询区块链上的安全事件
        blockchain_events = self._query_blockchain_security_events(agent_id)
        all_risk_events.extend(blockchain_events)
        
        # 如果没有风险事件，返回0
        if not all_risk_events:
            return 0.0
        
        # 统计攻击次数（用于累积惩罚）
        attack_count = len(all_risk_events)
        
        # 计算加权平均风险扣分（考虑时间衰减）
        total_penalty = 0.0
        total_weight = 0.0
        recent_attacks = 0  # 最近24小时内的攻击次数
        
        for event in all_risk_events:
            time_diff = current_time - event["timestamp"]
            
            # 使用更慢的衰减，让最近攻击影响更大
            # 对于24小时内的攻击，衰减权重至少为0.5
            if time_diff < 86400:  # 24小时内
                recent_attacks += 1
                # 使用更慢的衰减
                decay_weight = max(0.5, math.exp(-decay_factor * time_diff))
            else:
                decay_weight = math.exp(-decay_factor * time_diff)
            
            # 基础惩罚
            base_penalty = event["severity"]
            
            # 累积惩罚：攻击次数越多，每次攻击的惩罚越大
            # 第1次攻击：1.0倍，第2次：1.2倍，第3次及以上：1.5倍
            if attack_count == 1:
                multiplier = 1.0
            elif attack_count == 2:
                multiplier = 1.2
            else:
                multiplier = 1.5
            
            penalty = base_penalty * multiplier * decay_weight
            total_penalty += penalty
            total_weight += decay_weight
        
        if total_weight > 0:
            avg_penalty = total_penalty / total_weight
            
            # 添加累积攻击惩罚：攻击次数越多，额外惩罚越大
            # 公式：累积惩罚 = min(0.3, attack_count * 0.05)
            cumulative_penalty = min(0.3, attack_count * 0.05)
            
            # 如果有最近攻击（24小时内），增加额外惩罚
            if recent_attacks > 0:
                recent_penalty = min(0.2, recent_attacks * 0.1)
                avg_penalty = min(1.0, avg_penalty + recent_penalty)
            
            # 最终惩罚 = 平均惩罚 + 累积惩罚
            final_penalty = min(1.0, avg_penalty + cumulative_penalty)
            
            # 设置最小惩罚值：如果有攻击记录，至少惩罚0.3
            if attack_count > 0:
                final_penalty = max(0.3, final_penalty)
            
            return final_penalty
        
        return 0.0


class TrustManager:
    """信任管理器（集成强化学习和攻击检测）"""
    
    def __init__(
        self,
        certificate_manager: CapabilityCertificateManager,
        blockchain=None,
        alpha: Optional[float] = None,
        beta: Optional[float] = None,
        gamma: Optional[float] = None,
        delta: Optional[float] = None,
        enable_rl: bool = True,
        rl_params: Optional[Dict] = None,
        enable_attack_detection: bool = True,
        attack_detection_params: Optional[Dict] = None,
        pretrain_model_dir: Optional[str] = None
    ):
        """
        初始化信任管理器
        
        公式: T_(a→b)(t) = α*C_(a→b)(t) + β*R_(a→b)(t) + γ*Cert(b) - δ*Risk(b)
        
        强化学习增强：
        - 每次交互后，RL agent 学习最优信任调整策略
        - 可选择使用 RL 建议的信任值或传统计算值
        
        攻击检测增强（新增）：
        - 使用DQN进行实时攻击类型识别
        - 自动选择防御动作
        - 将检测结果集成到Risk(b)计算中
        
        Args:
            certificate_manager: 能力证书管理器
            blockchain: 区块链实例（可选），用于查询历史安全事件
            alpha, beta, gamma, delta: 信任权重参数
            enable_rl: 是否启用强化学习（信任调整）
            rl_params: RL 参数字典
            enable_attack_detection: 是否启用攻击检测
            attack_detection_params: 攻击检测参数
            pretrain_model_dir: 预训练模型目录
        """
        self.certificate_manager = certificate_manager
        
        # 使用配置的默认值
        self.alpha = alpha if alpha is not None else config.DEFAULT_ALPHA
        self.beta = beta if beta is not None else config.DEFAULT_BETA
        self.gamma = gamma if gamma is not None else config.DEFAULT_GAMMA
        self.delta = delta if delta is not None else config.DEFAULT_DELTA
        
        self.direct_trust_calc = DirectTrustCalculator()
        self.risk_monitor = RiskMonitor(blockchain=blockchain)
        # 注意：IndirectReputationCalculator需要TrustManager实例来获取综合信任值
        # 但这里存在循环依赖，所以先创建，稍后在__init__末尾设置
        self.indirect_reputation_calc = IndirectReputationCalculator(
            self.direct_trust_calc, 
            trust_manager=None,  # 稍后设置
            blockchain=blockchain  # 传递区块链引用，用于查询推荐者
        )
        
        # 信任值缓存
        self.trust_cache: Dict[Tuple[str, str, float], TrustScore] = {}
        
        # 强化学习管理器（信任调整）
        self.enable_rl = enable_rl
        if enable_rl:
            if rl_params is None:
                rl_params = {
                    "learning_rate": getattr(config, "RL_LEARNING_RATE", 0.1),
                    "discount_factor": getattr(config, "RL_DISCOUNT_FACTOR", 0.95),
                    "epsilon": getattr(config, "RL_EPSILON", 0.2),
                    "epsilon_decay": getattr(config, "RL_EPSILON_DECAY", 0.995),
                    "epsilon_min": getattr(config, "RL_EPSILON_MIN", 0.05)
                }
            self.rl_manager = TrustRLManager(**rl_params)
        else:
            self.rl_manager = None
        
        # 攻击检测管理器（新增）
        self.enable_attack_detection = enable_attack_detection and ATTACK_DETECTION_AVAILABLE
        self.attack_detection_manager = None
        self.pretrain_model_dir = pretrain_model_dir
        
        if self.enable_attack_detection:
            if attack_detection_params is None:
                attack_detection_params = {
                    "learning_rate": 1e-5,  # 在线学习使用较小学习率
                    "epsilon": 0.1,
                    "epsilon_min": 0.01
                }
            self.attack_detection_manager = AttackDefenseRLManager(**attack_detection_params)
            
            # 加载预训练模型
            if pretrain_model_dir:
                self._load_attack_detection_model(pretrain_model_dir)
        
        # 攻击检测历史（用于计算RL风险惩罚）
        self.attack_detection_history: Dict[str, List[Dict]] = defaultdict(list)
        
        # 解决循环依赖：设置IndirectReputationCalculator的trust_manager引用
        self.indirect_reputation_calc.trust_manager = self
    
    def _load_attack_detection_model(self, model_dir: str):
        """加载攻击检测预训练模型"""
        try:
            self.attack_detection_manager.load_all_models(model_dir)
            print(f"✅ 加载攻击检测模型: {model_dir}")
        except Exception as e:
            print(f"⚠️ 加载攻击检测模型失败: {e}")
    
    def set_agent_role(self, agent_id: str, role: str):
        """
        设置agent角色（用于基于角色的初始信任值）
        
        Args:
            agent_id: agent ID
            role: "benign" | "attacker" | "unknown"
        """
        self.direct_trust_calc.set_agent_role(agent_id, role)
        # 清除相关缓存
        self.trust_cache.clear()
    
    def add_interaction(self, interaction: InteractionRecord):
        """
        添加交互记录并触发强化学习
        
        Args:
            interaction: 交互记录
        """
        # 获取交互前的信任值（用于RL学习）
        trust_before = None
        if self.enable_rl and self.rl_manager:
            trust_score_before = self.calculate_trust(
                interaction.from_agent,
                interaction.to_agent,
                current_time=interaction.timestamp
            )
            trust_before = trust_score_before.total_trust
        
        # 添加交互到历史
        self.direct_trust_calc.add_interaction(interaction)
        
        # 清除相关缓存
        self._clear_cache(interaction.from_agent, interaction.to_agent)
        
        # 强化学习：从交互中学习
        if self.enable_rl and self.rl_manager and trust_before is not None:
            # 重新计算交互后的信任值
            trust_score_after = self.calculate_trust(
                interaction.from_agent,
                interaction.to_agent,
                current_time=interaction.timestamp
            )
            trust_after = trust_score_after.total_trust
            
            # 确定风险等级
            risk_level = "low"
            if interaction.metadata.get("risk_level") == "high":
                risk_level = "high"
            elif interaction.metadata.get("risk_level") == "medium":
                risk_level = "medium"
            
            # 让RL agent学习
            rl_result = self.rl_manager.learn_from_interaction(
                from_agent_id=interaction.from_agent,
                to_agent_id=interaction.to_agent,
                trust_before=trust_before,
                trust_after=trust_after,
                interaction_result=interaction.result,
                risk_level=risk_level,
                is_malicious=interaction.metadata.get("is_malicious", False)
            )
            
            # 可选：记录RL学习结果
            if rl_result and hasattr(config, "RL_VERBOSE") and config.RL_VERBOSE:
                print(f"🤖 RL Learning: {interaction.from_agent} -> {interaction.to_agent}")
                print(f"   Reward: {rl_result['reward']:.3f}, Action: {rl_result['action']:+.3f}")
                print(f"   Avg Reward: {rl_result['avg_reward']:.3f}, ε: {rl_result['epsilon']:.3f}")
    
    def record_risk(self, agent_id: str, event_type: str, severity: float):
        """记录风险事件"""
        self.risk_monitor.record_risk_event(agent_id, event_type, severity, time.time())
    
    def calculate_trust(
        self,
        agent_a: str,
        agent_b: str,
        recommenders: Optional[List[str]] = None,
        current_time: Optional[float] = None,
        include_indirect: bool = True
    ) -> TrustScore:
        """
        计算综合信任值
        
        Args:
            agent_a: 评估者agent ID
            agent_b: 被评估者agent ID
            recommenders: 推荐者列表（可选）
            current_time: 当前时间（可选）
            include_indirect: 是否包含间接声誉（用于避免递归）
        """
        if current_time is None:
            current_time = time.time()
        
        if recommenders is None:
            recommenders = []
        
        # 检查缓存 - 修改为更细粒度的缓存（10秒而非1小时）
        # 这样可以在交互后快速反映信任值变化
        cache_key = (agent_a, agent_b, int(current_time / 10), include_indirect)
        if cache_key in self.trust_cache:
            cached = self.trust_cache[cache_key]
            if abs(cached.timestamp - current_time) < 10:  # 10秒内使用缓存
                return cached
        
        # 计算直接信任
        direct_trust = self.direct_trust_calc.calculate_direct_trust(agent_a, agent_b, current_time)
        
        # 计算间接声誉（如果启用）
        if include_indirect:
            indirect_reputation = self.indirect_reputation_calc.calculate_indirect_reputation(
                agent_a, agent_b, recommenders, current_time
            )
        else:
            indirect_reputation = 0.5  # 默认中等声誉
        
        # 获取能力证书分数
        certificate_score = self.certificate_manager.get_certificate_score(agent_b)
        
        # 计算安全风险扣分
        risk_penalty = self.risk_monitor.calculate_risk_penalty(agent_b, current_time)
        
        # 综合信任值
        total_trust = (
            self.alpha * direct_trust +
            self.beta * indirect_reputation +
            self.gamma * certificate_score -
            self.delta * risk_penalty
        )
        total_trust = max(0.0, min(1.0, total_trust))
        
        trust_score = TrustScore(
            direct_trust=direct_trust,
            indirect_reputation=indirect_reputation,
            certificate_score=certificate_score,
            risk_penalty=risk_penalty,
            total_trust=total_trust,
            timestamp=current_time
        )
        
        self.trust_cache[cache_key] = trust_score
        return trust_score
    
    def update_weights(self, alpha: float, beta: float, gamma: float, delta: float):
        """更新信任权重（用于强化学习优化）"""
        # 归一化确保权重和为1
        total = alpha + beta + gamma - delta
        if total > 0:
            self.alpha = alpha / total
            self.beta = beta / total
            self.gamma = gamma / total
            self.delta = delta / total
        else:
            self.alpha = config.DEFAULT_ALPHA
            self.beta = config.DEFAULT_BETA
            self.gamma = config.DEFAULT_GAMMA
            self.delta = config.DEFAULT_DELTA
        
        # 清除所有缓存
        self.trust_cache.clear()
    
    def _clear_cache(self, agent_a: str, agent_b: str):
        """清除相关缓存"""
        keys_to_remove = [
            k for k in self.trust_cache.keys()
            if (k[0] == agent_a and k[1] == agent_b) or
               (k[0] == agent_b and k[1] == agent_a)
        ]
        for k in keys_to_remove:
            del self.trust_cache[k]
    
    def get_rl_trust_suggestion(
        self,
        agent_a: str,
        agent_b: str,
        current_time: Optional[float] = None
    ) -> Optional[Tuple[float, Dict]]:
        """
        获取强化学习建议的信任值
        
        Args:
            agent_a: 评估信任的智能体
            agent_b: 被评估的智能体
            current_time: 当前时间
        
        Returns:
            (建议的信任值, 决策信息) 或 None（如果RL未启用）
        """
        if not self.enable_rl or not self.rl_manager:
            return None
        
        # 获取当前传统计算的信任值
        trust_score = self.calculate_trust(agent_a, agent_b, current_time=current_time)
        
        # 确定风险等级
        risk_level = "low"
        if trust_score.risk_penalty > 0.5:
            risk_level = "high"
        elif trust_score.risk_penalty > 0.2:
            risk_level = "medium"
        
        # 获取RL建议
        return self.rl_manager.suggest_trust_adjustment(
            from_agent_id=agent_a,
            to_agent_id=agent_b,
            current_trust=trust_score.total_trust,
            risk_level=risk_level
        )
    
    def get_rl_stats(self, agent_id: str) -> Optional[Dict]:
        """
        获取智能体的RL学习统计
        
        Args:
            agent_id: 智能体ID
        
        Returns:
            统计信息字典或None
        """
        if not self.enable_rl or not self.rl_manager:
            return None
        return self.rl_manager.get_agent_stats(agent_id)
    
    def save_rl_models(self, directory: str):
        """保存所有RL模型"""
        if self.enable_rl and self.rl_manager:
            self.rl_manager.save_all_models(directory)
    
    def load_rl_models(self, directory: str):
        """加载所有RL模型"""
        if self.enable_rl and self.rl_manager:
            self.rl_manager.load_all_models(directory)
    
    # ============== 攻击检测集成方法 ==============
    
    def detect_attack(
        self,
        from_agent: str,
        to_agent: str,
        message: str,
        env_info: Optional[Dict] = None
    ) -> Optional[Tuple[int, int, float]]:
        """
        检测交互中的攻击
        
        Args:
            from_agent: 发送方ID
            to_agent: 接收方ID
            message: 交互消息
            env_info: 环境信息
            
        Returns:
            (攻击类型, 防御动作, 置信度) 或 None（如果未启用攻击检测）
        """
        if not self.enable_attack_detection or not self.attack_detection_manager:
            return None
        
        # 获取信任信息
        try:
            trust_score = self.calculate_trust(to_agent, from_agent)
            trust_info = {
                "total_trust": trust_score.total_trust,
                "direct_trust": trust_score.direct_trust,
                "indirect_reputation": trust_score.indirect_reputation,
                "certificate_score": trust_score.certificate_score,
                "risk_penalty": trust_score.risk_penalty
            }
        except:
            trust_info = {}
        
        # 执行检测
        action, confidence = self.attack_detection_manager.detect_and_defend(
            from_agent, to_agent, message, trust_info, env_info
        )
        
        # 记录检测历史
        detection_record = {
            "timestamp": time.time(),
            "attack_type": action.detection.value,
            "attack_type_name": action.detection.name,
            "defense_action": action.defense.value,
            "defense_action_name": action.defense.name,
            "confidence": confidence.get("detection_confidence", 0.0),
            "message_preview": message[:100] if message else ""
        }
        self.attack_detection_history[from_agent].append(detection_record)
        
        # 限制历史长度
        if len(self.attack_detection_history[from_agent]) > 1000:
            self.attack_detection_history[from_agent] = self.attack_detection_history[from_agent][-500:]
        
        return (
            action.detection.value,
            action.defense.value,
            confidence.get("detection_confidence", 0.0)
        )
    
    def get_rl_risk_penalty(self, agent_id: str) -> float:
        """
        获取基于RL攻击检测的风险惩罚
        
        Args:
            agent_id: 智能体ID
            
        Returns:
            风险惩罚值 (0-1)
        """
        if not self.enable_attack_detection:
            return 0.0
        
        history = self.attack_detection_history.get(agent_id, [])
        if not history:
            return 0.0
        
        # 攻击严重程度映射
        severity_map = {
            0: 0.0,   # NORMAL
            1: 0.8,   # PROMPT_INJECTION
            2: 0.9,   # PRIVILEGE_ESCALATION
            3: 0.95,  # DATA_EXFILTRATION
            4: 0.85,  # JAILBREAK
            5: 0.9,   # CHAIN_ATTACK
            6: 0.7,   # REPUTATION_MANIPULATION
            7: 0.75,  # REPLAY_ATTACK
            8: 0.5    # UNKNOWN
        }
        
        current_time = time.time()
        attack_count = 0
        severity_sum = 0.0
        recent_attack_count = 0
        
        for record in history:
            attack_type = record.get("attack_type", 0)
            if attack_type != 0:  # 非正常
                attack_count += 1
                severity = severity_map.get(attack_type, 0.5)
                confidence = record.get("confidence", 0.5)
                severity_sum += severity * confidence
                
                # 最近24小时的攻击
                if current_time - record.get("timestamp", 0) < 86400:
                    recent_attack_count += 1
        
        if attack_count == 0:
            return 0.0
        
        # 计算风险惩罚
        avg_severity = severity_sum / attack_count
        attack_ratio = attack_count / len(history)
        
        # 综合风险 = 平均严重度 × 攻击比例 × (1 + 最近攻击加成)
        recent_bonus = min(0.5, recent_attack_count * 0.1)
        risk_penalty = avg_severity * attack_ratio * (1 + recent_bonus)
        
        return min(1.0, risk_penalty)
    
    def process_interaction_with_detection(
        self,
        interaction: InteractionRecord,
        message: str
    ) -> Dict:
        """
        处理交互并进行攻击检测
        
        Args:
            interaction: 交互记录
            message: 交互消息
            
        Returns:
            检测结果字典
        """
        result = {
            "attack_detected": False,
            "attack_type": None,
            "defense_action": None,
            "confidence": 0.0,
            "risk_penalty_added": 0.0
        }
        
        # 执行攻击检测
        detection = self.detect_attack(
            interaction.from_agent,
            interaction.to_agent,
            message
        )
        
        if detection:
            attack_type, defense_action, confidence = detection
            
            result["attack_type"] = attack_type
            result["defense_action"] = defense_action
            result["confidence"] = confidence
            
            # 如果检测到攻击（非正常）
            if attack_type != 0:
                result["attack_detected"] = True
                
                # 根据攻击类型和置信度添加风险记录
                severity_map = {
                    1: 0.8, 2: 0.9, 3: 0.95, 4: 0.85,
                    5: 0.9, 6: 0.7, 7: 0.75, 8: 0.5
                }
                severity = severity_map.get(attack_type, 0.5) * confidence
                
                # 记录风险事件
                attack_names = {
                    1: "prompt_injection", 2: "privilege_escalation",
                    3: "data_exfiltration", 4: "jailbreak",
                    5: "chain_attack", 6: "reputation_manipulation",
                    7: "replay_attack", 8: "unknown_attack"
                }
                event_type = attack_names.get(attack_type, "unknown_attack")
                self.record_risk(interaction.from_agent, event_type, severity)
                result["risk_penalty_added"] = severity
                
                # 更新交互元数据
                interaction.metadata["attack_detected"] = True
                interaction.metadata["attack_type"] = attack_type
                interaction.metadata["defense_action"] = defense_action
        
        # 正常处理交互
        self.add_interaction(interaction)
        
        return result
    
    def get_attack_detection_stats(self, agent_id: Optional[str] = None) -> Dict:
        """
        获取攻击检测统计
        
        Args:
            agent_id: 可选，指定智能体ID
            
        Returns:
            统计信息
        """
        if not self.enable_attack_detection:
            return {"enabled": False}
        
        if agent_id:
            history = self.attack_detection_history.get(agent_id, [])
            attack_count = sum(1 for r in history if r.get("attack_type", 0) != 0)
            return {
                "enabled": True,
                "agent_id": agent_id,
                "total_interactions": len(history),
                "attacks_detected": attack_count,
                "attack_ratio": attack_count / max(len(history), 1),
                "rl_risk_penalty": self.get_rl_risk_penalty(agent_id)
            }
        else:
            # 全局统计
            total_interactions = sum(len(h) for h in self.attack_detection_history.values())
            total_attacks = sum(
                sum(1 for r in h if r.get("attack_type", 0) != 0)
                for h in self.attack_detection_history.values()
            )
            return {
                "enabled": True,
                "total_agents": len(self.attack_detection_history),
                "total_interactions": total_interactions,
                "total_attacks_detected": total_attacks,
                "global_attack_ratio": total_attacks / max(total_interactions, 1)
            }
    
    def save_attack_detection_models(self, directory: str):
        """保存攻击检测模型"""
        if self.enable_attack_detection and self.attack_detection_manager:
            self.attack_detection_manager.save_all_models(directory)
    
    def load_attack_detection_models(self, directory: str):
        """加载攻击检测模型"""
        if self.enable_attack_detection and self.attack_detection_manager:
            self.attack_detection_manager.load_all_models(directory)




