"""
简化的区块链实现
用于本地存储和验证
"""

import time
import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from pathlib import Path

from .merkle import MerkleTree
from utils.hash_utils import compute_dict_hash


@dataclass
class Block:
    """区块"""
    index: int
    timestamp: float
    data: Dict[str, Any]
    previous_hash: str
    hash: str
    merkle_root: Optional[str] = None
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return asdict(self)


class Blockchain:
    """简化的区块链"""
    
    def __init__(self, storage_path: Optional[str] = None):
        """
        初始化区块链
        
        Args:
            storage_path: 存储路径（JSON文件）
        """
        self.chain: List[Block] = []
        self.pending_data: List[Dict] = []  # 待打包数据
        self.storage_path = storage_path
        
        # 【修复】先尝试加载，如果没有历史数据才创建创世区块
        # 这样可以避免每次运行都创建新的创世区块，导致时间戳不一致
        if storage_path and Path(storage_path).exists():
            self._load_chain()
        
        # 如果加载后链为空（文件不存在或为空），才创建创世区块
        if not self.chain:
            self._create_genesis_block()
    
    def _create_genesis_block(self):
        """创建创世区块"""
        genesis_block = Block(
            index=0,
            timestamp=time.time(),
            data={"message": "Genesis Block"},
            previous_hash="0",
            hash="",
            merkle_root=""
        )
        genesis_block.hash = self._compute_block_hash(genesis_block)
        self.chain.append(genesis_block)
    
    def _compute_block_hash(self, block: Block) -> str:
        """计算区块哈希"""
        block_dict = {
            "index": block.index,
            "timestamp": block.timestamp,
            "data": block.data,
            "previous_hash": block.previous_hash,
            "merkle_root": block.merkle_root
        }
        return compute_dict_hash(block_dict)
    
    def add_data(self, data: Dict[str, Any]) -> str:
        """
        添加数据到待打包队列
        
        Returns:
            数据哈希
        """
        data_hash = compute_dict_hash(data)
        data_with_hash = {**data, "hash": data_hash, "timestamp": time.time()}
        self.pending_data.append(data_with_hash)
        return data_hash
    
    def mine_block(self) -> Optional[Block]:
        """
        挖矿：将待打包数据打包成新区块
        
        Returns:
            新区块，如果没有待打包数据则返回None
        """
        if not self.pending_data:
            return None
        
        # 计算Merkle根
        data_hashes = [d["hash"] for d in self.pending_data]
        merkle_tree = MerkleTree(data_hashes)
        merkle_root = merkle_tree.get_root()
        
        # 创建新区块
        last_block = self.chain[-1]
        new_block = Block(
            index=len(self.chain),
            timestamp=time.time(),
            data={"transactions": self.pending_data, "count": len(self.pending_data)},
            previous_hash=last_block.hash,
            hash="",
            merkle_root=merkle_root
        )
        new_block.hash = self._compute_block_hash(new_block)
        
        # 添加到链
        self.chain.append(new_block)
        self.pending_data = []  # 清空待打包数据
        
        # 保存到文件
        if self.storage_path:
            self._save_chain()
        
        return new_block
    
    def get_block(self, index: int) -> Optional[Block]:
        """根据索引获取区块"""
        if 0 <= index < len(self.chain):
            return self.chain[index]
        return None
    
    def get_block_by_hash(self, block_hash: str) -> Optional[Block]:
        """根据哈希获取区块"""
        for block in self.chain:
            if block.hash == block_hash:
                return block
        return None
    
    def verify_chain(self) -> bool:
        """验证整个区块链的完整性"""
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]
            
            # 验证哈希
            if current_block.hash != self._compute_block_hash(current_block):
                return False
            
            # 验证链接
            if current_block.previous_hash != previous_block.hash:
                return False
        
        return True
    
    def store_interaction(self, interaction_data: Dict) -> str:
        """存储交互数据到区块链"""
        # 添加交互数据到待打包队列
        data_hash = self.add_data({
            "type": "interaction",
            "data": interaction_data,
            "timestamp": time.time()
        })
        
        # 立即打包成区块
        block = self.mine_block()
        return block.hash if block else data_hash
    
    def store_security_event(
        self,
        agent_id: str,
        event_type: str,
        data: Dict,
        severity: int = 5
    ) -> str:
        """
        存储安全事件到区块链
        
        Args:
            agent_id: 智能体ID
            event_type: 事件类型（如 malicious_interaction, attack_detected）
            data: 事件数据
            severity: 严重程度（1-10）
        
        Returns:
            交易哈希
        """
        # 添加安全事件数据到待打包队列
        event_data = {
            "type": "security_event",
            "agent_id": agent_id,
            "event_type": event_type,
            "data": data,
            "severity": severity,
            "timestamp": time.time()
        }
        
        data_hash = self.add_data(event_data)
        
        # 立即打包成区块
        block = self.mine_block()
        return block.hash if block else data_hash
    
    def get_chain_info(self) -> Dict:
        """获取区块链信息"""
        return {
            "length": len(self.chain),
            "latest_block": self.chain[-1].to_dict() if self.chain else None,
            "pending_data_count": len(self.pending_data),
            "is_valid": self.verify_chain()
        }
    
    def _save_chain(self):
        """保存区块链到文件"""
        if not self.storage_path:
            return
        
        # 确保目录存在
        Path(self.storage_path).parent.mkdir(parents=True, exist_ok=True)
        
        chain_data = {
            "chain": [block.to_dict() for block in self.chain],
            "pending_data": self.pending_data
        }
        
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(chain_data, f, indent=2, ensure_ascii=False)
    
    def _load_chain(self):
        """从文件加载区块链"""
        if not self.storage_path or not Path(self.storage_path).exists():
            return
        
        try:
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                chain_data = json.load(f)
            
            # 【修复】加载所有区块包括创世区块，避免哈希不匹配
            self.chain = []
            for block_dict in chain_data["chain"]:
                block = Block(**block_dict)
                self.chain.append(block)
            
            # 加载待打包数据
            self.pending_data = chain_data.get("pending_data", [])
            
        except Exception as e:
            print(f"⚠️  加载区块链失败: {e}")




