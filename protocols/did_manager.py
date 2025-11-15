"""
去中心化身份（DID）管理
符合 W3C DID 标准
Reference: https://www.w3.org/TR/did-core/
"""

import hashlib
import json
import time
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict, field


@dataclass
class DIDDocument:
    """
    DID 文档（W3C 标准）
    
    DID 格式: did:a2a:{method-specific-id}
    示例: did:a2a:0x1234567890abcdef
    """
    # 核心字段（W3C 标准）
    id: str  # DID 标识符
    context: List[str] = field(default_factory=lambda: ["https://www.w3.org/ns/did/v1"])
    
    # 验证方法
    verification_method: Optional[List[Dict[str, Any]]] = None
    
    # 认证方法
    authentication: Optional[List[str]] = None
    
    # 服务端点
    service: Optional[List[Dict[str, Any]]] = None
    
    # Safe-A2A 扩展字段
    trust_metadata: Optional[Dict[str, Any]] = None
    
    # 时间戳
    created: Optional[float] = None
    updated: Optional[float] = None
    
    def __post_init__(self):
        """初始化默认值"""
        if self.created is None:
            self.created = time.time()
        if self.updated is None:
            self.updated = self.created
        if self.trust_metadata is None:
            self.trust_metadata = {
                "trust_score": 0.5,
                "reputation_score": 0.5,
                "interactions_count": 0,
                "certificate_status": "pending"
            }
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = {
            "@context": self.context,
            "id": self.id
        }
        
        if self.verification_method:
            data["verificationMethod"] = self.verification_method
        
        if self.authentication:
            data["authentication"] = self.authentication
        
        if self.service:
            data["service"] = self.service
        
        # Safe-A2A 扩展（使用 x- 前缀）
        if self.trust_metadata:
            data["x-trustMetadata"] = self.trust_metadata
        
        data["created"] = self.created
        data["updated"] = self.updated
        
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DIDDocument':
        """从字典创建 DID 文档"""
        return cls(
            id=data["id"],
            context=data.get("@context", ["https://www.w3.org/ns/did/v1"]),
            verification_method=data.get("verificationMethod"),
            authentication=data.get("authentication"),
            service=data.get("service"),
            trust_metadata=data.get("x-trustMetadata"),
            created=data.get("created"),
            updated=data.get("updated")
        )


class DIDManager:
    """
    DID 管理器
    
    功能：
    1. 创建和管理 DID
    2. 解析 DID 文档
    3. 更新信任元数据
    4. 与区块链集成（可选）
    """
    
    def __init__(self, blockchain_interface=None):
        """
        初始化 DID 管理器
        
        Args:
            blockchain_interface: 区块链接口（可选）
        """
        self.blockchain = blockchain_interface
        self.did_cache: Dict[str, DIDDocument] = {}
    
    def create_did(
        self, 
        agent_id: str,
        public_key: Optional[str] = None,
        service_endpoint: Optional[str] = None
    ) -> str:
        """
        创建 DID
        
        格式: did:a2a:{hash(agent_id)[:16]}
        
        Args:
            agent_id: 智能体 ID
            public_key: 公钥（可选）
            service_endpoint: 服务端点（可选）
        
        Returns:
            DID 字符串
        """
        # 生成 DID
        hash_id = hashlib.sha256(agent_id.encode()).hexdigest()[:16]
        did = f"did:a2a:{hash_id}"
        
        # 验证方法
        verification_method = []
        if public_key:
            verification_method.append({
                "id": f"{did}#keys-1",
                "type": "Ed25519VerificationKey2020",
                "controller": did,
                "publicKeyMultibase": public_key
            })
        
        # 认证方法
        authentication = [f"{did}#keys-1"] if public_key else None
        
        # 服务端点
        service = []
        if service_endpoint:
            service.append({
                "id": f"{did}#agent-service",
                "type": "AgentService",
                "serviceEndpoint": service_endpoint
            })
        
        # 创建 DID 文档
        did_doc = DIDDocument(
            id=did,
            verification_method=verification_method if verification_method else None,
            authentication=authentication,
            service=service if service else None
        )
        
        # 存储到区块链（可选）
        if self.blockchain:
            try:
                self._store_to_blockchain(did, did_doc)
            except Exception as e:
                print(f"Warning: Failed to store DID to blockchain: {e}")
        
        # 缓存
        self.did_cache[did] = did_doc
        
        return did
    
    def resolve_did(self, did: str) -> Optional[DIDDocument]:
        """
        解析 DID，获取 DID 文档
        
        Args:
            did: DID 字符串
        
        Returns:
            DID 文档，如果不存在则返回 None
        """
        # 先查缓存
        if did in self.did_cache:
            return self.did_cache[did]
        
        # 从区块链查询
        if self.blockchain:
            try:
                did_doc = self._get_from_blockchain(did)
                if did_doc:
                    self.did_cache[did] = did_doc
                    return did_doc
            except Exception as e:
                print(f"Warning: Failed to resolve DID from blockchain: {e}")
        
        return None
    
    def update_did_document(
        self,
        did: str,
        verification_method: Optional[List[Dict[str, Any]]] = None,
        authentication: Optional[List[str]] = None,
        service: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        更新 DID 文档
        
        Args:
            did: DID 字符串
            verification_method: 验证方法（可选）
            authentication: 认证方法（可选）
            service: 服务端点（可选）
        
        Returns:
            是否成功
        """
        did_doc = self.resolve_did(did)
        if not did_doc:
            return False
        
        # 更新字段
        if verification_method is not None:
            did_doc.verification_method = verification_method
        if authentication is not None:
            did_doc.authentication = authentication
        if service is not None:
            did_doc.service = service
        
        did_doc.updated = time.time()
        
        # 更新到区块链
        if self.blockchain:
            try:
                self._store_to_blockchain(did, did_doc)
            except Exception as e:
                print(f"Warning: Failed to update DID on blockchain: {e}")
        
        # 更新缓存
        self.did_cache[did] = did_doc
        
        return True
    
    def update_trust_metadata(
        self, 
        did: str, 
        trust_score: Optional[float] = None,
        reputation_score: Optional[float] = None,
        interactions_count: Optional[int] = None,
        certificate_status: Optional[str] = None
    ) -> bool:
        """
        更新信任元数据（Safe-A2A 扩展）
        
        Args:
            did: DID 字符串
            trust_score: 信任评分（0.0-1.0）
            reputation_score: 声誉评分（0.0-1.0）
            interactions_count: 交互次数
            certificate_status: 证书状态
        
        Returns:
            是否成功
        """
        did_doc = self.resolve_did(did)
        if not did_doc or not did_doc.trust_metadata:
            return False
        
        # 更新信任元数据
        if trust_score is not None:
            did_doc.trust_metadata["trust_score"] = trust_score
        if reputation_score is not None:
            did_doc.trust_metadata["reputation_score"] = reputation_score
        if interactions_count is not None:
            did_doc.trust_metadata["interactions_count"] = interactions_count
        if certificate_status is not None:
            did_doc.trust_metadata["certificate_status"] = certificate_status
        
        did_doc.updated = time.time()
        
        # 更新到区块链
        if self.blockchain:
            try:
                self._store_to_blockchain(did, did_doc)
            except Exception as e:
                print(f"Warning: Failed to update trust metadata on blockchain: {e}")
        
        # 更新缓存
        self.did_cache[did] = did_doc
        
        return True
    
    def get_trust_score(self, did: str) -> Optional[float]:
        """
        获取信任评分
        
        Args:
            did: DID 字符串
        
        Returns:
            信任评分，如果不存在则返回 None
        """
        did_doc = self.resolve_did(did)
        if did_doc and did_doc.trust_metadata:
            return did_doc.trust_metadata.get("trust_score")
        return None
    
    def _store_to_blockchain(self, did: str, did_doc: DIDDocument):
        """存储到区块链"""
        if not self.blockchain:
            return
        
        # 将 DID 文档序列化
        did_data = did_doc.to_dict()
        
        # 存储到区块链
        self.blockchain.add_data({
            "type": "did_document",
            "did": did,
            "document": did_data,
            "timestamp": time.time()
        })
    
    def _get_from_blockchain(self, did: str) -> Optional[DIDDocument]:
        """从区块链获取"""
        if not self.blockchain:
            return None
        
        # 这里需要实现具体的查询逻辑
        # 简化实现：遍历区块查找
        try:
            for block in self.blockchain.chain:
                if block.data.get("type") == "did_document" and block.data.get("did") == did:
                    return DIDDocument.from_dict(block.data["document"])
        except Exception:
            pass
        
        return None
    
    def list_all_dids(self) -> List[str]:
        """列出所有 DID"""
        return list(self.did_cache.keys())
    
    def export_did_document(self, did: str, format: str = "json") -> Optional[str]:
        """
        导出 DID 文档
        
        Args:
            did: DID 字符串
            format: 导出格式（json）
        
        Returns:
            序列化的 DID 文档
        """
        did_doc = self.resolve_did(did)
        if not did_doc:
            return None
        
        if format == "json":
            return json.dumps(did_doc.to_dict(), indent=2)
        
        return None




