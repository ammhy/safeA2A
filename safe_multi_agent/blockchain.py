"""
本地区块链模块 - 记录交互和攻击事件

功能:
1. 交互记录上链
2. 攻击广播上链
3. 间接信任计算支持
4. 审计追踪
"""

import hashlib
import json
import time
import os
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any
from enum import Enum


class TransactionType(Enum):
    """交易类型"""
    INTERACTION = "interaction"          # 普通交互
    ATTACK_DETECTED = "attack_detected"  # 检测到攻击
    TRUST_UPDATE = "trust_update"        # 信任更新
    BROADCAST = "broadcast"              # 广播消息
    AGENT_REGISTER = "agent_register"    # Agent注册
    BLACKLIST = "blacklist"              # 拉黑


@dataclass
class Transaction:
    """交易/事件"""
    tx_id: str
    tx_type: TransactionType
    timestamp: float
    from_agent: str
    to_agent: str
    data: Dict
    signature: str = ""
    
    def to_dict(self) -> Dict:
        return {
            "tx_id": self.tx_id,
            "tx_type": self.tx_type.value,
            "timestamp": self.timestamp,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "data": self.data,
            "signature": self.signature
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Transaction':
        return cls(
            tx_id=data["tx_id"],
            tx_type=TransactionType(data["tx_type"]),
            timestamp=data["timestamp"],
            from_agent=data["from_agent"],
            to_agent=data["to_agent"],
            data=data["data"],
            signature=data.get("signature", "")
        )
    
    def compute_hash(self) -> str:
        """计算交易哈希"""
        content = f"{self.tx_type.value}{self.timestamp}{self.from_agent}{self.to_agent}{json.dumps(self.data, sort_keys=True)}"
        return hashlib.sha256(content.encode()).hexdigest()


@dataclass
class Block:
    """区块"""
    index: int
    timestamp: float
    transactions: List[Transaction]
    previous_hash: str
    nonce: int = 0
    hash: str = ""
    
    def compute_hash(self) -> str:
        """计算区块哈希"""
        block_content = {
            "index": self.index,
            "timestamp": self.timestamp,
            "transactions": [tx.to_dict() for tx in self.transactions],
            "previous_hash": self.previous_hash,
            "nonce": self.nonce
        }
        return hashlib.sha256(json.dumps(block_content, sort_keys=True).encode()).hexdigest()
    
    def to_dict(self) -> Dict:
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "transactions": [tx.to_dict() for tx in self.transactions],
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "hash": self.hash
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Block':
        block = cls(
            index=data["index"],
            timestamp=data["timestamp"],
            transactions=[Transaction.from_dict(tx) for tx in data["transactions"]],
            previous_hash=data["previous_hash"],
            nonce=data["nonce"],
            hash=data["hash"]
        )
        return block


class LocalBlockchain:
    """本地区块链"""
    
    def __init__(self, chain_id: str = "safe_a2a", difficulty: int = 2,
                 storage_path: str = "./blockchain_data"):
        self.chain_id = chain_id
        self.difficulty = difficulty
        self.storage_path = storage_path
        
        # 区块链
        self.chain: List[Block] = []
        
        # 待处理交易池
        self.pending_transactions: List[Transaction] = []
        
        # 交易索引: {tx_id: block_index}
        self.tx_index: Dict[str, int] = {}
        
        # Agent交易索引: {agent_id: [tx_ids]}
        self.agent_tx_index: Dict[str, List[str]] = {}
        
        # 黑名单
        self.blacklist: set = set()
        
        # 黑名单计数（需要多次攻击才正式加入黑名单）
        self.blacklist_counts: Dict[str, int] = {}
        
        # 创建创世区块
        self._create_genesis_block()
        
        # 注意：不再自动加载旧数据，每次启动都是新的链
        # 如需加载历史数据，请显式调用 _load_from_disk()
        # self._load_from_disk()
    
    def _create_genesis_block(self) -> None:
        """创建创世区块"""
        if not self.chain:
            genesis = Block(
                index=0,
                timestamp=time.time(),
                transactions=[],
                previous_hash="0" * 64,
                nonce=0
            )
            genesis.hash = genesis.compute_hash()
            self.chain.append(genesis)
    
    def _proof_of_work(self, block: Block) -> int:
        """工作量证明（简化版）"""
        nonce = 0
        while True:
            block.nonce = nonce
            hash_attempt = block.compute_hash()
            if hash_attempt[:self.difficulty] == "0" * self.difficulty:
                return nonce
            nonce += 1
    
    def create_transaction(self, tx_type: TransactionType, from_agent: str,
                          to_agent: str, data: Dict) -> Transaction:
        """创建交易"""
        tx_id = hashlib.sha256(
            f"{time.time()}{from_agent}{to_agent}{json.dumps(data)}".encode()
        ).hexdigest()[:16]
        
        tx = Transaction(
            tx_id=tx_id,
            tx_type=tx_type,
            timestamp=time.time(),
            from_agent=from_agent,
            to_agent=to_agent,
            data=data
        )
        tx.signature = tx.compute_hash()
        
        return tx
    
    def add_transaction(self, tx: Transaction) -> str:
        """添加交易到待处理池"""
        self.pending_transactions.append(tx)
        
        # 更新Agent索引
        for agent in [tx.from_agent, tx.to_agent]:
            if agent not in self.agent_tx_index:
                self.agent_tx_index[agent] = []
            self.agent_tx_index[agent].append(tx.tx_id)
        
        return tx.tx_id
    
    def mine_block(self) -> Optional[Block]:
        """挖掘新区块"""
        if not self.pending_transactions:
            return None
        
        last_block = self.chain[-1]
        
        new_block = Block(
            index=len(self.chain),
            timestamp=time.time(),
            transactions=self.pending_transactions.copy(),
            previous_hash=last_block.hash
        )
        
        # 工作量证明
        self._proof_of_work(new_block)
        new_block.hash = new_block.compute_hash()
        
        # 添加到链
        self.chain.append(new_block)
        
        # 更新交易索引
        for tx in new_block.transactions:
            self.tx_index[tx.tx_id] = new_block.index
        
        # 清空待处理池
        self.pending_transactions = []
        
        # 保存到磁盘
        self._save_to_disk()
        
        return new_block
    
    def record_interaction(self, from_agent: str, to_agent: str,
                          success: bool, message_hash: str = "",
                          metadata: Dict = None) -> str:
        """记录交互"""
        data = {
            "success": success,
            "message_hash": message_hash,
            "metadata": metadata or {}
        }
        tx = self.create_transaction(
            TransactionType.INTERACTION,
            from_agent, to_agent, data
        )
        return self.add_transaction(tx)
    
    def record_attack(self, from_agent: str, to_agent: str,
                     attack_type: str, severity: float,
                     evidence: Dict = None) -> str:
        """记录攻击事件"""
        data = {
            "attack_type": attack_type,
            "severity": severity,
            "evidence": evidence or {},
            "timestamp": time.time()
        }
        tx = self.create_transaction(
            TransactionType.ATTACK_DETECTED,
            from_agent, to_agent, data
        )
        return self.add_transaction(tx)
    
    def broadcast_alert(self, source_agent: str, target_agent: str,
                       alert_type: str, message: str) -> str:
        """广播警告"""
        data = {
            "alert_type": alert_type,
            "message": message,
            "broadcast_time": time.time()
        }
        tx = self.create_transaction(
            TransactionType.BROADCAST,
            source_agent, target_agent, data
        )
        return self.add_transaction(tx)
    
    def add_to_blacklist(self, agent_id: str, reason: str,
                        reported_by: str) -> str:
        """添加到黑名单（需要多次攻击确认）"""
        # 计数该Agent的攻击次数
        if agent_id not in self.blacklist_counts:
            self.blacklist_counts[agent_id] = 0
        self.blacklist_counts[agent_id] += 1
        
        # 只有攻击次数超过阈值才真正加入黑名单（防止误判）
        BLACKLIST_THRESHOLD = 5  # 需要5次攻击才加入黑名单
        if self.blacklist_counts[agent_id] >= BLACKLIST_THRESHOLD:
            self.blacklist.add(agent_id)
        
        data = {
            "blacklisted_agent": agent_id,
            "reason": reason,
            "reported_by": reported_by,
            "attack_count": self.blacklist_counts[agent_id]
        }
        tx = self.create_transaction(
            TransactionType.BLACKLIST,
            reported_by, agent_id, data
        )
        return self.add_transaction(tx)
    
    def is_blacklisted(self, agent_id: str) -> bool:
        """检查是否在黑名单"""
        return agent_id in self.blacklist
    
    def get_agent_history(self, agent_id: str) -> List[Transaction]:
        """获取Agent的交易历史"""
        tx_ids = self.agent_tx_index.get(agent_id, [])
        transactions = []
        
        for block in self.chain:
            for tx in block.transactions:
                if tx.tx_id in tx_ids:
                    transactions.append(tx)
        
        return transactions
    
    def get_agent_interactions(self, agent_id: str) -> List[Dict]:
        """获取Agent的交互记录（用于间接信任计算）"""
        history = self.get_agent_history(agent_id)
        interactions = []
        
        for tx in history:
            if tx.tx_type == TransactionType.INTERACTION:
                interactions.append({
                    "from": tx.from_agent,
                    "to": tx.to_agent,
                    "success": tx.data.get("success", True),
                    "timestamp": tx.timestamp
                })
        
        return interactions
    
    def get_attack_records(self, agent_id: str = None) -> List[Dict]:
        """获取攻击记录"""
        attacks = []
        
        for block in self.chain:
            for tx in block.transactions:
                if tx.tx_type == TransactionType.ATTACK_DETECTED:
                    if agent_id is None or tx.from_agent == agent_id:
                        attacks.append({
                            "attacker": tx.from_agent,
                            "victim": tx.to_agent,
                            "attack_type": tx.data.get("attack_type"),
                            "severity": tx.data.get("severity"),
                            "timestamp": tx.timestamp,
                            "block": block.index
                        })
        
        return attacks
    
    def calculate_indirect_trust(self, from_agent: str, to_agent: str) -> float:
        """基于区块链记录计算间接信任"""
        # 获取to_agent与其他Agent的交互记录
        interactions = self.get_agent_interactions(to_agent)
        
        if not interactions:
            return 0.5  # 默认信任
        
        # 计算成功率
        total = len(interactions)
        success = sum(1 for i in interactions if i["success"])
        
        # 检查攻击记录
        attacks = self.get_attack_records(to_agent)
        attack_penalty = min(0.5, len(attacks) * 0.1)
        
        trust = (success / total) - attack_penalty
        return max(0.0, min(1.0, trust))
    
    def verify_chain(self) -> bool:
        """验证链的完整性"""
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]
            
            # 验证哈希
            if current.hash != current.compute_hash():
                return False
            
            # 验证链接
            if current.previous_hash != previous.hash:
                return False
        
        return True
    
    def get_statistics(self) -> Dict:
        """获取区块链统计信息"""
        total_txs = sum(len(block.transactions) for block in self.chain)
        tx_types = {}
        
        for block in self.chain:
            for tx in block.transactions:
                tx_type = tx.tx_type.value
                tx_types[tx_type] = tx_types.get(tx_type, 0) + 1
        
        return {
            "chain_id": self.chain_id,
            "block_count": len(self.chain),
            "total_transactions": total_txs,
            "pending_transactions": len(self.pending_transactions),
            "transaction_types": tx_types,
            "blacklist_count": len(self.blacklist),
            "is_valid": self.verify_chain()
        }
    
    def _save_to_disk(self) -> None:
        """保存到磁盘"""
        if not os.path.exists(self.storage_path):
            os.makedirs(self.storage_path)
        
        data = {
            "chain_id": self.chain_id,
            "difficulty": self.difficulty,
            "chain": [block.to_dict() for block in self.chain],
            "blacklist": list(self.blacklist)
        }
        
        filepath = os.path.join(self.storage_path, f"{self.chain_id}.json")
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def _load_from_disk(self) -> None:
        """从磁盘加载"""
        filepath = os.path.join(self.storage_path, f"{self.chain_id}.json")
        
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.chain = [Block.from_dict(b) for b in data.get("chain", [])]
            self.blacklist = set(data.get("blacklist", []))
            
            # 重建索引
            for block in self.chain:
                for tx in block.transactions:
                    self.tx_index[tx.tx_id] = block.index
                    for agent in [tx.from_agent, tx.to_agent]:
                        if agent not in self.agent_tx_index:
                            self.agent_tx_index[agent] = []
                        self.agent_tx_index[agent].append(tx.tx_id)
    
    def export_for_visualization(self) -> Dict:
        """导出可视化数据"""
        nodes = set()
        edges = []
        
        for block in self.chain:
            for tx in block.transactions:
                nodes.add(tx.from_agent)
                nodes.add(tx.to_agent)
                
                edge_type = "normal"
                if tx.tx_type == TransactionType.ATTACK_DETECTED:
                    edge_type = "attack"
                elif tx.tx_type == TransactionType.BLACKLIST:
                    edge_type = "blacklist"
                
                edges.append({
                    "source": tx.from_agent,
                    "target": tx.to_agent,
                    "type": edge_type,
                    "timestamp": tx.timestamp
                })
        
        return {
            "nodes": [{"id": n, "blacklisted": n in self.blacklist} for n in nodes],
            "edges": edges
        }


# 测试
if __name__ == "__main__":
    # 创建区块链
    bc = LocalBlockchain("test_chain", difficulty=2)
    
    # 记录交互
    bc.record_interaction("agent_a", "agent_b", success=True)
    bc.record_interaction("agent_a", "agent_c", success=True)
    bc.record_interaction("attacker", "agent_a", success=False)
    
    # 记录攻击
    bc.record_attack("attacker", "agent_a", "prompt_injection", 0.8)
    
    # 广播
    bc.broadcast_alert("agent_a", "all", "attack_warning", "Detected attack from attacker")
    
    # 拉黑
    bc.add_to_blacklist("attacker", "Repeated attacks", "agent_a")
    
    # 挖矿
    block = bc.mine_block()
    print(f"Mined block {block.index} with {len(block.transactions)} transactions")
    
    # 统计
    stats = bc.get_statistics()
    print(f"\nStatistics: {json.dumps(stats, indent=2)}")
    
    # 验证
    print(f"\nChain valid: {bc.verify_chain()}")
    
    # 间接信任
    trust = bc.calculate_indirect_trust("agent_b", "agent_a")
    print(f"\nIndirect trust (b->a): {trust}")
