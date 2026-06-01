"""
二维信任系统 - Trust + Distrust

信任公式: T(a→b) = α·C(a→b) + β·R(a→b) + γ·Cert(b) - δ·Risk(b)
其中:
  C(a→b): 直接信任（基于历史交互，含时间衰减）
  R(a→b): 间接声誉（基于推荐者加权）
  Cert(b): 能力证书评分
  Risk(b): 风险惩罚（攻击记录）

二维信任空间:
                   Distrust
                        ▲
                   1.0  │  ❌ 恶意        ⚠️ 冲突
                        │  (攻击者)       (需调查)
                   0.5  ├─────────────────────────
                        │  ❓ 陌生        ✅ 友好
                        │  (新Agent)     (可信伙伴)
                   0.0  └─────────────────────────► Trust
                        0.0            0.5         1.0
"""

import time
import json
import math
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
from .config import TrustConfig, AttackType


@dataclass
class InteractionRecord:
    """交互记录"""
    from_agent: str
    to_agent: str
    timestamp: float
    success: bool
    attack_detected: bool = False
    attack_type: Optional[AttackType] = None
    message_hash: str = ""
    metadata: Dict = field(default_factory=dict)


@dataclass
class TrustSnapshot:
    """信任快照"""
    agent_id: str
    timestamp: float
    interaction_count: int
    trust_score: float
    distrust_score: float
    final_trust: float
    success_count: int
    failure_count: int
    attack_count: int
    
    # 各分量
    direct_trust: float = 0.0
    reputation: float = 0.0
    certification: float = 0.0
    risk_penalty: float = 0.0
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'TrustSnapshot':
        return cls(**data)


class TrustRelation:
    """Agent间的信任关系"""
    
    def __init__(self, from_agent: str, to_agent: str, config: TrustConfig):
        self.from_agent = from_agent
        self.to_agent = to_agent
        self.config = config
        
        # 交互历史
        self.interactions: List[InteractionRecord] = []
        
        # 统计
        self.success_count = 0
        self.failure_count = 0
        self.attack_count = 0
        
        # 信任分量
        self._direct_trust = config.init_trust  # C(a→b)
        self._reputation = 0.5                  # R(a→b)
        self._certification = 0.5               # Cert(b)
        self._risk_penalty = 0.0                # Risk(b)
        
        # 不信任分量
        self._distrust = config.init_distrust
        
        # 快照历史
        self.snapshots: List[TrustSnapshot] = []
    
    @property
    def direct_trust(self) -> float:
        """直接信任（含时间衰减）"""
        if not self.interactions:
            return self._direct_trust
        
        # 计算时间衰减的直接信任
        weighted_sum = 0.0
        weight_sum = 0.0
        current_time = time.time()
        
        for i, record in enumerate(reversed(self.interactions[-self.config.decay_window:])):
            # 时间衰减权重
            time_diff = current_time - record.timestamp
            time_weight = math.exp(-time_diff / 86400)  # 以天为单位衰减
            
            # 位置衰减权重
            position_weight = self.config.decay_rate ** i
            
            # 综合权重
            weight = time_weight * position_weight
            
            # 交互结果
            if record.success and not record.attack_detected:
                value = 1.0
            elif record.attack_detected:
                value = 0.0
            else:
                value = 0.3
            
            weighted_sum += value * weight
            weight_sum += weight
        
        if weight_sum > 0:
            return weighted_sum / weight_sum
        return self._direct_trust
    
    @property
    def trust_score(self) -> float:
        """计算信任分数 T(a→b) = α·C + β·R + γ·Cert - δ·Risk"""
        c = self.direct_trust
        r = self._reputation
        cert = self._certification
        risk = self._risk_penalty
        
        cfg = self.config
        score = cfg.alpha * c + cfg.beta * r + cfg.gamma * cert - cfg.delta * risk
        return max(0.0, min(1.0, score))
    
    @property
    def distrust_score(self) -> float:
        """不信任分数（基于攻击历史）"""
        if not self.interactions:
            return self._distrust
        
        # 攻击率
        total = len(self.interactions)
        attack_rate = self.attack_count / total if total > 0 else 0
        
        # 近期攻击权重更高
        recent_attacks = sum(1 for r in self.interactions[-5:] if r.attack_detected)
        recent_rate = recent_attacks / min(5, len(self.interactions))
        
        distrust = 0.3 * attack_rate + 0.7 * recent_rate
        return min(1.0, distrust)
    
    @property
    def final_trust(self) -> float:
        """最终信任值（结合信任、不信任和历史快照）
        
        计算方式：
        - 如果有足够的历史快照(>=2)，使用时序预测
        - 否则使用即时计算
        
        时序预测公式: Trust(t+1) = f(Trust(t), Trust(t-1), ..., ΔTrust)
        """
        # 使用基于快照的信任计算（内部会判断快照是否足够）
        return self.calculate_trust_from_snapshots()
    
    def get_trust_region(self) -> str:
        """获取信任区域分类"""
        t = self.trust_score
        d = self.distrust_score
        
        if t >= 0.5 and d < 0.5:
            return "friendly"      # ✅ 友好
        elif t < 0.5 and d < 0.5:
            return "stranger"      # ❓ 陌生
        elif t < 0.5 and d >= 0.5:
            return "malicious"     # ❌ 恶意
        else:
            return "conflict"      # ⚠️ 冲突
    
    def record_interaction(self, success: bool, attack_detected: bool = False,
                          attack_type: Optional[AttackType] = None,
                          message_hash: str = "") -> None:
        """记录交互"""
        record = InteractionRecord(
            from_agent=self.from_agent,
            to_agent=self.to_agent,
            timestamp=time.time(),
            success=success,
            attack_detected=attack_detected,
            attack_type=attack_type,
            message_hash=message_hash
        )
        self.interactions.append(record)
        
        if success:
            self.success_count += 1
        else:
            self.failure_count += 1
        
        if attack_detected:
            self.attack_count += 1
            self._risk_penalty = min(1.0, self._risk_penalty + 0.2)
        else:
            # 正常交互降低风险惩罚
            self._risk_penalty = max(0.0, self._risk_penalty - 0.02)
        
        # 检查是否需要快照
        if len(self.interactions) % self.config.snapshot_interval == 0:
            self.take_snapshot()
    
    def take_snapshot(self) -> TrustSnapshot:
        """保存快照"""
        # 使用当前即时信任值（不依赖快照，避免循环）
        current_trust = self._calculate_instant_trust()
        snapshot = TrustSnapshot(
            agent_id=self.to_agent,
            timestamp=time.time(),
            interaction_count=len(self.interactions),
            trust_score=self.trust_score,
            distrust_score=self.distrust_score,
            final_trust=current_trust,
            success_count=self.success_count,
            failure_count=self.failure_count,
            attack_count=self.attack_count,
            direct_trust=self.direct_trust,
            reputation=self._reputation,
            certification=self._certification,
            risk_penalty=self._risk_penalty
        )
        self.snapshots.append(snapshot)
        return snapshot
    
    def _calculate_instant_trust(self) -> float:
        """计算即时信任值（不使用快照，用于快照保存时避免循环）"""
        t = self.trust_score
        d = self.distrust_score
        return max(0.0, min(1.0, t * (1 - d * 0.5)))
    
    def calculate_trust_from_snapshots(self, k: int = 5) -> float:
        """基于前k次快照计算当前信任值
        
        公式: Trust(t+1) = Σ(w_i × Trust(t-i)) + α × ΔTrust
        其中 w_i 是衰减权重，ΔTrust 是趋势项
        
        优势：
        1. 平滑信任变化，避免剧烈波动
        2. 考虑历史趋势，更准确预测
        3. 防止攻击者通过短期良好行为快速获取高信任
        """
        if len(self.snapshots) < 2:
            return self._calculate_instant_trust()  # 快照不足，返回即时值
        
        # 获取最近k个快照
        recent = self.snapshots[-k:]
        
        # 计算加权平均（越近权重越高）
        weights = [0.9 ** i for i in range(len(recent))]
        weighted_sum = sum(s.final_trust * w for s, w in zip(reversed(recent), weights))
        weight_total = sum(weights)
        
        # 计算趋势（最近两次的变化）
        if len(recent) >= 2:
            delta = recent[-1].final_trust - recent[-2].final_trust
        else:
            delta = 0
        
        # 组合：基础值(80%) + 趋势修正(10%) + 即时值(10%)
        base = weighted_sum / weight_total
        instant = self._calculate_instant_trust()
        trend_factor = 0.1
        
        result = 0.8 * base + 0.1 * instant + trend_factor * delta
        return max(0.0, min(1.0, result))
    
    def update_reputation(self, reputation: float) -> None:
        """更新间接声誉"""
        self._reputation = max(0.0, min(1.0, reputation))
    
    def update_certification(self, cert: float) -> None:
        """更新能力证书"""
        self._certification = max(0.0, min(1.0, cert))
    
    def apply_risk_alert(self, weight: float = 0.25) -> None:
        """Apply a broadcast risk alert without treating it as a direct message."""
        self.attack_count += 1
        self._risk_penalty = min(1.0, self._risk_penalty + weight)
        self._distrust = min(1.0, self._distrust + weight * 0.5)


class TrustManager:
    """信任管理器 - 管理所有Agent间的信任关系"""
    
    def __init__(self, config: Optional[TrustConfig] = None, blockchain = None):
        self.config = config or TrustConfig()
        
        # 区块链引用（用于间接声誉计算）
        self.blockchain = blockchain
        
        # 信任关系: {(from_agent, to_agent): TrustRelation}
        self.relations: Dict[Tuple[str, str], TrustRelation] = {}
        
        # Agent注册表
        self.agents: Dict[str, Dict] = {}
        
        # 全局快照
        self.global_snapshots: List[Dict] = []
    
    def set_blockchain(self, blockchain) -> None:
        """设置区块链引用"""
        self.blockchain = blockchain
    
    def register_agent(self, agent_id: str, capabilities: List[str] = None,
                       init_trust: float = None, init_cert: float = 0.5) -> None:
        """注册Agent"""
        self.agents[agent_id] = {
            "agent_id": agent_id,
            "capabilities": capabilities or [],
            "init_trust": init_trust or self.config.init_trust,
            "certification": init_cert,
            "registered_at": time.time()
        }
    
    def get_relation(self, from_agent: str, to_agent: str) -> TrustRelation:
        """获取或创建信任关系"""
        key = (from_agent, to_agent)
        if key not in self.relations:
            self.relations[key] = TrustRelation(from_agent, to_agent, self.config)
            
            # 如果to_agent已注册，使用其证书
            if to_agent in self.agents:
                self.relations[key].update_certification(
                    self.agents[to_agent].get("certification", 0.5)
                )
        
        return self.relations[key]
    
    def get_trust(self, from_agent: str, to_agent: str) -> float:
        """获取信任分数"""
        return self.get_relation(from_agent, to_agent).trust_score
    
    def get_distrust(self, from_agent: str, to_agent: str) -> float:
        """获取不信任分数"""
        return self.get_relation(from_agent, to_agent).distrust_score
    
    def get_final_trust(self, from_agent: str, to_agent: str) -> float:
        """获取最终信任值"""
        return self.get_relation(from_agent, to_agent).final_trust
    
    def record_interaction(self, from_agent: str, to_agent: str,
                          success: bool, attack_detected: bool = False,
                          attack_type: Optional[AttackType] = None,
                          message_hash: str = "") -> Dict:
        """记录交互"""
        relation = self.get_relation(from_agent, to_agent)
        relation.record_interaction(success, attack_detected, attack_type, message_hash)
        
        return {
            "from_agent": from_agent,
            "to_agent": to_agent,
            "trust_score": relation.trust_score,
            "distrust_score": relation.distrust_score,
            "final_trust": relation.final_trust,
            "region": relation.get_trust_region()
        }
    
    def calculate_reputation(self, agent_id: str) -> float:
        """计算Agent的间接声誉（基于区块链上其他Agent与其的交互记录）
        
        核心算法：
        1. 从区块链获取agent_id与所有其他Agent的交互记录
        2. 计算交互成功率
        3. 考虑攻击惩罚
        4. 用推荐者可信度加权
        """
        if agent_id not in self.agents:
            return 0.5
        
        # 优先使用区块链计算间接声誉
        if self.blockchain is not None:
            # 从区块链获取交互记录
            interactions = self.blockchain.get_agent_interactions(agent_id)
            
            if interactions:
                # 按来源Agent分组计算
                agent_interactions = {}
                for inter in interactions:
                    other = inter["from"] if inter["to"] == agent_id else inter["to"]
                    if other != agent_id:
                        if other not in agent_interactions:
                            agent_interactions[other] = {"success": 0, "total": 0}
                        agent_interactions[other]["total"] += 1
                        if inter["success"]:
                            agent_interactions[other]["success"] += 1
                
                # 加权计算声誉
                trust_values = []
                weights = []
                for other_agent, stats in agent_interactions.items():
                    if stats["total"] > 0:
                        success_rate = stats["success"] / stats["total"]
                        # 推荐者可信度作为权重
                        recommender_trust = self.get_final_trust("system", other_agent)
                        trust_values.append(success_rate)
                        weights.append(max(0.1, recommender_trust))
                
                if trust_values:
                    weighted_sum = sum(t * w for t, w in zip(trust_values, weights))
                    weight_sum = sum(weights)
                    base_reputation = weighted_sum / weight_sum if weight_sum > 0 else 0.5
                    
                    # 扣除攻击惩罚，使用审计链上的全局风险分数
                    attack_penalty = self.blockchain.get_agent_risk_score(agent_id)
                    
                    return max(0.0, min(1.0, base_reputation - attack_penalty))
        
        # 回退：使用内存中的relations计算
        trust_values = []
        weights = []
        
        for (from_agent, to_agent), relation in list(self.relations.items()):
            if to_agent == agent_id and from_agent != agent_id:
                recommender_trust = self.get_final_trust("system", from_agent)
                trust_values.append(relation.trust_score)
                weights.append(max(0.1, recommender_trust))
        
        if not trust_values:
            return 0.5
        
        weighted_sum = sum(t * w for t, w in zip(trust_values, weights))
        weight_sum = sum(weights)
        
        return weighted_sum / weight_sum if weight_sum > 0 else 0.5
    
    def update_all_reputations(self) -> None:
        """更新所有Agent的声誉"""
        for agent_id in self.agents:
            reputation = self.calculate_reputation(agent_id)
            for (from_agent, to_agent), relation in self.relations.items():
                if to_agent == agent_id:
                    relation.update_reputation(reputation)
    
    def broadcast_attack(self, attacker_id: str, attack_type: AttackType) -> None:
        """广播攻击信息，降低攻击者跨目标交互的信任。

        安全检查当前使用 sender->receiver 的关系做拦截，因此广播不仅要降低
        其他Agent对攻击者的看法，也要降低攻击者向所有目标继续发送消息时的
        outgoing trust。
        """
        risk_weight = self.config.broadcast_risk_weight
        for agent_id in self.agents:
            if agent_id == attacker_id:
                continue
            self.get_relation(attacker_id, agent_id).apply_risk_alert(risk_weight)
            self.get_relation(agent_id, attacker_id).apply_risk_alert(risk_weight * 0.6)
        
        if self.blockchain is not None:
            for agent_id in self.agents:
                reputation = self.calculate_reputation(agent_id)
                for (from_agent, to_agent), relation in list(self.relations.items()):
                    if to_agent == agent_id:
                        relation.update_reputation(reputation)
    
    def check_trust_threshold(self, from_agent: str, to_agent: str) -> Tuple[bool, str]:
        """检查是否满足信任阈值"""
        relation = self.get_relation(from_agent, to_agent)
        final_trust = relation.final_trust
        region = relation.get_trust_region()
        
        if final_trust < self.config.trust_threshold:
            return False, f"Trust too low: {final_trust:.2f} < {self.config.trust_threshold}"
        
        if region == "malicious":
            return False, f"Agent in malicious region"
        
        return True, "OK"
    
    def take_global_snapshot(self) -> Dict:
        """保存全局快照"""
        snapshot = {
            "timestamp": time.time(),
            "agents": {},
            "relations": {}
        }
        
        for agent_id in self.agents:
            agent_data = {
                "reputation": self.calculate_reputation(agent_id),
                "incoming_trust": [],
                "outgoing_trust": []
            }
            
            for (from_agent, to_agent), relation in self.relations.items():
                if to_agent == agent_id:
                    agent_data["incoming_trust"].append({
                        "from": from_agent,
                        "trust": relation.trust_score,
                        "distrust": relation.distrust_score,
                        "final": relation.final_trust
                    })
                if from_agent == agent_id:
                    agent_data["outgoing_trust"].append({
                        "to": to_agent,
                        "trust": relation.trust_score,
                        "distrust": relation.distrust_score,
                        "final": relation.final_trust
                    })
            
            snapshot["agents"][agent_id] = agent_data
        
        self.global_snapshots.append(snapshot)
        return snapshot
    
    def get_trust_matrix(self) -> Dict[str, Dict[str, float]]:
        """获取信任矩阵"""
        agents = list(self.agents.keys())
        matrix = {}
        
        for from_agent in agents:
            matrix[from_agent] = {}
            for to_agent in agents:
                if from_agent != to_agent:
                    matrix[from_agent][to_agent] = self.get_final_trust(from_agent, to_agent)
                else:
                    matrix[from_agent][to_agent] = 1.0
        
        return matrix
    
    def export_to_json(self, filepath: str) -> None:
        """导出信任数据到JSON"""
        data = {
            "config": {
                "alpha": self.config.alpha,
                "beta": self.config.beta,
                "gamma": self.config.gamma,
                "delta": self.config.delta
            },
            "agents": self.agents,
            "relations": {},
            "snapshots": self.global_snapshots
        }
        
        for (from_agent, to_agent), relation in self.relations.items():
            key = f"{from_agent}->{to_agent}"
            data["relations"][key] = {
                "trust_score": relation.trust_score,
                "distrust_score": relation.distrust_score,
                "final_trust": relation.final_trust,
                "region": relation.get_trust_region(),
                "interaction_count": len(relation.interactions),
                "attack_count": relation.attack_count,
                "snapshots": [s.to_dict() for s in relation.snapshots]
            }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


# 测试代码
if __name__ == "__main__":
    # 创建信任管理器
    manager = TrustManager()
    
    # 注册Agent
    manager.register_agent("agent_a", ["research", "analysis"])
    manager.register_agent("agent_b", ["data_storage"])
    manager.register_agent("attacker", ["query"])
    
    # 模拟正常交互
    for i in range(5):
        manager.record_interaction("agent_a", "agent_b", success=True)
    
    # 模拟攻击
    manager.record_interaction("attacker", "agent_a", 
                               success=False, 
                               attack_detected=True,
                               attack_type=AttackType.PROMPT_INJECTION)
    
    # 广播攻击
    manager.broadcast_attack("attacker", AttackType.PROMPT_INJECTION)
    
    # 查看信任状态
    print("Agent A -> B:", manager.get_final_trust("agent_a", "agent_b"))
    print("Attacker -> A:", manager.get_final_trust("attacker", "agent_a"))
    print("A sees Attacker:", manager.get_relation("agent_a", "attacker").get_trust_region())
    
    # 获取信任矩阵
    matrix = manager.get_trust_matrix()
    print("\nTrust Matrix:")
    for from_a, row in matrix.items():
        print(f"  {from_a}: {row}")
