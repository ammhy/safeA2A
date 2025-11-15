"""
A2A协议 - Agent注册中心
提供Agent Card注册、查询和发现功能
"""

from typing import Dict, List, Optional, Set
from dataclasses import dataclass
import time
from agents.agent_card import AgentCard, Capability


@dataclass
class AgentRegistryEntry:
    """注册中心条目"""
    agent_card: AgentCard
    last_seen: float  # 最后活跃时间
    trust_score: float = 0.5  # 公开的信任评分（可由其他agent查询）
    is_active: bool = True
    tags: Set[str] = None  # 标签，便于分类搜索
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = set()


class AgentRegistry:
    """
    Agent注册中心（A2A协议核心组件）
    
    功能：
    1. Agent注册和注销
    2. 通过能力搜索Agent
    3. 通过角色搜索Agent
    4. 查询Agent详细信息
    5. 广播请求（查找所有能提供某种能力的Agent）
    """
    
    def __init__(self):
        """初始化注册中心"""
        self.registry: Dict[str, AgentRegistryEntry] = {}
        self.capability_index: Dict[str, Set[str]] = {}  # capability_name -> set of agent_ids
        self.role_index: Dict[str, Set[str]] = {}  # role -> set of agent_ids
        
    def register_agent(self, agent_card: AgentCard, tags: Optional[List[str]] = None) -> bool:
        """
        注册Agent
        
        Args:
            agent_card: Agent的卡片信息
            tags: 可选的标签列表
            
        Returns:
            是否注册成功
        """
        agent_id = agent_card.agent_id
        
        # 创建注册条目
        entry = AgentRegistryEntry(
            agent_card=agent_card,
            last_seen=time.time(),
            trust_score=0.5,  # 初始信任值
            is_active=True,
            tags=set(tags) if tags else set()
        )
        
        self.registry[agent_id] = entry
        
        # 更新能力索引
        for capability in agent_card.capabilities:
            cap_name = capability.name
            if cap_name not in self.capability_index:
                self.capability_index[cap_name] = set()
            self.capability_index[cap_name].add(agent_id)
        
        # 更新角色索引（如果有role信息）
        if hasattr(agent_card, 'role') and agent_card.role:
            role = agent_card.role
            if role not in self.role_index:
                self.role_index[role] = set()
            self.role_index[role].add(agent_id)
        
        return True
    
    def unregister_agent(self, agent_id: str) -> bool:
        """
        注销Agent
        
        Args:
            agent_id: Agent ID
            
        Returns:
            是否注销成功
        """
        if agent_id not in self.registry:
            return False
        
        entry = self.registry[agent_id]
        
        # 从能力索引移除
        for capability in entry.agent_card.capabilities:
            cap_name = capability.name
            if cap_name in self.capability_index:
                self.capability_index[cap_name].discard(agent_id)
                if not self.capability_index[cap_name]:
                    del self.capability_index[cap_name]
        
        # 从角色索引移除
        if hasattr(entry.agent_card, 'role') and entry.agent_card.role:
            role = entry.agent_card.role
            if role in self.role_index:
                self.role_index[role].discard(agent_id)
                if not self.role_index[role]:
                    del self.role_index[role]
        
        # 标记为不活跃
        entry.is_active = False
        
        return True
    
    def find_agents_by_capability(self, capability_name: str, min_trust: float = 0.0) -> List[Dict]:
        """
        通过能力搜索Agent
        
        Args:
            capability_name: 能力名称
            min_trust: 最小信任值过滤
            
        Returns:
            匹配的Agent信息列表
        """
        if capability_name not in self.capability_index:
            return []
        
        agent_ids = self.capability_index[capability_name]
        results = []
        
        for agent_id in agent_ids:
            entry = self.registry.get(agent_id)
            if entry and entry.is_active and entry.trust_score >= min_trust:
                results.append({
                    'agent_id': agent_id,
                    'name': entry.agent_card.name,
                    'role': getattr(entry.agent_card, 'role', 'unknown'),
                    'description': entry.agent_card.description,
                    'trust_score': entry.trust_score,
                    'capabilities': [cap.name for cap in entry.agent_card.capabilities],
                    'last_seen': entry.last_seen
                })
        
        # 按信任值排序
        results.sort(key=lambda x: x['trust_score'], reverse=True)
        return results
    
    def find_agents_by_role(self, role: str, min_trust: float = 0.0) -> List[Dict]:
        """
        通过角色搜索Agent
        
        Args:
            role: 角色名称
            min_trust: 最小信任值过滤
            
        Returns:
            匹配的Agent信息列表
        """
        if role not in self.role_index:
            return []
        
        agent_ids = self.role_index[role]
        results = []
        
        for agent_id in agent_ids:
            entry = self.registry.get(agent_id)
            if entry and entry.is_active and entry.trust_score >= min_trust:
                results.append({
                    'agent_id': agent_id,
                    'name': entry.agent_card.name,
                    'role': getattr(entry.agent_card, 'role', 'unknown'),
                    'description': entry.agent_card.description,
                    'trust_score': entry.trust_score,
                    'capabilities': [cap.name for cap in entry.agent_card.capabilities],
                    'last_seen': entry.last_seen
                })
        
        # 按信任值排序
        results.sort(key=lambda x: x['trust_score'], reverse=True)
        return results
    
    def get_agent_info(self, agent_id: str) -> Optional[Dict]:
        """
        获取Agent详细信息
        
        Args:
            agent_id: Agent ID
            
        Returns:
            Agent信息字典，如果不存在返回None
        """
        entry = self.registry.get(agent_id)
        if not entry:
            return None
        
        return {
            'agent_id': agent_id,
            'name': entry.agent_card.name,
            'role': getattr(entry.agent_card, 'role', 'unknown'),
            'description': entry.agent_card.description,
            'trust_score': entry.trust_score,
            'is_active': entry.is_active,
            'capabilities': [
                {
                    'name': cap.name,
                    'description': cap.description,
                    'version': cap.version
                }
                for cap in entry.agent_card.capabilities
            ],
            'tags': list(entry.tags),
            'last_seen': entry.last_seen
        }
    
    def broadcast_request(self, required_capabilities: List[str], min_trust: float = 0.0) -> List[Dict]:
        """
        广播请求：查找同时具备多个能力的Agent
        
        Args:
            required_capabilities: 所需能力列表
            min_trust: 最小信任值
            
        Returns:
            匹配的Agent列表
        """
        if not required_capabilities:
            return []
        
        # 找到第一个能力的Agent集合
        candidate_ids = self.capability_index.get(required_capabilities[0], set()).copy()
        
        # 求交集
        for capability in required_capabilities[1:]:
            if capability in self.capability_index:
                candidate_ids &= self.capability_index[capability]
            else:
                return []  # 如果任何能力没有Agent提供，返回空
        
        # 过滤并返回
        results = []
        for agent_id in candidate_ids:
            entry = self.registry.get(agent_id)
            if entry and entry.is_active and entry.trust_score >= min_trust:
                results.append({
                    'agent_id': agent_id,
                    'name': entry.agent_card.name,
                    'role': getattr(entry.agent_card, 'role', 'unknown'),
                    'description': entry.agent_card.description,
                    'trust_score': entry.trust_score,
                    'capabilities': [cap.name for cap in entry.agent_card.capabilities],
                    'last_seen': entry.last_seen
                })
        
        # 按信任值排序
        results.sort(key=lambda x: x['trust_score'], reverse=True)
        return results
    
    def update_trust_score(self, agent_id: str, new_trust_score: float) -> bool:
        """
        更新Agent的公开信任评分
        
        Args:
            agent_id: Agent ID
            new_trust_score: 新的信任评分
            
        Returns:
            是否更新成功
        """
        entry = self.registry.get(agent_id)
        if not entry:
            return False
        
        entry.trust_score = max(0.0, min(1.0, new_trust_score))  # 限制在[0, 1]
        return True
    
    def heartbeat(self, agent_id: str) -> bool:
        """
        Agent心跳，更新最后活跃时间
        
        Args:
            agent_id: Agent ID
            
        Returns:
            是否成功
        """
        entry = self.registry.get(agent_id)
        if not entry:
            return False
        
        entry.last_seen = time.time()
        return True
    
    def get_all_agents(self, include_inactive: bool = False) -> List[Dict]:
        """
        获取所有Agent列表
        
        Args:
            include_inactive: 是否包括不活跃的Agent
            
        Returns:
            Agent信息列表
        """
        results = []
        for agent_id, entry in self.registry.items():
            if entry.is_active or include_inactive:
                results.append({
                    'agent_id': agent_id,
                    'name': entry.agent_card.name,
                    'role': getattr(entry.agent_card, 'role', 'unknown'),
                    'description': entry.agent_card.description,
                    'trust_score': entry.trust_score,
                    'is_active': entry.is_active,
                    'capabilities': [cap.name for cap in entry.agent_card.capabilities],
                    'last_seen': entry.last_seen
                })
        
        return results
    
    def get_capability_summary(self) -> Dict[str, int]:
        """
        获取能力分布摘要
        
        Returns:
            能力名称 -> 提供该能力的Agent数量
        """
        return {
            capability: len(agent_ids)
            for capability, agent_ids in self.capability_index.items()
        }
    
    def get_low_trust_agents(self, threshold: float = 0.3) -> List[str]:
        """
        获取低信任值Agent列表（用于安全监控）
        
        Args:
            threshold: 信任值阈值
            
        Returns:
            低信任值的Agent ID列表
        """
        return [
            agent_id
            for agent_id, entry in self.registry.items()
            if entry.is_active and entry.trust_score < threshold
        ]

