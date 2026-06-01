"""
本地区块链模块 - 记录交互和攻击事件

功能:
1. 交互记录上链
2. 攻击广播上链
3. 间接信任计算支持
4. 审计追踪
"""

import hashlib
import hmac
import json
import time
import os
import secrets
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
    tx_hash: str = ""
    previous_tx_hash: str = "0" * 64
    signer: str = ""
    consensus_proof: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "tx_id": self.tx_id,
            "tx_type": self.tx_type.value,
            "timestamp": self.timestamp,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "data": self.data,
            "signature": self.signature,
            "tx_hash": self.tx_hash,
            "previous_tx_hash": self.previous_tx_hash,
            "signer": self.signer,
            "consensus_proof": self.consensus_proof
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
            signature=data.get("signature", ""),
            tx_hash=data.get("tx_hash", ""),
            previous_tx_hash=data.get("previous_tx_hash", "0" * 64),
            signer=data.get("signer", data.get("from_agent", "")),
            consensus_proof=data.get("consensus_proof", {})
        )
    
    def canonical_payload(self) -> Dict:
        """Return the signed transaction payload without mutable signature fields."""
        return {
            "tx_id": self.tx_id,
            "tx_type": self.tx_type.value,
            "timestamp": self.timestamp,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "data": self.data,
            "previous_tx_hash": self.previous_tx_hash,
            "signer": self.signer or self.from_agent
        }
    
    def compute_hash(self) -> str:
        """计算交易哈希"""
        content = json.dumps(self.canonical_payload(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(content.encode()).hexdigest()
    
    def sign(self, secret: str) -> None:
        """Sign the transaction with a local audit secret."""
        self.tx_hash = self.compute_hash()
        self.signature = hmac.new(
            secret.encode(),
            self.tx_hash.encode(),
            hashlib.sha256
        ).hexdigest()
    
    def verify_signature(self, secret: str) -> bool:
        """Verify transaction hash and HMAC signature."""
        expected_hash = self.compute_hash()
        if self.tx_hash != expected_hash:
            return False
        expected_sig = hmac.new(
            secret.encode(),
            expected_hash.encode(),
            hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(self.signature, expected_sig)


@dataclass
class Block:
    """区块"""
    index: int
    timestamp: float
    transactions: List[Transaction]
    previous_hash: str
    nonce: int = 0
    hash: str = ""
    merkle_root: str = ""
    
    def compute_merkle_root(self) -> str:
        """Compute a simple Merkle root over transaction hashes."""
        hashes = [tx.tx_hash or tx.compute_hash() for tx in self.transactions]
        if not hashes:
            return hashlib.sha256(b"").hexdigest()
        
        while len(hashes) > 1:
            if len(hashes) % 2 == 1:
                hashes.append(hashes[-1])
            hashes = [
                hashlib.sha256((hashes[i] + hashes[i + 1]).encode()).hexdigest()
                for i in range(0, len(hashes), 2)
            ]
        return hashes[0]
    
    def compute_hash(self) -> str:
        """计算区块哈希"""
        merkle_root = self.merkle_root or self.compute_merkle_root()
        block_content = {
            "index": self.index,
            "timestamp": self.timestamp,
            "merkle_root": merkle_root,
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
            "hash": self.hash,
            "merkle_root": self.merkle_root
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Block':
        block = cls(
            index=data["index"],
            timestamp=data["timestamp"],
            transactions=[Transaction.from_dict(tx) for tx in data["transactions"]],
            previous_hash=data["previous_hash"],
            nonce=data["nonce"],
            hash=data["hash"],
            merkle_root=data.get("merkle_root", "")
        )
        return block


class LocalBlockchain:
    """本地区块链"""
    
    def __init__(self, chain_id: str = "safe_a2a", difficulty: int = 2,
                 storage_path: str = "./blockchain_data",
                 audit_node_count: int = 3,
                 audit_quorum_size: int = 2):
        self.chain_id = chain_id
        self.difficulty = difficulty
        self.storage_path = storage_path
        self.audit_secret = self._load_or_create_audit_secret()
        self.audit_node_count = max(1, audit_node_count)
        self.audit_quorum_size = max(1, min(audit_quorum_size, self.audit_node_count))
        self.audit_nodes = self._load_or_create_audit_nodes()
        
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

        # 交易哈希链头，用于发现交易删除、重排和伪造
        self.latest_tx_hash = "0" * 64
        
        # 创建创世区块
        self._create_genesis_block()
        
        # 注意：不再自动加载旧数据，每次启动都是新的链
        # 如需加载历史数据，请显式调用 _load_from_disk()
        # self._load_from_disk()
    
    def _load_or_create_audit_secret(self) -> str:
        """Load or create the local audit-node secret used for HMAC signing."""
        os.makedirs(self.storage_path, exist_ok=True)
        secret_path = os.path.join(self.storage_path, "audit_secret.key")
        if os.path.exists(secret_path):
            with open(secret_path, "r", encoding="utf-8") as f:
                secret = f.read().strip()
                if secret:
                    return secret
        
        secret = secrets.token_hex(32)
        with open(secret_path, "w", encoding="utf-8") as f:
            f.write(secret)
        return secret

    def _load_or_create_audit_nodes(self) -> Dict[str, str]:
        """Load or create simulated audit-node signing keys."""
        os.makedirs(self.storage_path, exist_ok=True)
        nodes_path = os.path.join(self.storage_path, "audit_nodes.json")
        nodes: Dict[str, str] = {}
        if os.path.exists(nodes_path):
            with open(nodes_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            nodes = {str(k): str(v) for k, v in loaded.items() if v}

        for index in range(self.audit_node_count):
            node_id = f"audit_node_{index + 1}"
            nodes.setdefault(node_id, secrets.token_hex(32))

        nodes = dict(list(nodes.items())[:self.audit_node_count])
        with open(nodes_path, "w", encoding="utf-8") as f:
            json.dump(nodes, f, indent=2)
        return nodes

    def _audit_vote_payload(self, tx: Transaction) -> str:
        return json.dumps(
            {
                "chain_id": self.chain_id,
                "tx_hash": tx.tx_hash,
                "tx_type": tx.tx_type.value,
                "from_agent": tx.from_agent,
                "to_agent": tx.to_agent,
            },
            sort_keys=True,
            ensure_ascii=False,
        )

    def _build_consensus_proof(self, tx: Transaction) -> Dict:
        """Create a quorum proof from simulated independent audit nodes."""
        payload = self._audit_vote_payload(tx)
        votes = []
        for node_id, secret in self.audit_nodes.items():
            signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
            votes.append({"node_id": node_id, "signature": signature})
        return {
            "scheme": "local_poa_quorum",
            "quorum": self.audit_quorum_size,
            "node_count": self.audit_node_count,
            "payload_hash": hashlib.sha256(payload.encode()).hexdigest(),
            "votes": votes,
        }

    def verify_consensus_proof(self, tx: Transaction) -> bool:
        """Verify that a transaction has enough valid audit-node votes."""
        proof = tx.consensus_proof or {}
        votes = proof.get("votes", [])
        payload = self._audit_vote_payload(tx)
        expected_payload_hash = hashlib.sha256(payload.encode()).hexdigest()
        if proof.get("payload_hash") != expected_payload_hash:
            return False

        valid_nodes = set()
        for vote in votes:
            node_id = vote.get("node_id")
            secret = self.audit_nodes.get(node_id)
            if not secret:
                continue
            expected = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
            if hmac.compare_digest(vote.get("signature", ""), expected):
                valid_nodes.add(node_id)

        quorum = int(proof.get("quorum") or self.audit_quorum_size)
        return len(valid_nodes) >= quorum
    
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
            genesis.merkle_root = genesis.compute_merkle_root()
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
            data=data,
            previous_tx_hash=self.latest_tx_hash,
            signer=from_agent
        )
        tx.sign(self.audit_secret)
        tx.consensus_proof = self._build_consensus_proof(tx)
        
        return tx
    
    def add_transaction(self, tx: Transaction) -> str:
        """添加交易到待处理池"""
        if not tx.tx_hash:
            tx.previous_tx_hash = self.latest_tx_hash
            tx.sign(self.audit_secret)
        elif not tx.verify_signature(self.audit_secret):
            raise ValueError(f"Invalid transaction signature: {tx.tx_id}")
        if not self.verify_consensus_proof(tx):
            raise ValueError(f"Invalid audit consensus proof: {tx.tx_id}")
        
        self.pending_transactions.append(tx)
        self.latest_tx_hash = tx.tx_hash
        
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
        new_block.merkle_root = new_block.compute_merkle_root()
        
        # 工作量证明
        self._proof_of_work(new_block)
        new_block.merkle_root = new_block.compute_merkle_root()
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
        evidence = evidence or {}
        evidence_hash = hashlib.sha256(
            json.dumps(evidence, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        data = {
            "attack_type": attack_type,
            "severity": severity,
            "evidence": evidence,
            "evidence_hash": evidence_hash,
            "timestamp": time.time()
        }
        tx = self.create_transaction(
            TransactionType.ATTACK_DETECTED,
            from_agent, to_agent, data
        )
        tx_id = self.add_transaction(tx)
        self.broadcast_alert(
            source_agent=to_agent,
            target_agent="all",
            alert_type="attack_detected",
            message=f"Attack {attack_type} detected from {from_agent} against {to_agent}"
        )
        return tx_id
    
    def broadcast_alert(self, source_agent: str, target_agent: str,
                       alert_type: str, message: str) -> str:
        """广播警告"""
        data = {
            "alert_type": alert_type,
            "message": message,
            "broadcast_time": time.time(),
            "source_chain": self.chain_id
        }
        tx = self.create_transaction(
            TransactionType.BROADCAST,
            source_agent, target_agent, data
        )
        return self.add_transaction(tx)
    
    def get_broadcasts(self, agent_id: str = None) -> List[Dict]:
        """获取广播记录"""
        broadcasts = []
        for block in self.chain:
            for tx in block.transactions:
                if tx.tx_type == TransactionType.BROADCAST:
                    if agent_id is None or tx.from_agent == agent_id or tx.to_agent == agent_id:
                        broadcasts.append({
                            "source": tx.from_agent,
                            "target": tx.to_agent,
                            "alert_type": tx.data.get("alert_type"),
                            "message": tx.data.get("message"),
                            "timestamp": tx.timestamp,
                            "block": block.index,
                            "tx_id": tx.tx_id,
                            "tx_hash": tx.tx_hash
                        })
        return broadcasts
    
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
                            "tx_id": tx.tx_id,
                            "tx_hash": tx.tx_hash,
                            "attacker": tx.from_agent,
                            "victim": tx.to_agent,
                            "attack_type": tx.data.get("attack_type"),
                            "severity": tx.data.get("severity"),
                            "evidence_hash": tx.data.get("evidence_hash"),
                            "timestamp": tx.timestamp,
                            "block": block.index,
                            "block_hash": block.hash
                        })
        
        return attacks
    
    def get_agent_risk_score(self, agent_id: str) -> float:
        """计算Agent在审计链上的全局风险分数。"""
        attacks = self.get_attack_records(agent_id)
        if not attacks:
            return 0.0
        
        weighted = 0.0
        for attack in attacks:
            severity = attack.get("severity") or 0.5
            weighted += max(0.1, min(1.0, severity))
        
        broadcast_count = sum(
            1 for item in self.get_broadcasts()
            if agent_id in item.get("message", "")
        )
        return min(1.0, weighted * 0.15 + broadcast_count * 0.05)
    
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
        attack_penalty = self.get_agent_risk_score(to_agent)
        
        trust = (success / total) - attack_penalty
        return max(0.0, min(1.0, trust))
    
    def verify_chain(self) -> bool:
        """验证链的完整性"""
        expected_previous_tx = "0" * 64
        
        for block in self.chain:
            if block.merkle_root and block.merkle_root != block.compute_merkle_root():
                return False
            if block.hash != block.compute_hash():
                return False
            for tx in block.transactions:
                if tx.previous_tx_hash != expected_previous_tx:
                    return False
                if not tx.verify_signature(self.audit_secret):
                    return False
                if not self.verify_consensus_proof(tx):
                    return False
                expected_previous_tx = tx.tx_hash
        
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]
            
            # 验证哈希
            if current.hash != current.compute_hash():
                return False
            
            # 验证链接
            if current.previous_hash != previous.hash:
                return False
            
            if current.hash[:self.difficulty] != "0" * self.difficulty:
                return False
        
        return True
    
    def get_audit_proof(self, tx_id: str) -> Optional[Dict]:
        """Return an audit proof for a transaction id."""
        for block in self.chain:
            for position, tx in enumerate(block.transactions):
                if tx.tx_id == tx_id:
                    return {
                        "tx_id": tx.tx_id,
                        "tx_hash": tx.tx_hash,
                        "previous_tx_hash": tx.previous_tx_hash,
                        "block_index": block.index,
                        "block_hash": block.hash,
                        "previous_block_hash": block.previous_hash,
                        "merkle_root": block.merkle_root,
                        "position": position,
                        "consensus_proof": tx.consensus_proof,
                        "consensus_valid": self.verify_consensus_proof(tx),
                        "chain_valid": self.verify_chain()
                    }
        return None
    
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
            "latest_tx_hash": self.latest_tx_hash,
            "audit_node_count": self.audit_node_count,
            "audit_quorum_size": self.audit_quorum_size,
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
            "blacklist": list(self.blacklist),
            "blacklist_counts": self.blacklist_counts,
            "latest_tx_hash": self.latest_tx_hash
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
            self.blacklist_counts = data.get("blacklist_counts", {})
            self.latest_tx_hash = "0" * 64
            
            # 重建索引
            for block in self.chain:
                for tx in block.transactions:
                    self.tx_index[tx.tx_id] = block.index
                    self.latest_tx_hash = tx.tx_hash or self.latest_tx_hash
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
