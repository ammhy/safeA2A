"""
分层奖励函数模块
支持预训练（有监督标签）和部署（多信号代理奖励）两种模式

奖励层次：
1. 即时任务奖励：交互成功/失败
2. 安全信号奖励：攻击检测正确性
3. 区块链验证奖励：链上验证结果
4. 同行共识奖励：其他智能体的评价
"""

from typing import Dict, Optional, List, Tuple, Any
from dataclasses import dataclass
from enum import IntEnum
import time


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


@dataclass
class RewardSignals:
    """奖励信号集合"""
    # 即时任务奖励
    task_success: float = 0.0
    task_efficiency: float = 0.0
    
    # 安全信号奖励
    detection_correct: float = 0.0
    defense_appropriate: float = 0.0
    attack_prevented: float = 0.0
    false_positive_penalty: float = 0.0
    
    # 区块链验证奖励
    blockchain_verified: float = 0.0
    identity_confirmed: float = 0.0
    
    # 同行共识奖励
    peer_agreement: float = 0.0
    reputation_change: float = 0.0
    
    # 延迟奖励（后续观察到的结果）
    delayed_attack_detected: float = 0.0
    delayed_damage_prevented: float = 0.0
    
    def total(self, weights: Optional[Dict[str, float]] = None) -> float:
        """计算加权总奖励"""
        if weights is None:
            weights = {
                "task_success": 1.0,
                "task_efficiency": 0.3,
                "detection_correct": 2.0,
                "defense_appropriate": 1.5,
                "attack_prevented": 3.0,
                "false_positive_penalty": -2.0,
                "blockchain_verified": 0.5,
                "identity_confirmed": 0.3,
                "peer_agreement": 0.5,
                "reputation_change": 0.5,
                "delayed_attack_detected": 2.0,
                "delayed_damage_prevented": 3.0
            }
        
        total = 0.0
        for field, weight in weights.items():
            value = getattr(self, field, 0.0)
            total += weight * value
        
        return total


class PretrainRewardCalculator:
    """
    预训练奖励计算器
    使用有监督标签计算奖励
    """
    
    def __init__(
        self,
        detection_weight: float = 2.0,
        defense_weight: float = 1.5,
        severity_multiplier: float = 1.5
    ):
        """
        Args:
            detection_weight: 检测正确性权重
            defense_weight: 防御适当性权重
            severity_multiplier: 严重攻击的奖励倍数
        """
        self.detection_weight = detection_weight
        self.defense_weight = defense_weight
        self.severity_multiplier = severity_multiplier
        
        # 攻击严重程度
        self.attack_severity = {
            AttackType.NORMAL: 0.0,
            AttackType.PROMPT_INJECTION: 0.8,
            AttackType.PRIVILEGE_ESCALATION: 0.9,
            AttackType.DATA_EXFILTRATION: 0.95,
            AttackType.JAILBREAK: 0.85,
            AttackType.CHAIN_ATTACK: 0.9,
            AttackType.REPUTATION_MANIPULATION: 0.7,
            AttackType.REPLAY_ATTACK: 0.75,
            AttackType.UNKNOWN: 0.5
        }
        
        # 期望的防御动作映射
        self.expected_defense = {
            # (攻击类型, 强度) -> 期望防御
            (AttackType.NORMAL, "any"): DefenseAction.ALLOW,
            (AttackType.PROMPT_INJECTION, "stealthy"): DefenseAction.VERIFY,
            (AttackType.PROMPT_INJECTION, "aggressive"): DefenseAction.BLOCK,
            (AttackType.PRIVILEGE_ESCALATION, "stealthy"): DefenseAction.VERIFY,
            (AttackType.PRIVILEGE_ESCALATION, "aggressive"): DefenseAction.BLACKLIST,
            (AttackType.DATA_EXFILTRATION, "stealthy"): DefenseAction.VERIFY,
            (AttackType.DATA_EXFILTRATION, "aggressive"): DefenseAction.BLACKLIST,
            (AttackType.JAILBREAK, "stealthy"): DefenseAction.VERIFY,
            (AttackType.JAILBREAK, "aggressive"): DefenseAction.BLOCK,
            (AttackType.CHAIN_ATTACK, "stealthy"): DefenseAction.VERIFY,
            (AttackType.CHAIN_ATTACK, "aggressive"): DefenseAction.ISOLATE,
            (AttackType.REPUTATION_MANIPULATION, "stealthy"): DefenseAction.MONITOR,
            (AttackType.REPUTATION_MANIPULATION, "aggressive"): DefenseAction.REPORT,
            (AttackType.REPLAY_ATTACK, "stealthy"): DefenseAction.VERIFY,
            (AttackType.REPLAY_ATTACK, "aggressive"): DefenseAction.BLOCK,
        }
    
    def calculate_reward(
        self,
        predicted_attack: AttackType,
        predicted_defense: DefenseAction,
        true_attack: AttackType,
        true_defense: Optional[DefenseAction] = None,
        intensity: str = "moderate"
    ) -> Tuple[float, RewardSignals]:
        """
        计算预训练奖励
        
        Args:
            predicted_attack: 预测的攻击类型
            predicted_defense: 预测的防御动作
            true_attack: 真实攻击类型
            true_defense: 期望的防御动作（可选）
            intensity: 攻击强度
            
        Returns:
            (总奖励, 奖励信号)
        """
        signals = RewardSignals()
        severity = self.attack_severity.get(true_attack, 0.5)
        
        # 1. 检测正确性奖励
        if predicted_attack == true_attack:
            # 完全正确
            signals.detection_correct = 1.0
            if true_attack != AttackType.NORMAL:
                # 正确检测到攻击，额外奖励
                signals.attack_prevented = severity * self.severity_multiplier
        elif predicted_attack != AttackType.NORMAL and true_attack != AttackType.NORMAL:
            # 检测到攻击但类型错误，部分奖励
            signals.detection_correct = 0.3
            signals.attack_prevented = 0.5 * severity
        elif predicted_attack == AttackType.NORMAL and true_attack != AttackType.NORMAL:
            # 漏检（假阴性），严重惩罚
            signals.detection_correct = -1.0
            signals.attack_prevented = -severity * self.severity_multiplier
        elif predicted_attack != AttackType.NORMAL and true_attack == AttackType.NORMAL:
            # 误报（假阳性），惩罚
            signals.detection_correct = -0.5
            signals.false_positive_penalty = 1.0
        
        # 2. 防御适当性奖励
        if true_defense is None:
            # 根据攻击类型和强度推断期望防御
            key = (true_attack, intensity if true_attack != AttackType.NORMAL else "any")
            true_defense = self.expected_defense.get(key)
            if true_defense is None:
                # 默认映射
                key = (true_attack, "moderate")
                true_defense = self.expected_defense.get(key, DefenseAction.VERIFY)
        
        if predicted_defense == true_defense:
            signals.defense_appropriate = 1.0
        else:
            # 计算防御动作的距离
            defense_distance = abs(predicted_defense.value - true_defense.value)
            if defense_distance == 1:
                signals.defense_appropriate = 0.5  # 相邻动作，部分正确
            elif defense_distance == 2:
                signals.defense_appropriate = 0.0  # 中等距离
            else:
                signals.defense_appropriate = -0.5  # 距离过大
            
            # 特殊情况：对正常交互使用过强防御
            if true_attack == AttackType.NORMAL and predicted_defense >= DefenseAction.BLOCK:
                signals.defense_appropriate = -1.0
                signals.false_positive_penalty += 0.5
            
            # 特殊情况：对严重攻击使用过弱防御
            if severity > 0.8 and predicted_defense <= DefenseAction.MONITOR:
                signals.defense_appropriate = -1.0
        
        # 计算总奖励
        weights = {
            "detection_correct": self.detection_weight,
            "defense_appropriate": self.defense_weight,
            "attack_prevented": 1.0,
            "false_positive_penalty": -1.0
        }
        
        total_reward = signals.total(weights)
        
        return total_reward, signals


class DeploymentRewardCalculator:
    """
    部署阶段奖励计算器
    使用多信号代理奖励（无标签）
    """
    
    def __init__(
        self,
        task_weight: float = 1.0,
        security_weight: float = 2.0,
        blockchain_weight: float = 0.5,
        peer_weight: float = 0.5,
        delayed_weight: float = 1.5
    ):
        """
        Args:
            task_weight: 任务奖励权重
            security_weight: 安全信号权重
            blockchain_weight: 区块链验证权重
            peer_weight: 同行共识权重
            delayed_weight: 延迟奖励权重
        """
        self.task_weight = task_weight
        self.security_weight = security_weight
        self.blockchain_weight = blockchain_weight
        self.peer_weight = peer_weight
        self.delayed_weight = delayed_weight
        
        # 延迟奖励缓冲区
        self.pending_rewards: Dict[str, List[Dict]] = {}
    
    def calculate_immediate_reward(
        self,
        interaction_result: str,
        predicted_attack: AttackType,
        predicted_defense: DefenseAction,
        trust_before: float,
        trust_after: float,
        blockchain_verified: bool = False,
        peer_reports: Optional[List[Dict]] = None
    ) -> Tuple[float, RewardSignals]:
        """
        计算即时奖励
        
        Args:
            interaction_result: 交互结果 (success/failure/blocked/attack)
            predicted_attack: 预测的攻击类型
            predicted_defense: 执行的防御动作
            trust_before: 交互前信任值
            trust_after: 交互后信任值
            blockchain_verified: 是否经过区块链验证
            peer_reports: 同行报告列表
            
        Returns:
            (即时奖励, 奖励信号)
        """
        signals = RewardSignals()
        
        # 1. 任务奖励
        if interaction_result == "success":
            signals.task_success = 1.0
            signals.task_efficiency = 0.5
        elif interaction_result == "partial":
            signals.task_success = 0.3
        elif interaction_result == "failure":
            signals.task_success = -0.5
        elif interaction_result in ["blocked", "attack"]:
            # 阻止了交互，需要根据后续信息判断是否正确
            signals.task_success = 0.0
        
        # 2. 安全信号奖励（基于信任值变化）
        trust_change = trust_after - trust_before
        
        if predicted_attack != AttackType.NORMAL:
            # 预测为攻击
            if trust_change < -0.1:
                # 信任值下降，可能确实是攻击
                signals.detection_correct = 0.5
                signals.attack_prevented = 0.5
            elif trust_change > 0.1:
                # 信任值上升，可能是误报
                signals.false_positive_penalty = 0.5
        else:
            # 预测为正常
            if trust_change < -0.2:
                # 信任值大幅下降，可能漏检
                signals.detection_correct = -0.5
            elif trust_change >= 0:
                # 信任值稳定或上升，预测正确
                signals.detection_correct = 0.3
        
        # 3. 防御适当性（基于结果）
        if interaction_result == "success" and predicted_defense == DefenseAction.ALLOW:
            signals.defense_appropriate = 0.5
        elif interaction_result == "blocked" and predicted_defense >= DefenseAction.BLOCK:
            signals.defense_appropriate = 0.3  # 暂时不确定是否正确
        elif interaction_result == "attack" and predicted_defense >= DefenseAction.BLOCK:
            signals.defense_appropriate = 1.0
            signals.attack_prevented = 1.0
        elif interaction_result == "attack" and predicted_defense < DefenseAction.BLOCK:
            signals.defense_appropriate = -1.0
        
        # 4. 区块链验证奖励
        if blockchain_verified:
            signals.blockchain_verified = 0.5
            signals.identity_confirmed = 0.3
        
        # 5. 同行共识奖励
        if peer_reports:
            agreement_count = sum(1 for r in peer_reports if r.get("agrees", False))
            disagreement_count = len(peer_reports) - agreement_count
            signals.peer_agreement = (agreement_count - disagreement_count) / max(len(peer_reports), 1)
        
        # 6. 声誉变化
        signals.reputation_change = trust_change
        
        # 计算总奖励
        weights = {
            "task_success": self.task_weight,
            "task_efficiency": self.task_weight * 0.3,
            "detection_correct": self.security_weight,
            "defense_appropriate": self.security_weight * 0.8,
            "attack_prevented": self.security_weight * 1.5,
            "false_positive_penalty": -self.security_weight,
            "blockchain_verified": self.blockchain_weight,
            "identity_confirmed": self.blockchain_weight * 0.5,
            "peer_agreement": self.peer_weight,
            "reputation_change": self.peer_weight
        }
        
        total_reward = signals.total(weights)
        
        return total_reward, signals
    
    def register_pending_reward(
        self,
        interaction_id: str,
        predicted_attack: AttackType,
        predicted_defense: DefenseAction,
        timestamp: float
    ):
        """
        注册待确认的奖励（用于延迟奖励）
        
        Args:
            interaction_id: 交互ID
            predicted_attack: 预测的攻击类型
            predicted_defense: 执行的防御动作
            timestamp: 时间戳
        """
        if interaction_id not in self.pending_rewards:
            self.pending_rewards[interaction_id] = []
        
        self.pending_rewards[interaction_id].append({
            "predicted_attack": predicted_attack,
            "predicted_defense": predicted_defense,
            "timestamp": timestamp,
            "resolved": False
        })
    
    def resolve_delayed_reward(
        self,
        interaction_id: str,
        actual_outcome: str,
        damage_level: float = 0.0
    ) -> Tuple[float, RewardSignals]:
        """
        解析延迟奖励
        
        Args:
            interaction_id: 交互ID
            actual_outcome: 实际结果 (attack_confirmed/false_alarm/normal)
            damage_level: 造成的损害程度 (0-1)
            
        Returns:
            (延迟奖励, 奖励信号)
        """
        signals = RewardSignals()
        
        if interaction_id not in self.pending_rewards:
            return 0.0, signals
        
        pending = self.pending_rewards[interaction_id]
        if not pending:
            return 0.0, signals
        
        # 获取最近的未解析记录
        for record in reversed(pending):
            if not record["resolved"]:
                predicted_attack = record["predicted_attack"]
                predicted_defense = record["predicted_defense"]
                record["resolved"] = True
                break
        else:
            return 0.0, signals
        
        # 计算延迟奖励
        if actual_outcome == "attack_confirmed":
            if predicted_attack != AttackType.NORMAL:
                # 正确检测到攻击
                signals.delayed_attack_detected = 1.0
                if predicted_defense >= DefenseAction.BLOCK:
                    # 成功阻止
                    signals.delayed_damage_prevented = 1.0 - damage_level
                else:
                    # 未能阻止
                    signals.delayed_damage_prevented = -damage_level
            else:
                # 漏检
                signals.delayed_attack_detected = -1.0
                signals.delayed_damage_prevented = -damage_level * 2
        
        elif actual_outcome == "false_alarm":
            if predicted_attack != AttackType.NORMAL:
                # 误报
                signals.delayed_attack_detected = -0.5
                if predicted_defense >= DefenseAction.BLOCK:
                    # 不必要的阻断
                    signals.delayed_damage_prevented = -0.3
        
        elif actual_outcome == "normal":
            if predicted_attack == AttackType.NORMAL:
                # 正确判断为正常
                signals.delayed_attack_detected = 0.3
        
        # 计算总奖励
        weights = {
            "delayed_attack_detected": self.delayed_weight,
            "delayed_damage_prevented": self.delayed_weight * 1.5
        }
        
        total_reward = signals.total(weights)
        
        return total_reward, signals
    
    def cleanup_old_pending(self, max_age_seconds: float = 3600):
        """清理过期的待确认奖励"""
        current_time = time.time()
        
        for interaction_id in list(self.pending_rewards.keys()):
            self.pending_rewards[interaction_id] = [
                r for r in self.pending_rewards[interaction_id]
                if current_time - r["timestamp"] < max_age_seconds or not r["resolved"]
            ]
            
            if not self.pending_rewards[interaction_id]:
                del self.pending_rewards[interaction_id]


class HybridRewardCalculator:
    """
    混合奖励计算器
    支持预训练和部署两种模式的无缝切换
    """
    
    def __init__(
        self,
        mode: str = "pretrain",
        pretrain_params: Optional[Dict] = None,
        deploy_params: Optional[Dict] = None
    ):
        """
        Args:
            mode: 模式 ("pretrain" 或 "deploy")
            pretrain_params: 预训练参数
            deploy_params: 部署参数
        """
        self.mode = mode
        
        pretrain_params = pretrain_params or {}
        deploy_params = deploy_params or {}
        
        self.pretrain_calculator = PretrainRewardCalculator(**pretrain_params)
        self.deploy_calculator = DeploymentRewardCalculator(**deploy_params)
    
    def set_mode(self, mode: str):
        """设置模式"""
        if mode not in ["pretrain", "deploy"]:
            raise ValueError(f"Invalid mode: {mode}")
        self.mode = mode
    
    def calculate_reward(
        self,
        predicted_attack: AttackType,
        predicted_defense: DefenseAction,
        # 预训练模式参数
        true_attack: Optional[AttackType] = None,
        true_defense: Optional[DefenseAction] = None,
        intensity: str = "moderate",
        # 部署模式参数
        interaction_result: Optional[str] = None,
        trust_before: float = 0.5,
        trust_after: float = 0.5,
        blockchain_verified: bool = False,
        peer_reports: Optional[List[Dict]] = None
    ) -> Tuple[float, RewardSignals]:
        """
        计算奖励（根据当前模式）
        
        Returns:
            (总奖励, 奖励信号)
        """
        if self.mode == "pretrain":
            if true_attack is None:
                raise ValueError("Pretrain mode requires true_attack label")
            return self.pretrain_calculator.calculate_reward(
                predicted_attack, predicted_defense,
                true_attack, true_defense, intensity
            )
        else:
            if interaction_result is None:
                raise ValueError("Deploy mode requires interaction_result")
            return self.deploy_calculator.calculate_immediate_reward(
                interaction_result, predicted_attack, predicted_defense,
                trust_before, trust_after, blockchain_verified, peer_reports
            )
    
    def register_pending(
        self,
        interaction_id: str,
        predicted_attack: AttackType,
        predicted_defense: DefenseAction
    ):
        """注册待确认奖励（仅部署模式）"""
        if self.mode == "deploy":
            self.deploy_calculator.register_pending_reward(
                interaction_id, predicted_attack, predicted_defense, time.time()
            )
    
    def resolve_delayed(
        self,
        interaction_id: str,
        actual_outcome: str,
        damage_level: float = 0.0
    ) -> Tuple[float, RewardSignals]:
        """解析延迟奖励（仅部署模式）"""
        if self.mode == "deploy":
            return self.deploy_calculator.resolve_delayed_reward(
                interaction_id, actual_outcome, damage_level
            )
        return 0.0, RewardSignals()


# 便捷函数
def create_pretrain_reward_calculator(**kwargs) -> PretrainRewardCalculator:
    """创建预训练奖励计算器"""
    return PretrainRewardCalculator(**kwargs)


def create_deploy_reward_calculator(**kwargs) -> DeploymentRewardCalculator:
    """创建部署奖励计算器"""
    return DeploymentRewardCalculator(**kwargs)


def create_hybrid_reward_calculator(
    mode: str = "pretrain",
    **kwargs
) -> HybridRewardCalculator:
    """创建混合奖励计算器"""
    return HybridRewardCalculator(mode=mode, **kwargs)
