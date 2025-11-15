"""
AgentCard 和能力凭证系统
实现能力声明、区块链存证、可验证凭证管理
"""

import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

from blockchain import Blockchain
from utils import compute_dict_hash


@dataclass
class Capability:
    """能力声明"""
    name: str
    description: str
    version: str
    parameters: Dict[str, Any]
    
    def to_openapi_spec(self) -> Dict[str, Any]:
        """转换为 OpenAPI 规范格式"""
        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "parameters": self.parameters
        }


@dataclass
class InteractionRecord:
    """交互记录"""
    task_id: str
    from_agent: str
    to_agent: str
    task_input: str
    task_output: str
    result: str  # success, failure, partial, attack
    timestamp: float
    metadata: Dict[str, Any]


@dataclass
class AgentCard:
    """智能体凭证卡"""
    agent_id: str
    name: str
    capabilities: List[Capability]
    created_at: float
    updated_at: float
    blockchain_hash: Optional[str] = None  # 区块链存证哈希
    certificate_status: str = "pending"  # pending, verified, revoked
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "capabilities": [asdict(c) for c in self.capabilities],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "blockchain_hash": self.blockchain_hash,
            "certificate_status": self.certificate_status
        }
    
    def compute_hash(self) -> str:
        """计算哈希值用于存证"""
        return compute_dict_hash(self.to_dict())


class CapabilityCertificateManager:
    """能力凭证管理器"""
    
    def __init__(self, blockchain: Blockchain):
        self.blockchain = blockchain
        self.certificates: Dict[str, AgentCard] = {}
    
    def register_agent(self, agent_card: AgentCard) -> str:
        """注册智能体并上链存证"""
        # 计算AgentCard哈希
        card_hash = agent_card.compute_hash()
        card_data = agent_card.to_dict()
        card_data["card_hash"] = card_hash
        
        # 添加到待打包队列
        data_hash = self.blockchain.add_data({
            "type": "agent_card",
            "agent_id": agent_card.agent_id,
            "data": card_data
        })
        
        # 立即打包成区块
        block = self.blockchain.mine_block()
        
        agent_card.blockchain_hash = block.hash if block else data_hash
        agent_card.certificate_status = "verified"
        self.certificates[agent_card.agent_id] = agent_card
        
        return agent_card.blockchain_hash
    
    def verify_certificate(self, agent_id: str) -> Optional[AgentCard]:
        """验证智能体证书"""
        if agent_id in self.certificates:
            card = self.certificates[agent_id]
            if card.blockchain_hash:
                # 验证区块链上的记录
                block = self.blockchain.get_block_by_hash(card.blockchain_hash)
                if block:
                    return card
        return None
    
    def get_certificate_score(self, agent_id: str) -> float:
        """
        获取能力证书校验分数 Cert(b)
        返回 0.0-1.0 之间的分数
        """
        card = self.verify_certificate(agent_id)
        if not card:
            return 0.0
        if card.certificate_status == "revoked":
            return 0.0
        if card.certificate_status == "verified":
            # 基于能力数量和有效性计算分数
            capability_score = min(len(card.capabilities) / 10.0, 1.0)
            return capability_score
        return 0.5  # pending状态给中等分数




