"""
Merkle树实现
用于批量存证优化
"""

import hashlib
from typing import List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class MerkleNode:
    """Merkle树节点"""
    hash: str
    left: Optional['MerkleNode'] = None
    right: Optional['MerkleNode'] = None


class MerkleTree:
    """Merkle树"""
    
    def __init__(self, data_hashes: List[str]):
        """
        构建Merkle树
        
        Args:
            data_hashes: 数据哈希列表
        """
        self.leaves = data_hashes
        self.root = self._build_tree(data_hashes)
    
    def _build_tree(self, hashes: List[str]) -> Optional[MerkleNode]:
        """递归构建Merkle树"""
        if not hashes:
            return None
        
        if len(hashes) == 1:
            return MerkleNode(hash=hashes[0])
        
        # 构建当前层节点
        nodes = [MerkleNode(hash=h) for h in hashes]
        
        # 递归构建上层
        while len(nodes) > 1:
            next_level = []
            for i in range(0, len(nodes), 2):
                left = nodes[i]
                right = nodes[i + 1] if i + 1 < len(nodes) else nodes[i]  # 如果是奇数，复制最后一个
                
                # 计算父节点哈希
                combined = left.hash + right.hash
                parent_hash = hashlib.sha256(combined.encode()).hexdigest()
                parent = MerkleNode(hash=parent_hash, left=left, right=right)
                next_level.append(parent)
            
            nodes = next_level
        
        return nodes[0]
    
    def get_root(self) -> str:
        """获取Merkle根哈希"""
        return self.root.hash if self.root else ""
    
    def get_proof(self, leaf_hash: str) -> List[Tuple[str, str]]:
        """
        获取指定叶子节点的Merkle证明路径
        
        Args:
            leaf_hash: 叶子节点哈希
        
        Returns:
            证明路径列表，每个元素为 (hash, position)
            position为 'left' 或 'right'
        """
        if leaf_hash not in self.leaves:
            return []
        
        proof = []
        index = self.leaves.index(leaf_hash)
        hashes = self.leaves[:]
        
        while len(hashes) > 1:
            # 找到当前节点的兄弟节点
            if index % 2 == 0:
                # 当前是左节点，兄弟在右边
                sibling_index = index + 1
                position = 'right'
            else:
                # 当前是右节点，兄弟在左边
                sibling_index = index - 1
                position = 'left'
            
            if sibling_index < len(hashes):
                proof.append((hashes[sibling_index], position))
            
            # 构建上一层
            next_level = []
            for i in range(0, len(hashes), 2):
                if i + 1 < len(hashes):
                    combined = hashes[i] + hashes[i + 1]
                else:
                    combined = hashes[i] + hashes[i]
                next_level.append(hashlib.sha256(combined.encode()).hexdigest())
            
            hashes = next_level
            index = index // 2
        
        return proof
    
    @staticmethod
    def verify_proof(leaf_hash: str, proof: List[Tuple[str, str]], root_hash: str) -> bool:
        """
        验证Merkle证明
        
        Args:
            leaf_hash: 叶子节点哈希
            proof: 证明路径
            root_hash: 根哈希
        
        Returns:
            是否验证通过
        """
        current_hash = leaf_hash
        
        for sibling_hash, position in proof:
            if position == 'left':
                combined = sibling_hash + current_hash
            else:
                combined = current_hash + sibling_hash
            
            current_hash = hashlib.sha256(combined.encode()).hexdigest()
        
        return current_hash == root_hash




