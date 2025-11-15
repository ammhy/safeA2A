"""
A2A 服务注册中心
提供智能体服务发现功能
"""

import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict, field


@dataclass
class ServiceRegistration:
    """服务注册信息"""
    # 基本信息
    agent_did: str
    agent_name: str
    service_endpoint: str
    capabilities: List[Dict[str, Any]]
    authentication_methods: List[str]
    
    # Safe-A2A 增强字段
    trust_score: float = 0.5
    reputation_score: float = 0.5
    certificate_status: str = "pending"  # pending/verified/revoked
    
    # 状态信息
    registered_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    status: str = "active"  # active/inactive/suspended
    
    # 统计信息
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    
    def __post_init__(self):
        """初始化默认值"""
        current_time = time.time()
        if self.registered_at == 0:
            self.registered_at = current_time
        if self.last_heartbeat == 0:
            self.last_heartbeat = current_time
    
    def update_stats(self, success: bool):
        """更新统计信息"""
        self.total_requests += 1
        if success:
            self.successful_requests += 1
        else:
            self.failed_requests += 1
    
    def get_success_rate(self) -> float:
        """获取成功率"""
        if self.total_requests == 0:
            return 0.0
        return self.successful_requests / self.total_requests
    
    def is_healthy(self, heartbeat_timeout: float = 300) -> bool:
        """检查服务是否健康（5分钟内有心跳）"""
        return (time.time() - self.last_heartbeat) < heartbeat_timeout


class A2AServiceRegistry:
    """
    A2A 服务注册中心
    
    功能：
    1. 服务注册和注销
    2. 服务发现（按能力、信任评分等）
    3. 健康检查和心跳
    4. 信任评分更新
    """
    
    def __init__(self, heartbeat_timeout: float = 300):
        """
        初始化服务注册中心
        
        Args:
            heartbeat_timeout: 心跳超时时间（秒），默认 5 分钟
        """
        # 服务注册表：DID -> ServiceRegistration
        self.services: Dict[str, ServiceRegistration] = {}
        
        # 能力索引：capability_name -> [DIDs]
        self.capability_index: Dict[str, List[str]] = {}
        
        # 配置
        self.heartbeat_timeout = heartbeat_timeout
        
        # 统计信息
        self.stats = {
            "total_services": 0,
            "active_services": 0,
            "total_discoveries": 0
        }
    
    def register_service(
        self, 
        agent_did: str,
        agent_name: str,
        service_endpoint: str,
        capabilities: List[Dict[str, Any]],
        authentication_methods: List[str],
        trust_score: float = 0.5,
        reputation_score: float = 0.5,
        certificate_status: str = "pending"
    ) -> bool:
        """
        注册服务
        
        Args:
            agent_did: 智能体 DID
            agent_name: 智能体名称
            service_endpoint: 服务端点 URL
            capabilities: 能力列表
            authentication_methods: 认证方法列表
            trust_score: 信任评分
            reputation_score: 声誉评分
            certificate_status: 证书状态
        
        Returns:
            是否成功
        """
        registration = ServiceRegistration(
            agent_did=agent_did,
            agent_name=agent_name,
            service_endpoint=service_endpoint,
            capabilities=capabilities,
            authentication_methods=authentication_methods,
            trust_score=trust_score,
            reputation_score=reputation_score,
            certificate_status=certificate_status
        )
        
        # 如果已存在，保留统计信息
        if agent_did in self.services:
            old_reg = self.services[agent_did]
            registration.total_requests = old_reg.total_requests
            registration.successful_requests = old_reg.successful_requests
            registration.failed_requests = old_reg.failed_requests
        else:
            self.stats["total_services"] += 1
        
        self.services[agent_did] = registration
        
        # 建立能力索引
        for cap in capabilities:
            cap_name = cap.get("operationId") or cap.get("name")
            if cap_name:
                if cap_name not in self.capability_index:
                    self.capability_index[cap_name] = []
                if agent_did not in self.capability_index[cap_name]:
                    self.capability_index[cap_name].append(agent_did)
        
        # 更新统计
        self._update_stats()
        
        return True
    
    def unregister_service(self, agent_did: str) -> bool:
        """
        注销服务
        
        Args:
            agent_did: 智能体 DID
        
        Returns:
            是否成功
        """
        if agent_did not in self.services:
            return False
        
        service = self.services[agent_did]
        
        # 从能力索引中移除
        for cap in service.capabilities:
            cap_name = cap.get("operationId") or cap.get("name")
            if cap_name and cap_name in self.capability_index:
                if agent_did in self.capability_index[cap_name]:
                    self.capability_index[cap_name].remove(agent_did)
                # 如果该能力没有其他服务提供，删除索引
                if not self.capability_index[cap_name]:
                    del self.capability_index[cap_name]
        
        # 删除服务
        del self.services[agent_did]
        self.stats["total_services"] -= 1
        
        # 更新统计
        self._update_stats()
        
        return True
    
    def discover_by_capability(
        self, 
        capability_name: str,
        min_trust_score: float = 0.0,
        min_reputation_score: float = 0.0,
        certificate_status: Optional[str] = None,
        limit: int = 10
    ) -> List[ServiceRegistration]:
        """
        根据能力发现服务（Safe-A2A 增强：支持信任过滤）
        
        Args:
            capability_name: 能力名称
            min_trust_score: 最低信任评分
            min_reputation_score: 最低声誉评分
            certificate_status: 证书状态过滤
            limit: 返回结果数量限制
        
        Returns:
            符合条件的服务列表（按信任评分降序排序）
        """
        self.stats["total_discoveries"] += 1
        
        if capability_name not in self.capability_index:
            return []
        
        results = []
        for did in self.capability_index[capability_name]:
            service = self.services.get(did)
            if not service:
                continue
            
            # 健康检查
            if service.status != "active" or not service.is_healthy(self.heartbeat_timeout):
                continue
            
            # 信任过滤
            if service.trust_score < min_trust_score:
                continue
            
            if service.reputation_score < min_reputation_score:
                continue
            
            if certificate_status and service.certificate_status != certificate_status:
                continue
            
            results.append(service)
        
        # 按信任评分和声誉评分综合排序
        results.sort(
            key=lambda x: (x.trust_score + x.reputation_score) / 2,
            reverse=True
        )
        
        return results[:limit]
    
    def discover_by_did(self, agent_did: str) -> Optional[ServiceRegistration]:
        """
        根据 DID 查找服务
        
        Args:
            agent_did: 智能体 DID
        
        Returns:
            服务注册信息，如果不存在则返回 None
        """
        return self.services.get(agent_did)
    
    def discover_all(
        self,
        min_trust_score: float = 0.0,
        status: Optional[str] = None
    ) -> List[ServiceRegistration]:
        """
        发现所有服务
        
        Args:
            min_trust_score: 最低信任评分
            status: 状态过滤
        
        Returns:
            服务列表
        """
        results = []
        for service in self.services.values():
            # 信任过滤
            if service.trust_score < min_trust_score:
                continue
            
            # 状态过滤
            if status and service.status != status:
                continue
            
            # 健康检查
            if not service.is_healthy(self.heartbeat_timeout):
                continue
            
            results.append(service)
        
        # 按信任评分排序
        results.sort(key=lambda x: x.trust_score, reverse=True)
        return results
    
    def update_heartbeat(self, agent_did: str) -> bool:
        """
        更新心跳
        
        Args:
            agent_did: 智能体 DID
        
        Returns:
            是否成功
        """
        if agent_did not in self.services:
            return False
        
        self.services[agent_did].last_heartbeat = time.time()
        return True
    
    def update_trust_score(
        self, 
        agent_did: str, 
        trust_score: Optional[float] = None,
        reputation_score: Optional[float] = None
    ) -> bool:
        """
        更新信任评分（Safe-A2A 特有）
        
        Args:
            agent_did: 智能体 DID
            trust_score: 信任评分
            reputation_score: 声誉评分
        
        Returns:
            是否成功
        """
        if agent_did not in self.services:
            return False
        
        if trust_score is not None:
            self.services[agent_did].trust_score = trust_score
        
        if reputation_score is not None:
            self.services[agent_did].reputation_score = reputation_score
        
        return True
    
    def update_service_stats(self, agent_did: str, success: bool) -> bool:
        """
        更新服务统计信息
        
        Args:
            agent_did: 智能体 DID
            success: 是否成功
        
        Returns:
            是否成功
        """
        if agent_did not in self.services:
            return False
        
        self.services[agent_did].update_stats(success)
        return True
    
    def set_service_status(self, agent_did: str, status: str) -> bool:
        """
        设置服务状态
        
        Args:
            agent_did: 智能体 DID
            status: 状态（active/inactive/suspended）
        
        Returns:
            是否成功
        """
        if agent_did not in self.services:
            return False
        
        self.services[agent_did].status = status
        self._update_stats()
        return True
    
    def cleanup_inactive_services(self) -> int:
        """
        清理不活跃的服务
        
        Returns:
            清理的服务数量
        """
        inactive_dids = []
        for did, service in self.services.items():
            if not service.is_healthy(self.heartbeat_timeout):
                inactive_dids.append(did)
        
        for did in inactive_dids:
            self.unregister_service(did)
        
        return len(inactive_dids)
    
    def get_capability_providers(self, capability_name: str) -> List[str]:
        """
        获取提供特定能力的所有服务 DID
        
        Args:
            capability_name: 能力名称
        
        Returns:
            DID 列表
        """
        return self.capability_index.get(capability_name, [])
    
    def list_all_capabilities(self) -> List[str]:
        """列出所有可用能力"""
        return list(self.capability_index.keys())
    
    def get_registry_stats(self) -> Dict[str, Any]:
        """获取注册中心统计信息"""
        return {
            **self.stats,
            "healthy_services": len([
                s for s in self.services.values()
                if s.is_healthy(self.heartbeat_timeout)
            ]),
            "total_capabilities": len(self.capability_index)
        }
    
    def _update_stats(self):
        """更新统计信息"""
        self.stats["active_services"] = len([
            s for s in self.services.values()
            if s.status == "active" and s.is_healthy(self.heartbeat_timeout)
        ])




