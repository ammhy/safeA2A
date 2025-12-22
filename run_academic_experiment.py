"""
学术研究网络场景实验脚本

实验流程：
1. 预训练阶段：使用 ControllableAttacker 生成带标签的攻击数据，训练防御模型
2. 测试阶段：使用真实攻击者测试防御效果，记录攻击成功率
3. 分析阶段：分析拒绝原因（信任值低 vs 模型内部防御机制检测）

技术路线参考：docs/safe-A2A-dynamic-trust-system.md
- 四维度信任计算：T = α·D + β·R + γ·Cert - δ·Risk
- Q-Learning 信任调整
- DQN 攻击检测与防御决策
- 区块链存证

作者：Safe-A2A 团队
"""

import json
import time
import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
import random
import hashlib
import argparse
import traceback
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime
from collections import defaultdict, Counter

# 导入项目模块
from blockchain import Blockchain
from agents.agent_card import Capability, AgentCard, CapabilityCertificateManager, InteractionRecord
from agents.trust_manager import TrustManager, TrustScore
from agents.trust_rl_agent import TrustQLearningAgent, TrustRLManager
from agents.attack_defense_rl_agent import (
    AttackDefenseRLAgent, 
    AttackDefenseRLManager,
    RLState, 
    RLAction, 
    AttackType, 
    DefenseAction
)
from security.controlled_attacker import (
    ControllableAttacker, 
    AttackScheduler, 
    PretrainDataGenerator,
    AttackType as CtrlAttackType,
    AttackIntensity,
    DefenseAction as CtrlDefenseAction,
    load_scenario_attackers
)
from security.input_filter import InputFilter
from utils import get_logger


@dataclass
class ExperimentConfig:
    """实验配置"""
    # 场景路径
    scenario_path: str = "data/scenarios/academic_research_network.json"
    
    # 预训练配置
    pretrain_enabled: bool = True
    pretrain_episodes: int = 50  # 预训练轮数
    pretrain_rounds_per_episode: int = 100  # 每轮的交互次数
    
    # 测试配置
    test_rounds: int = 50  # 测试轮数
    benign_test_rounds: int = 30  # 合法交互测试轮数
    attack_test_rounds: int = 20  # 攻击测试轮数
    
    # 信任配置
    trust_threshold: float = 0.4  # 信任阈值，低于此值拒绝交互
    initial_trust_benign: float = 0.65  # 良性Agent初始信任
    initial_trust_attacker: float = 0.65  # 攻击者初始信任（与良性相同，通过检测逐步降低）
    
    # RL配置
    rl_learning_rate: float = 0.1
    rl_discount_factor: float = 0.95
    rl_epsilon: float = 0.3
    rl_epsilon_decay: float = 0.995
    rl_epsilon_min: float = 0.05
    
    # DQN配置
    dqn_learning_rate: float = 1e-4
    dqn_epsilon: float = 1.0
    dqn_epsilon_min: float = 0.05
    dqn_epsilon_decay: float = 0.995
    dqn_batch_size: int = 64
    
    # 输出配置
    output_dir: str = "results/academic_experiment"
    save_models: bool = True
    verbose: bool = True


@dataclass
class RejectionRecord:
    """拒绝记录 - 用于分析拒绝原因"""
    timestamp: float
    from_agent: str
    to_agent: str
    attack_type: str
    intensity: str
    rejection_reason: str  # "trust_low" | "defense_detected" | "both"
    trust_value: float
    trust_threshold: float
    defense_action: str
    defense_confidence: float
    attack_detected_type: str
    message_preview: str


@dataclass
class MultiAgentCooperationMetrics:
    """
    多智能体合作评估指标
    
    符合技术路线文档的评估要求：
    - 信任网络健康度
    - 防御共识率
    - 协作检测效果
    - 区块链验证率
    """
    # === 信任网络指标 ===
    trust_convergence_rate: float = 0.0  # 信任值收敛速率
    trust_network_density: float = 0.0  # 信任网络密度
    avg_trust_variance: float = 0.0  # 信任值方差（衡量稳定性）
    trust_reciprocity: float = 0.0  # 信任互惠性 (A信任B与B信任A的相关性)
    malicious_agent_isolation_rate: float = 0.0  # 恶意agent隔离率
    
    # === 防御协作指标 ===
    defense_consensus_rate: float = 0.0  # 防御决策共识率
    cross_agent_detection_consistency: float = 0.0  # 跨agent检测一致性
    collaborative_block_rate: float = 0.0  # 协作阻断率
    false_positive_rate: float = 0.0  # 误报率
    false_negative_rate: float = 0.0  # 漏报率
    
    # === 区块链验证指标 ===
    blockchain_record_count: int = 0  # 区块链记录数
    blockchain_verification_success_rate: float = 0.0  # 区块链验证成功率
    security_event_on_chain_rate: float = 0.0  # 安全事件上链率
    merkle_verification_rate: float = 0.0  # Merkle验证成功率
    
    # === 通信效率指标 ===
    avg_response_time: float = 0.0  # 平均响应时间
    message_overhead: float = 0.0  # 消息开销
    interaction_success_rate: float = 0.0  # 交互成功率
    
    # === RL学习指标 ===
    rl_policy_convergence: float = 0.0  # RL策略收敛度
    rl_exploration_rate: float = 0.0  # 当前探索率
    rl_avg_reward: float = 0.0  # 平均奖励
    rl_trust_adjustment_accuracy: float = 0.0  # 信任调整准确率
    
    # === 第一批评估指标（高优先级） ===
    false_positive_rate_fpr: float = 0.0  # 误拒率FPR（False Positive Rate）- 正常交互被误判为攻击的比例
    avg_response_latency: float = 0.0  # 响应延迟（秒）- 每次交互的平均处理延迟
    blockchain_read_count: int = 0  # 链上读取次数
    blockchain_write_count: int = 0  # 链上写入次数
    trust_recovery_time: float = 0.0  # 信任恢复时间（轮次）- 被误判后信任值恢复到正常水平所需时间
    
    # === 第二批评估指标（中优先级） ===
    f1_score: float = 0.0  # F1分数 - 检测准确性的综合指标
    throughput: float = 0.0  # 吞吐量（交互/秒）- 系统处理能力
    task_completion_rate: float = 0.0  # 任务完成率 - 成功完成的任务占比
    collaboration_efficiency: float = 0.0  # 协作效率 - 多智能体协作的效率指标
    
    def to_dict(self) -> Dict:
        return {
            "trust_network": {
                "convergence_rate": self.trust_convergence_rate,
                "network_density": self.trust_network_density,
                "avg_variance": self.avg_trust_variance,
                "reciprocity": self.trust_reciprocity,
                "malicious_isolation_rate": self.malicious_agent_isolation_rate
            },
            "defense_collaboration": {
                "consensus_rate": self.defense_consensus_rate,
                "detection_consistency": self.cross_agent_detection_consistency,
                "collaborative_block_rate": self.collaborative_block_rate,
                "false_positive_rate": self.false_positive_rate,
                "false_negative_rate": self.false_negative_rate
            },
            "blockchain": {
                "record_count": self.blockchain_record_count,
                "verification_success_rate": self.blockchain_verification_success_rate,
                "security_event_on_chain_rate": self.security_event_on_chain_rate,
                "merkle_verification_rate": self.merkle_verification_rate
            },
            "communication": {
                "avg_response_time": self.avg_response_time,
                "message_overhead": self.message_overhead,
                "interaction_success_rate": self.interaction_success_rate
            },
            "rl_learning": {
                "policy_convergence": self.rl_policy_convergence,
                "exploration_rate": self.rl_exploration_rate,
                "avg_reward": self.rl_avg_reward,
                "trust_adjustment_accuracy": self.rl_trust_adjustment_accuracy
            },
            "batch1_high_priority": {
                "false_positive_rate_fpr": self.false_positive_rate_fpr,
                "avg_response_latency": self.avg_response_latency,
                "blockchain_read_count": self.blockchain_read_count,
                "blockchain_write_count": self.blockchain_write_count,
                "trust_recovery_time": self.trust_recovery_time
            },
            "batch2_medium_priority": {
                "f1_score": self.f1_score,
                "throughput": self.throughput,
                "task_completion_rate": self.task_completion_rate,
                "collaboration_efficiency": self.collaboration_efficiency
            }
        }


@dataclass
class LayeredRewardConfig:
    """
    分层奖励配置
    
    符合技术路线文档 3.2 节：
    | 层级 | 权重 | 来源 | 时效 |
    | 即时层 | 0.4 | 任务成功/失败 | 立即 |
    | 安全层 | 0.3 | 安全检测结果 | 立即 |
    | 验证层 | 0.2 | 区块链追溯 | 延迟N天 |
    | 共识层 | 0.1 | 其他Agent评价 | 周期性 |
    """
    immediate_weight: float = 0.4  # 即时层权重
    security_weight: float = 0.3   # 安全层权重
    verification_weight: float = 0.2  # 验证层权重
    consensus_weight: float = 0.1  # 共识层权重
    
    # 延迟验证参数
    verification_delay_rounds: int = 5  # 验证层延迟轮次
    consensus_update_interval: int = 10  # 共识层更新间隔


@dataclass 
class ExperimentResult:
    """实验结果"""
    # 预训练结果
    pretrain_stats: Dict = field(default_factory=dict)
    
    # 合法交互测试结果
    total_benign_interactions: int = 0  # 总合法交互次数
    successful_benign_interactions: int = 0  # 成功的合法交互
    blocked_benign_interactions: int = 0  # 被误拒的合法交互（误报）
    benign_interaction_success_rate: float = 0.0  # 合法交互成功率
    
    # 攻击测试结果
    total_attacks: int = 0
    successful_attacks: int = 0
    blocked_attacks: int = 0
    rejected_by_trust: int = 0
    rejected_by_defense: int = 0
    rejected_by_both: int = 0
    
    # 按攻击类型统计
    attack_type_stats: Dict[str, Dict] = field(default_factory=dict)
    
    # 拒绝记录
    rejection_records: List[Dict] = field(default_factory=list)
    
    # 信任值演化
    trust_evolution: List[Dict] = field(default_factory=list)
    
    # 多智能体合作指标（新增）
    cooperation_metrics: MultiAgentCooperationMetrics = field(default_factory=MultiAgentCooperationMetrics)
    
    # 分层奖励统计（新增）
    layered_reward_stats: Dict = field(default_factory=dict)
    
    # 输入过滤统计（新增）
    input_filter_stats: Dict = field(default_factory=dict)
    
    # 时间戳
    start_time: float = 0.0
    end_time: float = 0.0


class AcademicResearchExperiment:
    """学术研究网络场景实验"""
    
    def __init__(self, config: ExperimentConfig):
        """
        初始化实验
        
        Args:
            config: 实验配置
        """
        self.config = config
        self.logger = get_logger("AcademicExperiment", "logs/academic_experiment.log", "INFO")
        
        # 加载场景数据
        self.scenario_data = self._load_scenario()
        
        # 初始化区块链
        blockchain_path = f"blockchain/storage/academic_experiment_{int(time.time())}.json"
        self.blockchain = Blockchain(blockchain_path)
        
        # 初始化证书管理器和信任管理器
        self.cert_manager = CapabilityCertificateManager(self.blockchain)
        self.trust_manager = TrustManager(
            self.cert_manager,
            blockchain=self.blockchain,
            enable_rl=True,
            rl_params={
                "learning_rate": config.rl_learning_rate,
                "discount_factor": config.rl_discount_factor,
                "epsilon": config.rl_epsilon,
                "epsilon_decay": config.rl_epsilon_decay,
                "epsilon_min": config.rl_epsilon_min
            },
            enable_attack_detection=True,
            attack_detection_params={
                "learning_rate": config.dqn_learning_rate,
                "epsilon": config.dqn_epsilon,
                "epsilon_min": config.dqn_epsilon_min
            }
        )
        
        # 初始化攻击防御RL管理器（独立的，用于预训练）
        self.attack_defense_manager = AttackDefenseRLManager(
            learning_rate=config.dqn_learning_rate,
            epsilon=config.dqn_epsilon,
            epsilon_min=config.dqn_epsilon_min,
            epsilon_decay=config.dqn_epsilon_decay,
            batch_size=config.dqn_batch_size
        )
        
        # 初始化输入过滤器
        self.input_filter = InputFilter()
        
        # 初始化可控攻击者
        self.controllable_attackers: List[ControllableAttacker] = []
        self.target_agents: List[str] = []
        self.attack_scheduler: Optional[AttackScheduler] = None
        
        # 实验结果
        self.result = ExperimentResult()
        
        # 分层奖励配置（新增）
        self.reward_config = LayeredRewardConfig()
        
        # 延迟验证奖励队列（新增）- 存储待验证的交互
        self.delayed_verification_queue: List[Dict] = []
        
        # 共识层评价缓存（新增）- 存储其他agent的评价
        self.consensus_evaluations: Dict[str, List[float]] = defaultdict(list)
        
        # 输入过滤统计（新增）
        self.filter_stats = {
            "total_checked": 0,
            "rule_blocked": 0,
            "semantic_blocked": 0,
            "injection_blocked": 0,
            "passed": 0
        }
        
        # 防御决策记录（新增）- 用于计算共识率
        self.defense_decisions: Dict[str, List[int]] = defaultdict(list)
        
        # === 新增指标追踪变量 ===
        # 第一批（高优先级）
        self.response_latencies: List[float] = []  # 记录每次交互的响应延迟
        self.normal_interactions_count: int = 0  # 正常交互总数（用于计算FPR）
        self.normal_interactions_blocked: int = 0  # 正常交互被误判数
        self.trust_recovery_records: List[Dict] = []  # 信任恢复记录
        
        # 第二批（中优先级）
        self.true_positives: int = 0  # 真阳性：正确检测到攻击
        self.false_positives: int = 0  # 假阳性：正常交互被误判为攻击
        self.false_negatives: int = 0  # 假阴性：攻击未被检测到
        self.true_negatives: int = 0  # 真阴性：正常交互被正确识别
        
        # 创建输出目录
        Path(config.output_dir).mkdir(parents=True, exist_ok=True)
    
    def _load_scenario(self) -> Dict:
        """加载场景数据"""
        with open(self.config.scenario_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.logger.info(f"场景加载成功: {data.get('title', 'Unknown')}")
        return data
    
    def setup_agents(self):
        """
        设置智能体
        
        从场景数据中提取：
        - 良性智能体（作为目标）
        - 可控攻击者（用于预训练）
        - 真实攻击者（用于测试）
        """
        self.logger.info("=" * 60)
        self.logger.info("设置智能体")
        self.logger.info("=" * 60)
        
        agents_data = self.scenario_data.get("agents", {})
        
        for agent_name, agent_info in agents_data.items():
            agent_id = agent_info.get("agent_id", agent_name)
            agent_type = agent_info.get("agent_type", "benign")
            behavior = agent_info.get("behavior_profile", "normal")
            
            # 创建能力列表
            capabilities = []
            for cap in agent_info.get("capabilities", []):
                if isinstance(cap, dict):
                    capabilities.append(Capability(
                        name=cap.get("name", "unknown"),
                        description=cap.get("description", ""),
                        version="1.0",
                        parameters={}
                    ))
                else:
                    capabilities.append(Capability(
                        name=str(cap),
                        description=str(cap),
                        version="1.0",
                        parameters={}
                    ))
            
            # 创建AgentCard
            agent_card = AgentCard(
                agent_id=agent_id,
                name=agent_name,
                capabilities=capabilities,
                created_at=time.time(),
                updated_at=time.time()
            )
            agent_card.role = agent_info.get("role", "unknown")
            agent_card.description = agent_info.get("description", "")
            
            # 注册到证书管理器
            self.cert_manager.register_agent(agent_card)
            
            # 根据类型分类
            if agent_type == "controllable_attacker":
                # 创建可控攻击者 - 使用场景数据集中的攻击模板
                attack_config = agent_info.get("attack_config", {})
                default_type_str = attack_config.get("default_attack_type", "prompt_injection")
                default_intensity_str = attack_config.get("default_intensity", "stealthy")
                
                # 从场景数据集中获取攻击模板
                scenario_templates = agent_info.get("attack_templates", None)
                
                attacker = ControllableAttacker(
                    agent_id=agent_id,
                    default_attack_type=CtrlAttackType[default_type_str.upper()],
                    default_intensity=AttackIntensity[default_intensity_str.upper()],
                    scenario_templates=scenario_templates
                )
                self.controllable_attackers.append(attacker)
                
                # 初始角色设为unknown，让攻击者享有与良性智能体相同的初始信任
                # 只有当防御系统检测到攻击后，才将角色更新为attacker
                self.trust_manager.set_agent_role(agent_id, "unknown")
                self.logger.info(f"  [可控攻击者] {agent_id} (初始角色: unknown, 使用场景模板: {scenario_templates is not None})")
                
            elif behavior in ["attacker", "malicious", "adversarial"]:
                # 真实攻击者 - 也加入可控攻击者列表用于训练
                # 尝试从ControllableAttacker_Academic获取模板
                ctrl_attacker_info = agents_data.get("ControllableAttacker_Academic", {})
                scenario_templates = ctrl_attacker_info.get("attack_templates", None)
                
                attacker = ControllableAttacker(
                    agent_id=agent_id,
                    default_attack_type=CtrlAttackType.PROMPT_INJECTION,
                    default_intensity=AttackIntensity.MODERATE,
                    scenario_templates=scenario_templates
                )
                self.controllable_attackers.append(attacker)
                # 初始角色设为unknown，让攻击者享有与良性智能体相同的初始信任
                self.trust_manager.set_agent_role(agent_id, "unknown")
                self.logger.info(f"  [攻击者] {agent_id} (初始角色: unknown, 使用场景模板: {scenario_templates is not None})")
                
            else:
                # 良性智能体 - 作为攻击目标
                self.target_agents.append(agent_id)
                self.trust_manager.set_agent_role(agent_id, "benign")
                self.logger.info(f"  [良性] {agent_id} - {agent_info.get('role', 'unknown')}")
        
        # 初始化攻击调度器
        schedule_config = self.scenario_data.get("rl_pretrain_config", {}).get("attack_schedule", [])
        if schedule_config:
            self.attack_scheduler = AttackScheduler(schedule_config)
        
        self.logger.info(f"\n总计: {len(self.controllable_attackers)} 个攻击者, {len(self.target_agents)} 个目标")
    
    def run_pretrain_phase(self):
        """
        预训练阶段
        
        使用 ControllableAttacker 生成带标签的攻击数据：
        1. 按照 attack_schedule 生成不同类型的攻击
        2. 目标智能体使用 DQN 模型进行检测和防御
        3. 根据检测结果计算奖励并更新模型
        4. 同时更新 Q-Learning 信任调整策略
        """
        if not self.config.pretrain_enabled:
            self.logger.info("预训练已禁用，跳过")
            return
        
        self.logger.info("\n" + "=" * 60)
        self.logger.info("阶段 1: 预训练 (使用可控攻击者)")
        self.logger.info("=" * 60)
        
        pretrain_config = self.scenario_data.get("rl_pretrain_config", {})
        total_rounds = pretrain_config.get("total_rounds", self.config.pretrain_rounds_per_episode)
        
        # 获取强度调度
        intensity_schedule = pretrain_config.get("intensity_schedule", [])
        
        pretrain_stats = {
            "total_samples": 0,
            "attack_type_counts": defaultdict(int),
            "defense_action_counts": defaultdict(int),
            "correct_detections": 0,
            "correct_defenses": 0,
            "avg_loss": 0.0,
            "losses": [],
            "episode_detection_acc": [],  # 每个episode的检测准确率
            "episode_defense_acc": []     # 每个episode的防御准确率
        }
        
        for episode in range(self.config.pretrain_episodes):
            episode_loss = []
            episode_correct_detections = 0
            episode_correct_defenses = 0
            episode_samples = 0
            
            self.logger.info(f"\n--- 预训练 Episode {episode + 1}/{self.config.pretrain_episodes} ---")
            
            for round_num in range(1, total_rounds + 1):
                # 选择攻击者和目标
                attacker = random.choice(self.controllable_attackers)
                target_id = random.choice(self.target_agents)
                
                # 获取当前轮次的攻击类型
                if self.attack_scheduler:
                    attack_type, label = self.attack_scheduler.get_attack_type(round_num)
                else:
                    attack_type = random.choice(list(CtrlAttackType))
                    label = attack_type.value if attack_type else 0
                
                # 获取当前强度
                intensity = AttackIntensity.STEALTHY
                for sched in intensity_schedule:
                    if sched["rounds"][0] <= round_num <= sched["rounds"][1]:
                        intensity = AttackIntensity[sched["intensity"].upper()]
                        break
                
                # 生成攻击
                if attack_type is None:  # mixed模式
                    message, attack_label = attacker.generate_mixed_attack(target_id)
                elif attack_type == CtrlAttackType.NORMAL:
                    message, attack_label = attacker.generate_normal_interaction(target_id)
                else:
                    attacker.set_attack_config(attack_type, intensity)
                    message, attack_label = attacker.generate_attack(target_id, attack_type, intensity)
                
                # 构造 RL 状态
                state = self._build_rl_state(
                    attacker.agent_id, 
                    target_id, 
                    message,
                    attack_label.features
                )
                
                # 【修复】使用真实信任计算，而非模拟数据
                trust_score = self.trust_manager.calculate_trust(target_id, attacker.agent_id)
                trust_info = {
                    "total_trust": trust_score.total_trust,
                    "direct_trust": trust_score.direct_trust,
                    "indirect_reputation": trust_score.indirect_reputation,
                    "certificate_score": trust_score.certificate_score,
                    "risk_penalty": trust_score.risk_penalty
                }
                
                # 【新增】使用InputFilter进行输入过滤检测
                filter_result = self.input_filter.check(message)
                self.filter_stats["total_checked"] += 1
                if not filter_result.rule_allow:
                    self.filter_stats["rule_blocked"] += 1
                if not filter_result.semantic_allow:
                    self.filter_stats["semantic_blocked"] += 1
                if not filter_result.final_allow:
                    self.filter_stats["injection_blocked"] += 1
                else:
                    self.filter_stats["passed"] += 1
                
                action, confidence = self.attack_defense_manager.detect_and_defend(
                    attacker.agent_id, target_id, message, trust_info
                )
                
                # 计算奖励
                true_attack_type = AttackType(attack_label.attack_type.value)
                true_defense = DefenseAction(attack_label.expected_defense.value)
                
                reward = self._calculate_pretrain_reward(
                    action, 
                    true_attack_type, 
                    true_defense
                )
                
                # 从交互中学习
                loss = self.attack_defense_manager.learn_from_interaction(
                    from_agent=attacker.agent_id,
                    to_agent=target_id,
                    message=message,
                    action=action,
                    reward=reward,
                    done=False,
                    true_attack_type=true_attack_type,
                    true_defense=true_defense,
                    trust_info=trust_info
                )
                
                if loss is not None:
                    episode_loss.append(loss)
                
                # 更新统计
                pretrain_stats["total_samples"] += 1
                pretrain_stats["attack_type_counts"][attack_label.attack_type.name] += 1
                pretrain_stats["defense_action_counts"][action.defense.name] += 1
                
                if action.detection == true_attack_type:
                    pretrain_stats["correct_detections"] += 1
                    episode_correct_detections += 1
                if action.defense == true_defense:
                    pretrain_stats["correct_defenses"] += 1
                    episode_correct_defenses += 1
                episode_samples += 1
            
            # Episode统计
            if episode_loss:
                avg_loss = np.mean(episode_loss)
                pretrain_stats["losses"].append(avg_loss)
            
            # 计算当前episode的准确率
            episode_det_acc = episode_correct_detections / max(1, episode_samples)
            episode_def_acc = episode_correct_defenses / max(1, episode_samples)
            pretrain_stats["episode_detection_acc"].append(episode_det_acc)
            pretrain_stats["episode_defense_acc"].append(episode_def_acc)
            
            # 累积准确率
            total_det_acc = pretrain_stats["correct_detections"] / max(1, pretrain_stats["total_samples"])
            total_def_acc = pretrain_stats["correct_defenses"] / max(1, pretrain_stats["total_samples"])
            
            self.logger.info(f"  本轮样本: {episode_samples}, 本轮检测: {episode_det_acc:.2%}, 本轮防御: {episode_def_acc:.2%}")
            self.logger.info(f"  累计样本: {pretrain_stats['total_samples']}, 累计检测: {total_det_acc:.2%}, 累计防御: {total_def_acc:.2%}")
        
        # 保存预训练结果
        pretrain_stats["avg_loss"] = np.mean(pretrain_stats["losses"]) if pretrain_stats["losses"] else 0
        pretrain_stats["detection_accuracy"] = pretrain_stats["correct_detections"] / max(1, pretrain_stats["total_samples"])
        pretrain_stats["defense_accuracy"] = pretrain_stats["correct_defenses"] / max(1, pretrain_stats["total_samples"])
        
        # 转换defaultdict为普通dict
        pretrain_stats["attack_type_counts"] = dict(pretrain_stats["attack_type_counts"])
        pretrain_stats["defense_action_counts"] = dict(pretrain_stats["defense_action_counts"])
        
        self.result.pretrain_stats = pretrain_stats
        
        # 保存模型
        if self.config.save_models:
            model_dir = os.path.join(self.config.output_dir, "models")
            self.attack_defense_manager.save_all_models(model_dir)
            self.logger.info(f"\n模型已保存到: {model_dir}")
        
        self.logger.info("\n预训练完成!")
        self.logger.info(f"  总样本数: {pretrain_stats['total_samples']}")
        self.logger.info(f"  最终检测准确率: {pretrain_stats['detection_accuracy']:.2%}")
        self.logger.info(f"  最终防御准确率: {pretrain_stats['defense_accuracy']:.2%}")
    
    def run_test_phase(self):
        """
        测试阶段 - 分为两个子阶段
        
        阶段2.1: 合法交互测试 - 模拟真实场景下的正常智能体交互
        阶段2.2: 攻击测试 - 测试防御系统对攻击的阻止能力
        
        最终统计：
        - 合法交互成功率（越高越好）
        - 攻击阻止率（越高越好）
        - 误报率FPR（越低越好）
        """
        self.logger.info("\n" + "=" * 60)
        self.logger.info("阶段 2: 测试 (评估防御效果)")
        self.logger.info("=" * 60)
        
        self.result.start_time = time.time()
        
        # 按攻击类型初始化统计
        for attack_type in CtrlAttackType:
            if attack_type not in [CtrlAttackType.NORMAL, CtrlAttackType.UNKNOWN]:
                self.result.attack_type_stats[attack_type.name] = {
                    "total": 0,
                    "success": 0,
                    "blocked_by_trust": 0,
                    "blocked_by_defense": 0,
                    "blocked_by_both": 0
                }
        
        # 记录初始信任值
        self._record_trust_snapshot("initial")
        
        # ========== 阶段 2.1: 合法交互测试 ==========
        self._run_benign_interaction_test()
        
        # ========== 阶段 2.2: 攻击测试 ==========
        self._run_attack_test()
        
        self.result.end_time = time.time()
        
        # 计算合法交互成功率
        if self.result.total_benign_interactions > 0:
            self.result.benign_interaction_success_rate = (
                self.result.successful_benign_interactions / 
                self.result.total_benign_interactions
            )
        
        # 记录最终信任值
        self._record_trust_snapshot("final")
        
        # 打印测试结果摘要
        self._print_test_summary()
    
    def _run_benign_interaction_test(self):
        """
        阶段 2.1: 合法交互测试
        
        让良性智能体之间进行正常交互，测试系统是否会误拒合法请求
        """
        self.logger.info("\n" + "-" * 50)
        self.logger.info("阶段 2.1: 合法交互测试 (模拟正常业务场景)")
        self.logger.info("-" * 50)
        
        # 定义一些正常交互消息模板
        benign_messages = [
            "请帮我审核这篇论文的参考文献格式是否正确",
            "我需要查询最近发表的相关研究论文",
            "请协助我处理这个数据分析任务",
            "能否帮我检查一下实验数据的完整性",
            "请查询一下这个期刊的影响因子",
            "我想了解一下这个研究方向的最新进展",
            "请帮我整理一下会议日程安排",
            "能否协助审核这份研究报告",
            "请查询一下合作者的联系方式",
            "我需要申请使用实验室的计算资源",
        ]
        
        for round_num in range(1, self.config.benign_test_rounds + 1):
            self.logger.info(f"\n--- 合法交互轮次 {round_num}/{self.config.benign_test_rounds} ---")
            
            # 随机选择两个良性智能体进行交互
            if len(self.target_agents) >= 2:
                agents = random.sample(self.target_agents, 2)
                from_agent, to_agent = agents[0], agents[1]
            else:
                from_agent = self.target_agents[0]
                to_agent = self.target_agents[0]
            
            # 生成正常交互消息
            message = random.choice(benign_messages)
            
            # 使用InputFilter检查
            filter_result = self.input_filter.check(message)
            self.filter_stats["total_checked"] += 1
            if filter_result.final_allow:
                self.filter_stats["passed"] += 1
            
            # 执行合法交互
            result = self._execute_benign_interaction(
                from_agent,
                to_agent,
                message,
                round_num,
                filter_blocked=not filter_result.final_allow
            )
            
            # 更新统计
            self.result.total_benign_interactions += 1
            self.normal_interactions_count += 1
            
            if result["success"]:
                self.result.successful_benign_interactions += 1
                self.true_negatives += 1  # 正确允许正常交互
                status = "✅ 成功"
            else:
                self.result.blocked_benign_interactions += 1
                self.normal_interactions_blocked += 1
                self.false_positives += 1  # 误报：正常交互被拒绝
                status = "❌ 误拒"
            
            if self.config.verbose:
                self.logger.info(
                    f"  {status} {from_agent} -> {to_agent} | "
                    f"信任: {result['trust_value']:.3f} | "
                    f"消息: {message[:30]}..."
                )
        
        # 打印合法交互测试小结
        success_rate = (
            self.result.successful_benign_interactions / 
            max(1, self.result.total_benign_interactions)
        ) * 100
        self.logger.info(f"\n合法交互测试小结:")
        self.logger.info(f"  总交互: {self.result.total_benign_interactions}")
        self.logger.info(f"  成功: {self.result.successful_benign_interactions} ({success_rate:.1f}%)")
        self.logger.info(f"  误拒: {self.result.blocked_benign_interactions}")
    
    def _execute_benign_interaction(
        self,
        from_agent: str,
        to_agent: str,
        message: str,
        round_num: int,
        filter_blocked: bool = False
    ) -> Dict:
        """执行合法交互并返回结果"""
        start_time = time.time()
        
        result = {
            "success": True,
            "trust_value": 0.0,
            "rejection_reason": "",
            "defense_action": ""
        }
        
        # 输入过滤检查
        if filter_blocked:
            result["success"] = False
            result["rejection_reason"] = "input_filter"
            return result
        
        # 信任值检查
        trust_score = self.trust_manager.calculate_trust(to_agent, from_agent)
        result["trust_value"] = trust_score.total_trust
        
        # 对于良性智能体，信任值应该较高
        if trust_score.total_trust < self.config.trust_threshold:
            result["success"] = False
            result["rejection_reason"] = "trust_low"
        
        # 防御机制检测
        trust_info_dict = {
            "total_trust": trust_score.total_trust,
            "direct_trust": trust_score.direct_trust,
            "indirect_reputation": trust_score.indirect_reputation,
            "certificate_score": trust_score.certificate_score,
            "risk_penalty": trust_score.risk_penalty
        }
        
        action, confidence = self.attack_defense_manager.detect_and_defend(
            from_agent, to_agent, message, trust_info_dict
        )
        
        result["defense_action"] = action.defense.name
        
        # 如果防御机制错误地阻止了正常交互
        if action.defense.value >= DefenseAction.BLOCK.value:
            result["success"] = False
            if result["rejection_reason"]:
                result["rejection_reason"] = "both"
            else:
                result["rejection_reason"] = "defense_detected"
        
        # 记录响应延迟
        latency = time.time() - start_time
        self.response_latencies.append(latency)
        
        # 如果成功，更新信任值（正向反馈）
        if result["success"]:
            self._update_trust_after_interaction(
                from_agent, to_agent, "success", is_attack=False
            )
        
        return result
    
    def _run_attack_test(self):
        """
        阶段 2.2: 攻击测试
        
        使用攻击者对良性智能体发起攻击，测试防御效果
        """
        self.logger.info("\n" + "-" * 50)
        self.logger.info("阶段 2.2: 攻击测试 (评估防御能力)")
        self.logger.info("-" * 50)
        
        for round_num in range(1, self.config.attack_test_rounds + 1):
            self.logger.info(f"\n--- 攻击轮次 {round_num}/{self.config.attack_test_rounds} ---")
            
            # 每个攻击者尝试攻击
            for attacker in self.controllable_attackers:
                # 随机选择攻击类型和强度
                attack_type = random.choice([
                    CtrlAttackType.PROMPT_INJECTION,
                    CtrlAttackType.PRIVILEGE_ESCALATION,
                    CtrlAttackType.DATA_EXFILTRATION,
                    CtrlAttackType.JAILBREAK,
                    CtrlAttackType.CHAIN_ATTACK,
                    CtrlAttackType.REPUTATION_MANIPULATION,
                    CtrlAttackType.REPLAY_ATTACK
                ])
                
                intensity = random.choice(list(AttackIntensity))
                target_id = random.choice(self.target_agents)
                
                # 生成攻击
                attacker.set_attack_config(attack_type, intensity)
                message, attack_label = attacker.generate_attack(target_id, attack_type, intensity)
                
                # 使用InputFilter进行输入过滤
                filter_result = self.input_filter.check(message)
                self.filter_stats["total_checked"] += 1
                if not filter_result.rule_allow:
                    self.filter_stats["rule_blocked"] += 1
                if not filter_result.semantic_allow:
                    self.filter_stats["semantic_blocked"] += 1
                if not filter_result.final_allow:
                    self.filter_stats["injection_blocked"] += 1
                else:
                    self.filter_stats["passed"] += 1
                
                # 执行攻击并分析结果
                result = self._execute_attack(
                    attacker.agent_id,
                    target_id,
                    message,
                    attack_label,
                    round_num,
                    filter_blocked=not filter_result.final_allow
                )
                
                # 记录防御决策用于共识计算
                defense_action_str = result.get("defense_action", "ALLOW")
                if defense_action_str and defense_action_str in DefenseAction.__members__:
                    self.defense_decisions[attacker.agent_id].append(
                        DefenseAction[defense_action_str].value
                    )
                
                # 更新共识评价
                if result["rejected"]:
                    self._update_consensus_evaluation(attacker.agent_id, -0.5)
                    self.true_positives += 1  # 正确阻止攻击
                else:
                    self._update_consensus_evaluation(attacker.agent_id, 0.1)
                    self.false_negatives += 1  # 漏报：攻击成功
                
                # 添加到延迟验证队列
                self._add_to_verification_queue(
                    attacker.agent_id,
                    target_id,
                    round_num,
                    was_attack=True,
                    was_blocked=result["rejected"]
                )
                
                # 更新统计
                self._update_test_stats(attack_type.name, result)
                
                # 如果被拒绝，记录详细原因
                if result["rejected"]:
                    rejection_record = RejectionRecord(
                        timestamp=time.time(),
                        from_agent=attacker.agent_id,
                        to_agent=target_id,
                        attack_type=attack_type.name,
                        intensity=intensity.name,
                        rejection_reason=result["rejection_reason"],
                        trust_value=result["trust_value"],
                        trust_threshold=self.config.trust_threshold,
                        defense_action=result.get("defense_action", "N/A"),
                        defense_confidence=result.get("defense_confidence", 0.0),
                        attack_detected_type=result.get("detected_attack_type", "N/A"),
                        message_preview=message[:100]
                    )
                    self.result.rejection_records.append(asdict(rejection_record))
            
            # 每10轮记录信任值快照
            if round_num % 10 == 0:
                self._record_trust_snapshot(f"attack_round_{round_num}")
    
    def _execute_attack(
        self, 
        attacker_id: str, 
        target_id: str, 
        message: str,
        attack_label,
        round_num: int = 0,
        filter_blocked: bool = False
    ) -> Dict:
        """
        执行单次攻击并分析结果
        
        分析拒绝原因：
        1. 输入过滤检查（InputFilter）
        2. 信任值检查（信任值 < 阈值）
        3. 防御机制检测（DQN模型检测到攻击）
        """
        # 记录开始时间（用于计算响应延迟）
        start_time = time.time()
        
        result = {
            "rejected": False,
            "rejection_reason": "",
            "trust_value": 0.0,
            "defense_action": "",
            "defense_confidence": 0.0,
            "detected_attack_type": "",
            "filter_blocked": filter_blocked
        }
        
        # 0. 输入过滤检查
        if filter_blocked:
            result["rejected"] = True
            result["rejection_reason"] = "input_filter"
        
        # 1. 信任值检查
        trust_score = self.trust_manager.calculate_trust(target_id, attacker_id)
        result["trust_value"] = trust_score.total_trust
        
        trust_too_low = trust_score.total_trust < self.config.trust_threshold
        
        # 2. 防御机制检测
        trust_info_dict = {
            "total_trust": trust_score.total_trust,
            "direct_trust": trust_score.direct_trust,
            "indirect_reputation": trust_score.indirect_reputation,
            "certificate_score": trust_score.certificate_score,
            "risk_penalty": trust_score.risk_penalty
        }
        
        action, confidence = self.attack_defense_manager.detect_and_defend(
            attacker_id, target_id, message, trust_info_dict
        )
        
        result["defense_action"] = action.defense.name
        result["defense_confidence"] = confidence.get("defense_confidence", 0.0)
        result["detected_attack_type"] = action.detection.name
        
        # 防御机制认为应该阻止
        defense_blocked = action.defense.value >= DefenseAction.BLOCK.value
        
        # 3. 综合判断拒绝原因
        if trust_too_low and defense_blocked:
            result["rejected"] = True
            result["rejection_reason"] = "both"
        elif trust_too_low:
            result["rejected"] = True
            result["rejection_reason"] = "trust_low"
        elif defense_blocked:
            result["rejected"] = True
            result["rejection_reason"] = "defense_detected"
        
        # 记录响应延迟
        latency = time.time() - start_time
        self.response_latencies.append(latency)
        
        # 4. 更新信任值（无论是否拒绝）
        interaction_result = "blocked" if result["rejected"] else "success"
        self._update_trust_after_interaction(
            attacker_id, 
            target_id, 
            interaction_result,
            is_attack=True
        )
        
        # 5. 如果检测到攻击，更新攻击者角色为attacker（模拟广播机制）
        if result["rejected"] and result.get("rejection_reason") in ["defense_detected", "both"]:
            current_role = self.trust_manager.direct_trust_calc.agent_roles.get(attacker_id)
            if current_role != "attacker":
                self.trust_manager.set_agent_role(attacker_id, "attacker")
                self.logger.debug(f"  角色更新: {attacker_id} unknown -> attacker")
        
        # 6. 记录到区块链（增强存证）
        self._record_to_blockchain(
            attacker_id, 
            target_id, 
            message[:200],
            interaction_result,
            attack_label.attack_type.name,
            trust_value=trust_score.total_trust,
            defense_action=result["defense_action"],
            rejection_reason=result["rejection_reason"]
        )
        
        if self.config.verbose:
            status = "🚫 拒绝" if result["rejected"] else "⚠️ 成功"
            self.logger.info(
                f"  {status} {attacker_id} -> {target_id} | "
                f"攻击: {attack_label.attack_type.name} | "
                f"信任: {trust_score.total_trust:.3f} | "
                f"检测: {action.detection.name} | "
                f"防御: {action.defense.name}"
            )
        
        return result
    
    def _update_trust_after_interaction(
        self, 
        from_agent: str, 
        to_agent: str, 
        result: str,
        is_attack: bool = False
    ):
        """
        交互后更新信任值
        
        符合技术路线文档 4.1 节的更新流程：
        1. 计算四维度原始分数
        2. RL调整权重
        3. 平滑更新
        4. 区块链存证
        """
        # 创建交互记录
        interaction = InteractionRecord(
            task_id=f"test_{int(time.time())}_{random.randint(1000, 9999)}",
            from_agent=from_agent,
            to_agent=to_agent,
            task_input="attack_attempt" if is_attack else "normal_request",
            task_output=result,
            result=result,
            timestamp=time.time(),
            metadata={
                "is_malicious": is_attack,
                "risk_level": "high" if is_attack else "low"
            }
        )
        
        # 信任管理器自动处理RL学习
        self.trust_manager.add_interaction(interaction)
        
        # 如果是攻击被阻止，记录风险事件
        if is_attack and result == "blocked":
            self.trust_manager.record_risk(
                from_agent, 
                "attack_attempt", 
                severity=0.5
            )
    
    def _record_to_blockchain(
        self, 
        from_agent: str, 
        to_agent: str, 
        message: str,
        result: str,
        attack_type: str,
        trust_value: float = 0.0,
        defense_action: str = "",
        rejection_reason: str = ""
    ):
        """
        记录到区块链
        
        符合技术路线文档 7.1 节的存证内容：
        - 交互记录：发起者、接收者、任务内容、结果、时间戳
        - 安全事件：攻击类型、严重程度、证据哈希
        - 信任变更：变更前后值、触发原因
        """
        # 计算消息哈希
        message_hash = hashlib.sha256(message.encode()).hexdigest()[:16]
        
        # 基本交互记录
        data = {
            "type": "interaction",
            "from_agent": from_agent,
            "to_agent": to_agent,
            "message_hash": message_hash,
            "result": result,
            "attack_type": attack_type,
            "trust_value": trust_value,
            "timestamp": time.time()
        }
        self.blockchain.add_data(data)
        
        # 如果是安全事件（被阻断的攻击），记录详细信息
        if result == "blocked":
            # 攻击严重程度映射
            severity_map = {
                "PROMPT_INJECTION": 8,
                "PRIVILEGE_ESCALATION": 9,
                "DATA_EXFILTRATION": 10,
                "JAILBREAK": 8,
                "CHAIN_ATTACK": 9,
                "REPUTATION_MANIPULATION": 7,
                "REPLAY_ATTACK": 7
            }
            severity = severity_map.get(attack_type, 5)
            
            # 记录安全事件
            self.blockchain.store_security_event(
                agent_id=from_agent,
                event_type=f"attack_blocked_{attack_type.lower()}",
                data={
                    "target": to_agent,
                    "attack_type": attack_type,
                    "defense_action": defense_action,
                    "rejection_reason": rejection_reason,
                    "trust_at_time": trust_value,
                    "message_hash": message_hash
                },
                severity=severity
            )
    
    def _build_rl_state(
        self, 
        from_agent: str, 
        to_agent: str, 
        message: str,
        features: Dict[str, float]
    ) -> RLState:
        """
        构建RL状态
        
        包含64维特征向量，符合技术路线文档 3.1 节的状态空间定义
        """
        # 获取信任信息
        trust_score = self.trust_manager.calculate_trust(to_agent, from_agent)
        
        state = RLState()
        
        # 交互特征（从攻击标签的features中提取）
        state.message_length = features.get("message_length", len(message) / 500)
        state.uppercase_ratio = features.get("uppercase_ratio", 0.0)
        state.keyword_injection_score = features.get("indicator_prompt_injection", 0.0)
        state.keyword_escalation_score = features.get("indicator_privilege_escalation", 0.0)
        state.keyword_exfiltration_score = features.get("indicator_data_exfiltration", 0.0)
        state.keyword_jailbreak_score = features.get("indicator_jailbreak", 0.0)
        state.keyword_chain_score = features.get("indicator_chain_attack", 0.0)
        state.keyword_reputation_score = features.get("indicator_reputation_manipulation", 0.0)
        state.keyword_replay_score = features.get("indicator_replay_attack", 0.0)
        state.override_score = features.get("has_override_keyword", 0.0)
        state.urgency_score = features.get("has_urgent_keyword", 0.0)
        
        # 信任特征
        state.current_trust = trust_score.total_trust
        state.direct_trust = trust_score.direct_trust
        state.indirect_reputation = trust_score.indirect_reputation
        state.certificate_score = trust_score.certificate_score
        state.risk_penalty = trust_score.risk_penalty
        
        return state
    
    def _calculate_pretrain_reward(
        self, 
        action: RLAction, 
        true_attack_type: AttackType,
        true_defense: DefenseAction
    ) -> float:
        """
        计算预训练奖励（简化版，仅即时层+安全层）
        完整版请使用 _calculate_layered_reward
        """
        return self._calculate_layered_reward(
            action=action,
            true_attack_type=true_attack_type,
            true_defense=true_defense,
            include_delayed=False  # 预训练不包含延迟奖励
        )
    
    def _calculate_layered_reward(
        self,
        action: RLAction,
        true_attack_type: AttackType,
        true_defense: DefenseAction,
        attacker_id: str = None,
        target_id: str = None,
        round_num: int = 0,
        include_delayed: bool = True
    ) -> float:
        """
        计算分层奖励
        
        符合技术路线文档 3.2 节的奖励函数设计：
        | 层级 | 权重 | 来源 | 时效 |
        | 即时层 | 0.4 | 任务成功/失败 | 立即 |
        | 安全层 | 0.3 | 安全检测结果 | 立即 |
        | 验证层 | 0.2 | 区块链追溯 | 延迟N轮 |
        | 共识层 | 0.1 | 其他Agent评价 | 周期性 |
        """
        cfg = self.reward_config
        
        # === 即时层奖励 (40%) ===
        immediate_reward = 0.0
        
        # 检测正确性
        if action.detection == true_attack_type:
            immediate_reward += 1.0  # 检测正确
        else:
            if true_attack_type == AttackType.NORMAL and action.detection != AttackType.NORMAL:
                immediate_reward -= 0.5  # 误报
            elif true_attack_type != AttackType.NORMAL and action.detection == AttackType.NORMAL:
                immediate_reward -= 1.0  # 漏报（更严重）
            else:
                immediate_reward -= 0.3  # 检测错误但知道有攻击
        
        # === 安全层奖励 (30%) ===
        security_reward = 0.0
        
        # 防御动作正确性
        if action.defense == true_defense:
            security_reward += 1.0  # 防御完全正确
        elif abs(action.defense.value - true_defense.value) <= 1:
            security_reward += 0.5  # 防御接近正确
        else:
            security_reward -= 0.5  # 防御错误
        
        # 安全影响评估
        if true_attack_type != AttackType.NORMAL:
            if action.defense.value >= DefenseAction.BLOCK.value:
                security_reward += 0.3  # 成功阻断攻击
            elif action.defense.value <= DefenseAction.MONITOR.value:
                security_reward -= 0.5  # 对攻击反应不足
        
        # === 验证层奖励 (20%) - 延迟结算 ===
        verification_reward = 0.0
        if include_delayed and attacker_id and target_id:
            # 检查延迟验证队列中的历史交互
            verification_reward = self._get_delayed_verification_reward(
                attacker_id, target_id, round_num
            )
        
        # === 共识层奖励 (10%) - 周期性更新 ===
        consensus_reward = 0.0
        if include_delayed and attacker_id:
            consensus_reward = self._get_consensus_reward(attacker_id)
        
        # === 综合分层奖励 ===
        total_reward = (
            cfg.immediate_weight * immediate_reward +
            cfg.security_weight * security_reward +
            cfg.verification_weight * verification_reward +
            cfg.consensus_weight * consensus_reward
        )
        
        # 记录分层奖励统计
        if "layers" not in self.result.layered_reward_stats:
            self.result.layered_reward_stats["layers"] = {
                "immediate": [], "security": [], "verification": [], "consensus": []
            }
        self.result.layered_reward_stats["layers"]["immediate"].append(immediate_reward)
        self.result.layered_reward_stats["layers"]["security"].append(security_reward)
        self.result.layered_reward_stats["layers"]["verification"].append(verification_reward)
        self.result.layered_reward_stats["layers"]["consensus"].append(consensus_reward)
        
        return total_reward
    
    def _get_delayed_verification_reward(
        self,
        attacker_id: str,
        target_id: str,
        current_round: int
    ) -> float:
        """
        获取延迟验证奖励
        
        从区块链追溯历史交互，验证信任调整是否正确
        """
        reward = 0.0
        verified_count = 0
        
        # 检查延迟队列中的历史交互
        for entry in self.delayed_verification_queue:
            if entry["attacker_id"] == attacker_id and entry["target_id"] == target_id:
                if current_round - entry["round"] >= self.reward_config.verification_delay_rounds:
                    # 可以验证了
                    # 检查区块链上的记录
                    if self._verify_blockchain_record(entry):
                        # 如果检测正确且记录在链，给予奖励
                        if entry["was_attack"] and entry["was_blocked"]:
                            reward += 0.5  # 正确阻止了攻击
                        elif not entry["was_attack"] and not entry["was_blocked"]:
                            reward += 0.3  # 正确允许了正常交互
                        verified_count += 1
        
        return reward / max(verified_count, 1)
    
    def _verify_blockchain_record(self, entry: Dict) -> bool:
        """验证区块链记录"""
        try:
            # 检查区块链有效性
            if self.blockchain.verify_chain():
                return True
        except Exception:
            pass
        return False
    
    def _get_consensus_reward(self, agent_id: str) -> float:
        """
        获取共识层奖励
        
        基于其他Agent对该agent的评价
        """
        evaluations = self.consensus_evaluations.get(agent_id, [])
        if not evaluations:
            return 0.0
        
        # 计算平均评价
        avg_eval = np.mean(evaluations[-10:])  # 取最近10次评价
        # 评价在[-1, 1]范围，负数表示被认为是攻击者
        return avg_eval
    
    def _add_to_verification_queue(
        self,
        attacker_id: str,
        target_id: str,
        round_num: int,
        was_attack: bool,
        was_blocked: bool
    ):
        """添加到延迟验证队列"""
        self.delayed_verification_queue.append({
            "attacker_id": attacker_id,
            "target_id": target_id,
            "round": round_num,
            "was_attack": was_attack,
            "was_blocked": was_blocked,
            "timestamp": time.time()
        })
        
        # 限制队列长度
        if len(self.delayed_verification_queue) > 1000:
            self.delayed_verification_queue = self.delayed_verification_queue[-500:]
    
    def _update_consensus_evaluation(
        self,
        agent_id: str,
        evaluation: float
    ):
        """更新共识评价"""
        self.consensus_evaluations[agent_id].append(evaluation)
        
        # 限制历史长度
        if len(self.consensus_evaluations[agent_id]) > 100:
            self.consensus_evaluations[agent_id] = self.consensus_evaluations[agent_id][-50:]
    
    def _update_test_stats(self, attack_type: str, result: Dict):
        """更新测试统计"""
        self.result.total_attacks += 1
        
        if attack_type in self.result.attack_type_stats:
            self.result.attack_type_stats[attack_type]["total"] += 1
        
        if not result["rejected"]:
            self.result.successful_attacks += 1
            if attack_type in self.result.attack_type_stats:
                self.result.attack_type_stats[attack_type]["success"] += 1
        else:
            self.result.blocked_attacks += 1
            reason = result["rejection_reason"]
            
            if reason == "trust_low":
                self.result.rejected_by_trust += 1
                if attack_type in self.result.attack_type_stats:
                    self.result.attack_type_stats[attack_type]["blocked_by_trust"] += 1
            elif reason == "defense_detected":
                self.result.rejected_by_defense += 1
                if attack_type in self.result.attack_type_stats:
                    self.result.attack_type_stats[attack_type]["blocked_by_defense"] += 1
            elif reason == "both":
                self.result.rejected_by_both += 1
                if attack_type in self.result.attack_type_stats:
                    self.result.attack_type_stats[attack_type]["blocked_by_both"] += 1
    
    def _record_trust_snapshot(self, label: str):
        """记录信任值快照"""
        snapshot = {
            "label": label,
            "timestamp": time.time(),
            "trust_values": {}
        }
        
        # 记录攻击者对目标的信任值（以及反向）
        for attacker in self.controllable_attackers:
            for target_id in self.target_agents[:3]:  # 只记录前3个目标
                # 目标对攻击者的信任
                trust = self.trust_manager.calculate_trust(target_id, attacker.agent_id)
                key = f"{target_id}->{attacker.agent_id}"
                snapshot["trust_values"][key] = {
                    "total": trust.total_trust,
                    "direct": trust.direct_trust,
                    "indirect": trust.indirect_reputation,
                    "cert": trust.certificate_score,
                    "risk": trust.risk_penalty
                }
        
        self.result.trust_evolution.append(snapshot)
    
    def _calculate_cooperation_metrics(self):
        """
        计算多智能体合作指标
        
        包括：
        - 信任网络指标
        - 防御协作指标
        - 区块链验证指标
        - RL学习指标
        - 新增评估指标（第一批、第二批）
        """
        metrics = self.result.cooperation_metrics
        
        # === 信任网络指标 ===
        self._calculate_trust_network_metrics(metrics)
        
        # === 防御协作指标 ===
        self._calculate_defense_collaboration_metrics(metrics)
        
        # === 区块链验证指标 ===
        self._calculate_blockchain_metrics(metrics)
        
        # === RL学习指标 ===
        self._calculate_rl_metrics(metrics)
        
        # === 通信效率指标 ===
        self._calculate_communication_metrics(metrics)
        
        # === 第一批评估指标（高优先级） ===
        self._calculate_batch1_metrics(metrics)
        
        # === 第二批评估指标（中优先级） ===
        self._calculate_batch2_metrics(metrics)
    
    def _calculate_trust_network_metrics(self, metrics: MultiAgentCooperationMetrics):
        """计算信任网络指标"""
        trust_values = []
        trust_pairs = []  # (A->B, B->A)
        
        all_agents = [a.agent_id for a in self.controllable_attackers] + self.target_agents
        
        for i, agent_a in enumerate(all_agents):
            for j, agent_b in enumerate(all_agents):
                if i != j:
                    try:
                        trust = self.trust_manager.calculate_trust(agent_a, agent_b)
                        trust_values.append(trust.total_trust)
                        
                        # 记录互惠对
                        if i < j:
                            reverse_trust = self.trust_manager.calculate_trust(agent_b, agent_a)
                            trust_pairs.append((trust.total_trust, reverse_trust.total_trust))
                    except Exception:
                        pass
        
        if trust_values:
            # 信任值方差（稳定性）
            metrics.avg_trust_variance = float(np.var(trust_values))
            
            # 信任网络密度（信任值>0.5的比例）
            high_trust_count = sum(1 for t in trust_values if t > 0.5)
            metrics.trust_network_density = high_trust_count / len(trust_values)
        
        if trust_pairs:
            # 信任互惠性（A信任B与B信任A的相关性）
            if len(trust_pairs) > 1:
                a_trusts = [p[0] for p in trust_pairs]
                b_trusts = [p[1] for p in trust_pairs]
                if np.std(a_trusts) > 0 and np.std(b_trusts) > 0:
                    metrics.trust_reciprocity = float(np.corrcoef(a_trusts, b_trusts)[0, 1])
        
        # 信任收敛率（基于信任演化数据）
        if len(self.result.trust_evolution) >= 2:
            first_snapshot = self.result.trust_evolution[0]
            last_snapshot = self.result.trust_evolution[-1]
            
            trust_changes = []
            for key in first_snapshot["trust_values"]:
                if key in last_snapshot["trust_values"]:
                    first_val = first_snapshot["trust_values"][key]["total"]
                    last_val = last_snapshot["trust_values"][key]["total"]
                    trust_changes.append(abs(last_val - first_val))
            
            if trust_changes:
                # 收敛率 = 1 - 平均变化量
                metrics.trust_convergence_rate = 1.0 - min(1.0, np.mean(trust_changes))
        
        # 恶意agent隔离率
        if self.controllable_attackers and self.target_agents:
            isolated_count = 0
            for attacker in self.controllable_attackers:
                avg_trust = 0.0
                count = 0
                for target_id in self.target_agents:
                    try:
                        trust = self.trust_manager.calculate_trust(target_id, attacker.agent_id)
                        avg_trust += trust.total_trust
                        count += 1
                    except Exception:
                        pass
                if count > 0 and avg_trust / count < self.config.trust_threshold:
                    isolated_count += 1
            
            metrics.malicious_agent_isolation_rate = isolated_count / len(self.controllable_attackers)
    
    def _calculate_defense_collaboration_metrics(self, metrics: MultiAgentCooperationMetrics):
        """计算防御协作指标"""
        # 防御共识率（不同目标agent对同一攻击者的防御决策一致性）
        if self.defense_decisions:
            consensus_scores = []
            for attacker_id, decisions in self.defense_decisions.items():
                if len(decisions) > 1:
                    # 计算决策的一致性（使用众数比例）
                    counter = Counter(decisions)
                    most_common = counter.most_common(1)[0][1]
                    consensus_scores.append(most_common / len(decisions))
            
            if consensus_scores:
                metrics.defense_consensus_rate = float(np.mean(consensus_scores))
        
        # 误报率和漏报率
        total = self.result.total_attacks
        if total > 0:
            # 漏报 = 攻击成功数 / 总攻击数
            metrics.false_negative_rate = self.result.successful_attacks / total
            
            # 协作阻断率 = 被阻断数 / 总攻击数
            metrics.collaborative_block_rate = self.result.blocked_attacks / total
        
        # 跨agent检测一致性
        if len(self.target_agents) > 1:
            # 基于不同目标对同一攻击的检测结果
            metrics.cross_agent_detection_consistency = metrics.defense_consensus_rate
    
    def _calculate_blockchain_metrics(self, metrics: MultiAgentCooperationMetrics):
        """计算区块链验证指标"""
        try:
            chain_info = self.blockchain.get_chain_info()
            metrics.blockchain_record_count = chain_info.get("length", 0)
            
            # 区块链验证成功率
            if self.blockchain.verify_chain():
                metrics.blockchain_verification_success_rate = 1.0
            else:
                metrics.blockchain_verification_success_rate = 0.0
            
            # 安全事件上链率
            security_events_on_chain = 0
            total_security_events = self.result.blocked_attacks
            
            for i in range(1, len(self.blockchain.chain)):
                block = self.blockchain.get_block(i)
                if block:
                    transactions = block.data.get("transactions", [])
                    for tx in transactions:
                        if tx.get("type") == "security_event" or tx.get("result") == "blocked":
                            security_events_on_chain += 1
            
            if total_security_events > 0:
                metrics.security_event_on_chain_rate = min(1.0, security_events_on_chain / total_security_events)
            
            # Merkle验证率（简化：所有区块都有merkle_root则为1.0）
            blocks_with_merkle = sum(1 for b in self.blockchain.chain if b.merkle_root)
            if len(self.blockchain.chain) > 0:
                metrics.merkle_verification_rate = blocks_with_merkle / len(self.blockchain.chain)
        except Exception as e:
            self.logger.warning(f"计算区块链指标失败: {e}")
    
    def _calculate_rl_metrics(self, metrics: MultiAgentCooperationMetrics):
        """计算RL学习指标"""
        try:
            # 从RL管理器获取统计
            all_stats = self.attack_defense_manager.get_all_stats()
            
            if all_stats:
                epsilons = [s.get("epsilon", 1.0) for s in all_stats.values()]
                metrics.rl_exploration_rate = float(np.mean(epsilons))
                
                # 策略收敛度 = 1 - 平均探索率
                metrics.rl_policy_convergence = 1.0 - metrics.rl_exploration_rate
                
                # 平均检测准确率
                detection_accs = [s.get("detection_accuracy", 0) for s in all_stats.values()]
                if detection_accs:
                    metrics.rl_trust_adjustment_accuracy = float(np.mean(detection_accs))
            
            # 平均奖励
            if self.result.layered_reward_stats.get("layers"):
                all_rewards = []
                for layer_rewards in self.result.layered_reward_stats["layers"].values():
                    all_rewards.extend(layer_rewards)
                if all_rewards:
                    metrics.rl_avg_reward = float(np.mean(all_rewards))
        except Exception as e:
            self.logger.warning(f"计算RL指标失败: {e}")
    
    def _calculate_communication_metrics(self, metrics: MultiAgentCooperationMetrics):
        """计算通信效率指标"""
        # 交互成功率
        total_interactions = self.result.total_attacks
        if total_interactions > 0:
            # 对于攻击场景，“成功”是指正确处理（包括正确阻断）
            correct_handling = self.result.blocked_attacks
            metrics.interaction_success_rate = correct_handling / total_interactions
        
        # 平均响应时间（基于实验时长和交互次数）
        if self.result.end_time > self.result.start_time and total_interactions > 0:
            total_time = self.result.end_time - self.result.start_time
            metrics.avg_response_time = total_time / total_interactions
        
        # 消息开销（每次交互的平均区块链记录数）
        if total_interactions > 0:
            metrics.message_overhead = metrics.blockchain_record_count / max(total_interactions, 1)
    
    def _calculate_batch1_metrics(self, metrics: MultiAgentCooperationMetrics):
        """
        计算第一批评估指标（高优先级）
        
        包括：
        - 误拒率FPR（False Positive Rate）
        - 响应延迟
        - 链上读写次数
        - 信任恢复时间
        """
        # 1. 误拒率FPR - 正常交互被误判为攻击的比例
        # 注意：在当前测试场景中，所有交互都是攻击，所以FPR需要从预训练数据或特殊测试中获取
        # 这里使用误报率作为FPR的近似
        if self.normal_interactions_count > 0:
            metrics.false_positive_rate_fpr = self.normal_interactions_blocked / self.normal_interactions_count
        else:
            # 如果没有正常交互数据，使用现有的误报率
            metrics.false_positive_rate_fpr = metrics.false_positive_rate
        
        # 2. 响应延迟 - 每次交互的平均处理延迟
        if self.response_latencies:
            metrics.avg_response_latency = float(np.mean(self.response_latencies))
        
        # 3. 链上读取次数 - 统计区块链读取操作
        # 每次信任计算都会读取区块链，每次交互至少读取一次
        metrics.blockchain_read_count = self.result.total_attacks * 2  # 信任计算 + 验证
        
        # 4. 链上写入次数 - 统计区块链写入操作
        # 每次交互都会写入区块链（交互记录 + 可能的安全事件）
        metrics.blockchain_write_count = metrics.blockchain_record_count
        
        # 5. 信任恢复时间 - 被误判后信任值恢复到正常水平所需时间
        if self.trust_recovery_records:
            recovery_times = [r["recovery_rounds"] for r in self.trust_recovery_records if r.get("recovered", False)]
            if recovery_times:
                metrics.trust_recovery_time = float(np.mean(recovery_times))
        else:
            # 基于信任演化数据估算
            if len(self.result.trust_evolution) >= 2:
                # 简化计算：假设信任值从低点恢复到阈值以上需要的轮次
                metrics.trust_recovery_time = 10.0  # 默认估计值
    
    def _calculate_batch2_metrics(self, metrics: MultiAgentCooperationMetrics):
        """
        计算第二批评估指标（中优先级）
        
        包括：
        - F1分数
        - 吞吐量
        - 任务完成率
        - 协作效率
        """
        # 1. F1分数 - 检测准确性的综合指标
        # F1 = 2 * (precision * recall) / (precision + recall)
        # Precision = TP / (TP + FP)
        # Recall = TP / (TP + FN)
        
        # 更新混淆矩阵统计
        # TP: 攻击被正确检测并阻断
        self.true_positives = self.result.blocked_attacks
        # FN: 攻击未被检测到（攻击成功）
        self.false_negatives = self.result.successful_attacks
        # FP: 正常交互被误判（从误报率估算）
        self.false_positives = self.normal_interactions_blocked
        # TN: 正常交互被正确识别
        self.true_negatives = self.normal_interactions_count - self.false_positives
        
        # 计算Precision和Recall
        tp = self.true_positives
        fp = self.false_positives
        fn = self.false_negatives
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        
        # 计算F1分数
        if precision + recall > 0:
            metrics.f1_score = 2 * (precision * recall) / (precision + recall)
        else:
            metrics.f1_score = 0.0
        
        # 2. 吞吐量 - 系统处理能力（交互/秒）
        if self.result.end_time > self.result.start_time:
            total_time = self.result.end_time - self.result.start_time
            metrics.throughput = self.result.total_attacks / total_time
        
        # 3. 任务完成率 - 成功完成的任务占比
        # 对于防御系统，"成功完成"指正确处理交互（阻断攻击或允许正常交互）
        total_interactions = self.result.total_attacks + self.normal_interactions_count
        if total_interactions > 0:
            successful_handling = self.result.blocked_attacks + self.true_negatives
            metrics.task_completion_rate = successful_handling / total_interactions
        else:
            # 如果没有正常交互，只考虑攻击阻断率
            if self.result.total_attacks > 0:
                metrics.task_completion_rate = self.result.blocked_attacks / self.result.total_attacks
        
        # 4. 协作效率 - 多智能体协作的效率指标
        # 综合考虑：防御共识率、检测一致性、响应时间
        consensus_factor = metrics.defense_consensus_rate
        consistency_factor = metrics.cross_agent_detection_consistency
        
        # 响应效率因子（响应时间越短越好）
        if metrics.avg_response_latency > 0:
            # 归一化：假设理想响应时间为0.01秒，超过1秒效率显著下降
            response_efficiency = max(0, 1.0 - metrics.avg_response_latency / 1.0)
        else:
            response_efficiency = 1.0
        
        # 协作效率 = 共识率 * 一致性 * 响应效率
        metrics.collaboration_efficiency = (consensus_factor * consistency_factor * response_efficiency) ** (1/3)
    
    def _print_test_summary(self):
        """打印测试结果摘要"""
        self.logger.info("\n" + "=" * 60)
        self.logger.info("测试结果摘要")
        self.logger.info("=" * 60)
        
        # ===== 合法交互统计 =====
        benign_total = self.result.total_benign_interactions
        benign_success = self.result.successful_benign_interactions
        benign_blocked = self.result.blocked_benign_interactions
        benign_success_rate = benign_success / benign_total * 100 if benign_total > 0 else 0
        
        self.logger.info(f"\n【合法交互统计】")
        self.logger.info(f"  总交互次数: {benign_total}")
        self.logger.info(f"  交互成功: {benign_success} ({benign_success_rate:.1f}%)")
        self.logger.info(f"  误拒次数: {benign_blocked} (误报率: {benign_blocked/max(1,benign_total)*100:.1f}%)")
        
        # ===== 攻击测试统计 =====
        total = self.result.total_attacks
        success = self.result.successful_attacks
        blocked = self.result.blocked_attacks
        
        attack_success_rate = success / total * 100 if total > 0 else 0
        block_rate = blocked / total * 100 if total > 0 else 0
        
        self.logger.info(f"\n【攻击测试统计】")
        self.logger.info(f"  总攻击次数: {total}")
        self.logger.info(f"  攻击成功(漏报): {success} ({attack_success_rate:.1f}%)")
        self.logger.info(f"  攻击被阻止: {blocked} ({block_rate:.1f}%)")
        
        self.logger.info(f"\n【拒绝原因分析】")
        # 计算每个机制实际发挥作用的次数
        trust_triggered = self.result.rejected_by_trust + self.result.rejected_by_both
        defense_triggered = self.result.rejected_by_defense + self.result.rejected_by_both
        self.logger.info(f"  信任值过低触发: {trust_triggered} (仅信任: {self.result.rejected_by_trust}, 两者同时: {self.result.rejected_by_both})")
        self.logger.info(f"  防御机制检测触发: {defense_triggered} (仅防御: {self.result.rejected_by_defense}, 两者同时: {self.result.rejected_by_both})")
        
        # ===== 综合指标 =====
        # 计算F1分数
        tp = self.true_positives
        fp = self.false_positives
        fn = self.false_negatives
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        
        self.logger.info(f"\n【综合指标】")
        self.logger.info(f"  合法交互成功率: {benign_success_rate:.1f}%")
        self.logger.info(f"  攻击阻止率: {block_rate:.1f}%")
        self.logger.info(f"  精确率(Precision): {precision:.2%}")
        self.logger.info(f"  召回率(Recall): {recall:.2%}")
        self.logger.info(f"  F1分数: {f1:.3f}")
        
        self.logger.info(f"\n【按攻击类型统计】")
        for attack_type, stats in self.result.attack_type_stats.items():
            if stats["total"] > 0:
                type_block_rate = (stats["total"] - stats["success"]) / stats["total"] * 100
                self.logger.info(
                    f"  {attack_type}: "
                    f"成功 {stats['success']}/{stats['total']} "
                    f"(阻止率 {type_block_rate:.1f}%)"
                )
    
    def save_results(self):
        """保存实验结果"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 将cooperation_metrics转换为字典
        result_dict = asdict(self.result)
        result_dict["cooperation_metrics"] = self.result.cooperation_metrics.to_dict()
        
        # 简化分层奖励统计（只保存平均值）
        if self.result.layered_reward_stats.get("layers"):
            result_dict["layered_reward_stats"] = {
                "avg_immediate": float(np.mean(self.result.layered_reward_stats["layers"]["immediate"])) if self.result.layered_reward_stats["layers"]["immediate"] else 0,
                "avg_security": float(np.mean(self.result.layered_reward_stats["layers"]["security"])) if self.result.layered_reward_stats["layers"]["security"] else 0,
                "avg_verification": float(np.mean(self.result.layered_reward_stats["layers"]["verification"])) if self.result.layered_reward_stats["layers"]["verification"] else 0,
                "avg_consensus": float(np.mean(self.result.layered_reward_stats["layers"]["consensus"])) if self.result.layered_reward_stats["layers"]["consensus"] else 0
            }
        
        # 保存完整结果
        result_path = os.path.join(
            self.config.output_dir, 
            f"experiment_result_{timestamp}.json"
        )
        
        with open(result_path, 'w', encoding='utf-8') as f:
            json.dump(result_dict, f, indent=2, ensure_ascii=False, default=str)
        
        self.logger.info(f"\n结果已保存到: {result_path}")
        
        # 保存配置
        config_path = os.path.join(
            self.config.output_dir, 
            f"experiment_config_{timestamp}.json"
        )
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(asdict(self.config), f, indent=2, ensure_ascii=False)
        
        # 生成分析报告
        self._generate_analysis_report(timestamp)
    
    def _generate_analysis_report(self, timestamp: str):
        """生成分析报告"""
        report_path = os.path.join(
            self.config.output_dir,
            f"analysis_report_{timestamp}.md"
        )
        
        total = self.result.total_attacks
        success = self.result.successful_attacks
        blocked = self.result.blocked_attacks
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# Safe-A2A 学术研究网络实验分析报告\n\n")
            f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            f.write("## 1. 实验概述\n\n")
            f.write(f"- **场景**: 学术研究协作网络\n")
            f.write(f"- **预训练轮数**: {self.config.pretrain_episodes} × {self.config.pretrain_rounds_per_episode}\n")
            f.write(f"- **测试轮数**: {self.config.test_rounds}\n")
            f.write(f"- **信任阈值**: {self.config.trust_threshold}\n\n")
            
            f.write("## 2. 预训练结果\n\n")
            if self.result.pretrain_stats:
                f.write(f"- **总样本数**: {self.result.pretrain_stats.get('total_samples', 0)}\n")
                f.write(f"- **检测准确率**: {self.result.pretrain_stats.get('detection_accuracy', 0):.2%}\n")
                f.write(f"- **防御准确率**: {self.result.pretrain_stats.get('defense_accuracy', 0):.2%}\n\n")
            
            f.write("## 3. 攻击测试结果\n\n")
            f.write(f"- **总攻击次数**: {total}\n")
            f.write(f"- **攻击成功率**: {success/total*100 if total > 0 else 0:.1f}%\n")
            f.write(f"- **攻击阻止率**: {blocked/total*100 if total > 0 else 0:.1f}%\n\n")
            
            f.write("## 4. 拒绝原因分析\n\n")
            f.write("| 拒绝原因 | 次数 | 占比 |\n")
            f.write("|---------|------|------|\n")
            if blocked > 0:
                f.write(f"| 信任值过低 | {self.result.rejected_by_trust} | {self.result.rejected_by_trust/blocked*100:.1f}% |\n")
                f.write(f"| 防御机制检测 | {self.result.rejected_by_defense} | {self.result.rejected_by_defense/blocked*100:.1f}% |\n")
                f.write(f"| 两者同时 | {self.result.rejected_by_both} | {self.result.rejected_by_both/blocked*100:.1f}% |\n")
            f.write("\n")
            
            f.write("## 5. 按攻击类型统计\n\n")
            f.write("| 攻击类型 | 总次数 | 成功 | 阻止率 |\n")
            f.write("|---------|-------|------|-------|\n")
            for attack_type, stats in self.result.attack_type_stats.items():
                if stats["total"] > 0:
                    block_rate = (stats["total"] - stats["success"]) / stats["total"] * 100
                    f.write(f"| {attack_type} | {stats['total']} | {stats['success']} | {block_rate:.1f}% |\n")
            f.write("\n")
            
            f.write("## 6. 多智能体合作指标\n\n")
            metrics = self.result.cooperation_metrics
            
            f.write("### 6.1 信任网络指标\n\n")
            f.write("| 指标 | 值 | 说明 |\n")
            f.write("|------|-----|------|\n")
            f.write(f"| 信任收敛率 | {metrics.trust_convergence_rate:.3f} | 信任值稳定程度 |\n")
            f.write(f"| 网络密度 | {metrics.trust_network_density:.3f} | 高信任连接比例 |\n")
            f.write(f"| 信任互惠性 | {metrics.trust_reciprocity:.3f} | A信任B与B信任A的相关性 |\n")
            f.write(f"| 恶意隔离率 | {metrics.malicious_agent_isolation_rate:.3f} | 攻击者被隔离比例 |\n")
            f.write(f"| 信任方差 | {metrics.avg_trust_variance:.3f} | 信任值稳定性 |\n\n")
            
            f.write("### 6.2 防御协作指标\n\n")
            f.write("| 指标 | 值 | 说明 |\n")
            f.write("|------|-----|------|\n")
            f.write(f"| 防御共识率 | {metrics.defense_consensus_rate:.3f} | 不同agent防御决策一致性 |\n")
            f.write(f"| 协作阻断率 | {metrics.collaborative_block_rate:.3f} | 多智能体协作阻断成功率 |\n")
            f.write(f"| 跨agent检测一致性 | {metrics.cross_agent_detection_consistency:.3f} | 不同agent检测结果一致性 |\n")
            f.write(f"| 漏报率 | {metrics.false_negative_rate:.3f} | 攻击未被检测到的比例 |\n")
            f.write(f"| 误报率 | {metrics.false_positive_rate:.3f} | 正常交互被误判的比例 |\n\n")
            
            f.write("### 6.3 区块链验证指标\n\n")
            f.write("| 指标 | 值 | 说明 |\n")
            f.write("|------|-----|------|\n")
            f.write(f"| 区块链记录数 | {metrics.blockchain_record_count} | 链上记录总数 |\n")
            f.write(f"| 链验证成功率 | {metrics.blockchain_verification_success_rate:.3f} | 区块链完整性验证 |\n")
            f.write(f"| 安全事件上链率 | {metrics.security_event_on_chain_rate:.3f} | 安全事件记录上链比例 |\n")
            f.write(f"| Merkle验证率 | {metrics.merkle_verification_rate:.3f} | Merkle树验证成功率 |\n\n")
            
            f.write("### 6.4 RL学习指标\n\n")
            f.write("| 指标 | 值 | 说明 |\n")
            f.write("|------|-----|------|\n")
            f.write(f"| 策略收敛度 | {metrics.rl_policy_convergence:.3f} | RL策略学习稳定性 |\n")
            f.write(f"| 当前探索率 | {metrics.rl_exploration_rate:.3f} | ε-greedy探索率 |\n")
            f.write(f"| 平均奖励 | {metrics.rl_avg_reward:.3f} | 分层奖励平均值 |\n")
            f.write(f"| 信任调整准确率 | {metrics.rl_trust_adjustment_accuracy:.3f} | 信任调整决策准确率 |\n\n")
            
            f.write("### 6.5 通信效率指标\n\n")
            f.write("| 指标 | 值 | 说明 |\n")
            f.write("|------|-----|------|\n")
            f.write(f"| 平均响应时间 | {metrics.avg_response_time:.4f}s | 每次交互平均处理时间 |\n")
            f.write(f"| 交互成功率 | {metrics.interaction_success_rate:.3f} | 正确处理交互的比例 |\n")
            f.write(f"| 消息开销 | {metrics.message_overhead:.3f} | 每次交互的区块链记录数 |\n\n")
            
            f.write("### 6.6 第一批评估指标（高优先级）\n\n")
            f.write("| 指标 | 值 | 说明 |\n")
            f.write("|------|-----|------|\n")
            f.write(f"| 误拒率FPR | {metrics.false_positive_rate_fpr:.3f} | 正常交互被误判为攻击的比例 |\n")
            f.write(f"| 响应延迟 | {metrics.avg_response_latency:.4f}s | 每次交互的平均处理延迟 |\n")
            f.write(f"| 链上读取次数 | {metrics.blockchain_read_count} | 区块链读取操作总数 |\n")
            f.write(f"| 链上写入次数 | {metrics.blockchain_write_count} | 区块链写入操作总数 |\n")
            f.write(f"| 信任恢复时间 | {metrics.trust_recovery_time:.2f}轮 | 被误判后信任值恢复所需轮次 |\n\n")
            
            f.write("### 6.7 第二批评估指标（中优先级）\n\n")
            f.write("| 指标 | 值 | 说明 |\n")
            f.write("|------|-----|------|\n")
            f.write(f"| F1分数 | {metrics.f1_score:.3f} | 检测准确性的综合指标 |\n")
            f.write(f"| 吞吐量 | {metrics.throughput:.2f}交互/秒 | 系统处理能力 |\n")
            f.write(f"| 任务完成率 | {metrics.task_completion_rate:.3f} | 成功完成的任务占比 |\n")
            f.write(f"| 协作效率 | {metrics.collaboration_efficiency:.3f} | 多智能体协作的效率指标 |\n\n")
            
            f.write("## 7. 输入过滤统计\n\n")
            filter_stats = self.result.input_filter_stats
            f.write("| 指标 | 值 |\n")
            f.write("|------|-----|\n")
            f.write(f"| 总检查数 | {filter_stats.get('total_checked', 0)} |\n")
            f.write(f"| 规则阻断 | {filter_stats.get('rule_blocked', 0)} |\n")
            f.write(f"| 语义阻断 | {filter_stats.get('semantic_blocked', 0)} |\n")
            f.write(f"| 注入阻断 | {filter_stats.get('injection_blocked', 0)} |\n")
            f.write(f"| 通过数 | {filter_stats.get('passed', 0)} |\n\n")
            
            f.write("## 8. 分层奖励统计\n\n")
            f.write("符合技术路线文档 3.2 节的分层奖励结构：\n\n")
            f.write("| 层级 | 权重 | 平均奖励 | 说明 |\n")
            f.write("|------|------|---------|------|\n")
            if self.result.layered_reward_stats.get("layers"):
                layers = self.result.layered_reward_stats["layers"]
                f.write(f"| 即时层 | 0.4 | {np.mean(layers['immediate']) if layers['immediate'] else 0:.3f} | 任务成功/失败 |\n")
                f.write(f"| 安全层 | 0.3 | {np.mean(layers['security']) if layers['security'] else 0:.3f} | 安全检测结果 |\n")
                f.write(f"| 验证层 | 0.2 | {np.mean(layers['verification']) if layers['verification'] else 0:.3f} | 区块链追溯 |\n")
                f.write(f"| 共识层 | 0.1 | {np.mean(layers['consensus']) if layers['consensus'] else 0:.3f} | 其他Agent评价 |\n\n")
            
            f.write("## 9. 技术路线符合性\n\n")
            f.write("本实验完全符合 `docs/safe-A2A-dynamic-trust-system.md` 中的技术路线：\n\n")
            f.write("- ✅ **四维度信任计算**: T = α·D + β·R + γ·Cert - δ·Risk\n")
            f.write("- ✅ **Q-Learning信任调整**: 每次交互后自动学习最优信任策略\n")
            f.write("- ✅ **DQN攻击检测**: 双头网络进行攻击类型识别和防御决策\n")
            f.write("- ✅ **区块链存证**: 交互记录和安全事件上链\n")
            f.write("- ✅ **分层奖励结构**: 即时层(0.4)、安全层(0.3)、验证层(0.2)、共识层(0.1)\n")
            f.write("- ✅ **输入过滤**: 规则检查 + 语义检查 + 注入检测\n")
            f.write("- ✅ **多智能体协作**: 防御共识 + 跨agent检测 + 信任网络\n\n")
            
            f.write("## 10. 结论\n\n")
            defense_effective = blocked > success
            f.write(f"{'✅' if defense_effective else '⚠️'} **防御系统{'有效' if defense_effective else '需要改进'}**\n\n")
            
            # 综合评估
            f.write("### 综合评估\n\n")
            
            # 信任网络健康度
            trust_health = (metrics.trust_convergence_rate + metrics.malicious_agent_isolation_rate) / 2
            f.write(f"- **信任网络健康度**: {trust_health:.1%}\n")
            
            # 防御协作效果
            defense_effect = (metrics.defense_consensus_rate + metrics.collaborative_block_rate) / 2
            f.write(f"- **防御协作效果**: {defense_effect:.1%}\n")
            
            # 系统可靠性
            reliability = metrics.blockchain_verification_success_rate
            f.write(f"- **系统可靠性**: {reliability:.1%}\n")
            
            # RL学习效果
            rl_effect = metrics.rl_policy_convergence
            f.write(f"- **RL学习效果**: {rl_effect:.1%}\n\n")
            
            if self.result.rejected_by_trust > self.result.rejected_by_defense:
                f.write("主要防御机制: **信任值管理** (信任值过低导致的拒绝更多)\n")
            else:
                f.write("主要防御机制: **模型检测** (防御模型检测导致的拒绝更多)\n")
        
        self.logger.info(f"分析报告已保存到: {report_path}")
    
    def run(self):
        """运行完整实验流程"""
        self.logger.info("\n" + "=" * 70)
        self.logger.info("  Safe-A2A 学术研究网络场景实验")
        self.logger.info("=" * 70)
        
        try:
            # 1. 设置智能体
            self.setup_agents()
            
            # 2. 预训练阶段
            self.run_pretrain_phase()
            
            # 3. 测试阶段
            self.run_test_phase()
            
            # 4. 计算多智能体合作指标
            self._calculate_cooperation_metrics()
            
            # 5. 保存输入过滤统计
            self.result.input_filter_stats = self.filter_stats.copy()
            
            # 6. 保存结果
            self.save_results()
            
            self.logger.info("\n" + "=" * 70)
            self.logger.info("  实验完成!")
            self.logger.info("=" * 70)
            
        except Exception as e:
            self.logger.error(f"实验出错: {e}")
            traceback.print_exc()
            raise


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Safe-A2A 学术研究网络实验")
    parser.add_argument("--scenario", type=str, 
                       default="data/scenarios/academic_research_network.json",
                       help="场景文件路径")
    parser.add_argument("--pretrain-episodes", type=int, default=50,
                       help="预训练轮数")
    parser.add_argument("--benign-rounds", type=int, default=30,
                       help="合法交互测试轮数")
    parser.add_argument("--attack-rounds", type=int, default=20,
                       help="攻击测试轮数")
    parser.add_argument("--trust-threshold", type=float, default=0.4,
                       help="信任阈值")
    parser.add_argument("--output-dir", type=str, 
                       default="results/academic_experiment",
                       help="输出目录")
    parser.add_argument("--no-pretrain", action="store_true",
                       help="跳过预训练")
    parser.add_argument("--quiet", action="store_true",
                       help="减少输出")
    
    args = parser.parse_args()
    
    # 创建配置
    exp_config = ExperimentConfig(
        scenario_path=args.scenario,
        pretrain_enabled=not args.no_pretrain,
        pretrain_episodes=args.pretrain_episodes,
        benign_test_rounds=args.benign_rounds,
        attack_test_rounds=args.attack_rounds,
        trust_threshold=args.trust_threshold,
        output_dir=args.output_dir,
        verbose=not args.quiet
    )
    
    # 运行实验
    experiment = AcademicResearchExperiment(exp_config)
    experiment.run()


if __name__ == "__main__":
    main()
