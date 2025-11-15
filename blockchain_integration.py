"""
区块链集成接口
支持真实区块链部署（可扩展为以太坊、Hyperledger等）
"""

import hashlib
import json
import time
from typing import Dict, List, Optional, Any
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict


@dataclass
class BlockchainRecord:
    """区块链记录"""
    record_type: str  # agent_card, interaction, merkle_anchor
    data: Dict[str, Any]
    agent_id: str
    timestamp: float
    hash: str
    tx_hash: Optional[str] = None  # 交易哈希
    block_number: Optional[int] = None  # 区块号


class BlockchainProvider(ABC):
    """区块链提供者抽象基类"""
    
    @abstractmethod
    def deploy_contract(self, contract_code: str) -> str:
        """部署智能合约"""
        pass
    
    @abstractmethod
    def store_record(self, record: BlockchainRecord) -> str:
        """存储记录到区块链，返回交易哈希"""
        pass
    
    @abstractmethod
    def verify_record(self, tx_hash: str) -> Optional[BlockchainRecord]:
        """验证记录是否存在"""
        pass
    
    @abstractmethod
    def get_record(self, tx_hash: str) -> Optional[BlockchainRecord]:
        """获取记录"""
        pass
    
    @abstractmethod
    def store_merkle_root(self, merkle_root: str, records: List[str]) -> str:
        """存储Merkle根"""
        pass


class EthereumProviderBase(BlockchainProvider):
    """以太坊区块链提供者（示例实现）"""
    
    def __init__(self, rpc_url: str, private_key: str, contract_address: Optional[str] = None):
        """
        初始化以太坊提供者
        
        Args:
            rpc_url: 以太坊RPC节点URL
            private_key: 私钥（用于签名交易）
            contract_address: 智能合约地址（如果已部署）
        """
        self.rpc_url = rpc_url
        self.private_key = private_key
        self.contract_address = contract_address
        self.web3 = None  # 需要安装web3.py
        
        # 尝试初始化web3
        try:
            from web3 import Web3
            self.web3 = Web3(Web3.HTTPProvider(rpc_url))
            if not self.web3.is_connected():
                raise ConnectionError("无法连接到以太坊节点")
        except ImportError:
            print("警告: web3.py未安装，以太坊功能不可用")
            print("安装: pip install web3")
    
    def deploy_contract(self, contract_code: str) -> str:
        """部署智能合约"""
        if not self.web3:
            raise NotImplementedError("web3未初始化")
        
        # 这里需要实际的合约部署逻辑
        # 示例：返回一个模拟地址
        return "0x" + "0" * 40  # 示例地址
    
    def store_record(self, record: BlockchainRecord) -> str:
        """存储记录到以太坊"""
        if not self.web3:
            # 模拟实现
            return f"0x{hashlib.sha256(json.dumps(asdict(record), sort_keys=True).encode()).hexdigest()[:64]}"
        
        # 实际实现需要使用智能合约
        # 这里提供框架
        # 1. 构建交易
        # 2. 签名交易
        # 3. 发送交易
        # 4. 等待确认
        # 5. 返回交易哈希
        
        # 示例实现
        tx_hash = f"0x{hashlib.sha256(json.dumps(asdict(record), sort_keys=True).encode()).hexdigest()[:64]}"
        return tx_hash
    
    def verify_record(self, tx_hash: str) -> Optional[BlockchainRecord]:
        """验证记录"""
        if not self.web3:
            return None
        
        # 实际实现：从区块链查询交易
        # 这里返回None表示未找到
        return None
    
    def get_record(self, tx_hash: str) -> Optional[BlockchainRecord]:
        """获取记录"""
        return self.verify_record(tx_hash)
    
    def store_merkle_root(self, merkle_root: str, records: List[str]) -> str:
        """存储Merkle根"""
        record = BlockchainRecord(
            record_type="merkle_anchor",
            data={"merkle_root": merkle_root, "record_count": len(records)},
            agent_id="system",
            timestamp=time.time(),
            hash=merkle_root
        )
        return self.store_record(record)


class HyperledgerProvider(BlockchainProvider):
    """Hyperledger Fabric提供者（示例实现）"""
    
    def __init__(self, network_config: str, user_context: str):
        """
        初始化Hyperledger提供者
        
        Args:
            network_config: 网络配置文件路径
            user_context: 用户上下文
        """
        self.network_config = network_config
        self.user_context = user_context
        # 实际实现需要fabric-sdk-py
    
    def deploy_contract(self, contract_code: str) -> str:
        """部署链码"""
        # 实现链码部署逻辑
        return "chaincode_name"
    
    def store_record(self, record: BlockchainRecord) -> str:
        """存储记录到Hyperledger"""
        # 实现交易提交逻辑
        tx_id = f"tx_{hashlib.sha256(json.dumps(asdict(record), sort_keys=True).encode()).hexdigest()[:32]}"
        return tx_id
    
    def verify_record(self, tx_hash: str) -> Optional[BlockchainRecord]:
        """验证记录"""
        # 实现查询逻辑
        return None
    
    def get_record(self, tx_hash: str) -> Optional[BlockchainRecord]:
        """获取记录"""
        return self.verify_record(tx_hash)
    
    def store_merkle_root(self, merkle_root: str, records: List[str]) -> str:
        """存储Merkle根"""
        record = BlockchainRecord(
            record_type="merkle_anchor",
            data={"merkle_root": merkle_root, "record_count": len(records)},
            agent_id="system",
            timestamp=time.time(),
            hash=merkle_root
        )
        return self.store_record(record)


class RealBlockchainInterface:
    """
    真实区块链接口（需要明确配置，默认不连接公共区块链）
    
    注意：
    - 默认情况下，系统使用 BlockchainInterface（本地存储）
    - 此接口需要明确配置区块链提供者
    - 建议仅使用本地节点（如本地以太坊节点 localhost:8545）
    - 不要配置公共区块链RPC节点，避免数据泄露和成本问题
    """
    
    def __init__(self, provider: BlockchainProvider):
        """
        初始化真实区块链接口
        
        Args:
            provider: 区块链提供者（EthereumProvider, HyperledgerProvider等）
                    注意：请确保使用本地节点，不要连接公共区块链
        """
        self.provider = provider
        self.local_cache: Dict[str, BlockchainRecord] = {}  # 本地缓存
        self.merkle_anchors: List[Dict] = []
    
    def store_record(self, record_type: str, data: Dict, agent_id: str) -> str:
        """
        存储记录到区块链
        
        Args:
            record_type: 记录类型
            data: 记录数据
            agent_id: 智能体ID
        
        Returns:
            交易哈希
        """
        # 计算记录哈希
        record_hash = hashlib.sha256(
            json.dumps({**data, "timestamp": time.time()}, sort_keys=True).encode()
        ).hexdigest()
        
        # 创建区块链记录
        record = BlockchainRecord(
            record_type=record_type,
            data=data,
            agent_id=agent_id,
            timestamp=time.time(),
            hash=record_hash
        )
        
        # 存储到区块链
        try:
            tx_hash = self.provider.store_record(record)
            record.tx_hash = tx_hash
        except Exception as e:
            # 如果区块链调用失败，记录到本地缓存
            print(f"警告: 区块链存储失败，使用本地缓存: {e}")
            tx_hash = f"local_{record_hash[:32]}"
            record.tx_hash = tx_hash
        
        # 保存到本地缓存
        self.local_cache[tx_hash] = record
        
        return tx_hash
    
    def verify_record(self, tx_hash: str) -> Optional[Dict]:
        """验证记录是否存在"""
        # 先检查本地缓存
        if tx_hash in self.local_cache:
            return asdict(self.local_cache[tx_hash])
        
        # 从区块链查询
        try:
            record = self.provider.get_record(tx_hash)
            if record:
                self.local_cache[tx_hash] = record
                return asdict(record)
        except Exception as e:
            print(f"警告: 区块链查询失败: {e}")
        
        return None
    
    def store_agent_card(self, agent_card: Dict) -> str:
        """存储AgentCard到区块链"""
        card_hash = hashlib.sha256(
            json.dumps(agent_card, sort_keys=True).encode()
        ).hexdigest()
        
        return self.store_record(
            "agent_card",
            {"card_hash": card_hash, **agent_card},
            agent_card.get("agent_id", "unknown")
        )
    
    def store_interaction(self, interaction: Dict) -> str:
        """存储交互记录到区块链"""
        # 只存储关键摘要，详细数据链下存储
        summary = {
            "task_id": interaction.get("task_id"),
            "from_agent": interaction.get("from_agent"),
            "to_agent": interaction.get("to_agent"),
            "result": interaction.get("result"),
            "timestamp": interaction.get("timestamp"),
            "input_hash": hashlib.sha256(
                interaction.get("task_input", "").encode()
            ).hexdigest(),
            "output_hash": hashlib.sha256(
                interaction.get("task_output", "").encode()
            ).hexdigest()
        }
        return self.store_record(
            "interaction",
            summary,
            interaction.get("from_agent", "unknown")
        )
    
    def compute_merkle_root(self, records: List[str]) -> str:
        """计算Merkle根"""
        if not records:
            return ""
        if len(records) == 1:
            return records[0]
        
        # 简单的二叉树Merkle树构建
        while len(records) > 1:
            next_level = []
            for i in range(0, len(records), 2):
                if i + 1 < len(records):
                    combined = records[i] + records[i + 1]
                else:
                    combined = records[i] + records[i]
                next_level.append(hashlib.sha256(combined.encode()).hexdigest())
            records = next_level
        return records[0]
    
    def periodic_merkle_anchor(self) -> str:
        """周期性Merkle锚定"""
        if not self.local_cache:
            return ""
        
        record_hashes = [r.hash for r in self.local_cache.values()]
        merkle_root = self.compute_merkle_root(record_hashes)
        
        anchor = {
            "merkle_root": merkle_root,
            "timestamp": time.time(),
            "record_count": len(self.local_cache)
        }
        self.merkle_anchors.append(anchor)
        
        # 存储到区块链
        try:
            tx_hash = self.provider.store_merkle_root(merkle_root, record_hashes)
            print(f"Merkle根已上链: {tx_hash}")
        except Exception as e:
            print(f"警告: Merkle根上链失败: {e}")
        
        return merkle_root


# 便捷函数：创建区块链接口
def create_blockchain_interface(
    provider_type: str = "ethereum",
    **kwargs
) -> RealBlockchainInterface:
    """
    创建区块链接口
    
    警告：默认使用本地节点（localhost:8545），不要配置公共区块链RPC！
    
    Args:
        provider_type: 提供者类型 ("ethereum", "hyperledger", "mock")
        **kwargs: 提供者特定参数
            - rpc_url: RPC节点URL（默认: http://localhost:8545，本地节点）
                       ⚠️ 不要使用公共区块链RPC节点！
    
    Returns:
        区块链接口实例
    """
    if provider_type == "ethereum":
        rpc_url = kwargs.get("rpc_url", "http://localhost:8545")
        # 检查是否为公共区块链RPC（简单检查）
        public_rpc_keywords = ["mainnet", "infura.io", "alchemy.com", "public"]
        if any(keyword in rpc_url.lower() for keyword in public_rpc_keywords):
            print("⚠️  警告: 检测到可能使用公共区块链RPC，建议使用本地节点！")
            print(f"   当前RPC: {rpc_url}")
            print("   建议: 使用本地以太坊节点 (http://localhost:8545)")
        
        try:
            from ethereum_provider import EthereumProvider
            provider = EthereumProvider(
                rpc_url=rpc_url,
                private_key=kwargs.get("private_key", ""),
                contract_address=kwargs.get("contract_address"),
                gas_price=kwargs.get("gas_price"),
                gas_limit=kwargs.get("gas_limit", 300000)
            )
        except ImportError:
            # 回退到基础实现
            provider = EthereumProviderBase(
                rpc_url=rpc_url,
                private_key=kwargs.get("private_key", ""),
                contract_address=kwargs.get("contract_address")
            )
    elif provider_type == "hyperledger":
        provider = HyperledgerProvider(
            network_config=kwargs.get("network_config", ""),
            user_context=kwargs.get("user_context", "")
        )
    else:
        # Mock provider（用于测试）
        from agent_card import BlockchainInterface
        return BlockchainInterface()  # 返回简化版
    
    return RealBlockchainInterface(provider)

