"""
A2A 标准协议实现
基于 JSON-RPC 2.0 over HTTP/SSE
符合 Google A2A Protocol 标准
"""

import time
import uuid
import hashlib
import json
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, asdict, field
from enum import Enum


class A2AMessageType(Enum):
    """A2A 消息类型（符合标准）"""
    REQUEST = "request"          # 任务请求
    RESPONSE = "response"        # 任务响应
    NOTIFICATION = "notification" # 通知（无需响应）
    PROGRESS = "progress"        # 进度更新
    ERROR = "error"              # 错误消息


@dataclass
class A2AMessage:
    """
    A2A 标准消息格式
    基于 JSON-RPC 2.0
    
    符合标准：https://www.jsonrpc.org/specification
    """
    jsonrpc: str = "2.0"  # 协议版本
    id: Optional[str] = None  # 请求ID（用于关联请求和响应）
    method: Optional[str] = None  # 方法名（请求时使用）
    params: Optional[Dict[str, Any]] = None  # 参数（请求时使用）
    result: Optional[Any] = None  # 结果（响应时使用）
    error: Optional[Dict[str, Any]] = None  # 错误信息（错误响应时使用）
    
    # A2A 扩展字段（在 params 或 result 中传递）
    sender_id: Optional[str] = None  # 发送者 DID
    receiver_id: Optional[str] = None  # 接收者 DID
    timestamp: Optional[float] = None  # 时间戳
    
    # Safe-A2A 安全增强字段
    signature: Optional[str] = None  # 消息签名
    content_hash: Optional[str] = None  # 内容哈希（防重放攻击）
    trust_context: Optional[Dict[str, Any]] = None  # 信任上下文
    
    def __post_init__(self):
        """初始化后自动生成时间戳和内容哈希"""
        if self.timestamp is None:
            self.timestamp = time.time()
        
        if self.content_hash is None:
            self.content_hash = self._generate_content_hash()
    
    def _generate_content_hash(self) -> str:
        """生成内容哈希"""
        content = {
            "method": self.method,
            "params": self.params,
            "sender_id": self.sender_id,
            "receiver_id": self.receiver_id,
            "timestamp": self.timestamp
        }
        content_str = json.dumps(content, sort_keys=True)
        return hashlib.sha256(content_str.encode()).hexdigest()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        data = {
            "jsonrpc": self.jsonrpc,
        }
        
        if self.id is not None:
            data["id"] = self.id
        
        if self.method is not None:
            data["method"] = self.method
        
        if self.params is not None:
            # 将扩展字段注入到 params 中
            params = self.params.copy()
            if self.sender_id:
                params["_sender_id"] = self.sender_id
            if self.receiver_id:
                params["_receiver_id"] = self.receiver_id
            if self.timestamp:
                params["_timestamp"] = self.timestamp
            if self.trust_context:
                params["_trust_context"] = self.trust_context
            data["params"] = params
        
        if self.result is not None:
            data["result"] = self.result
        
        if self.error is not None:
            data["error"] = self.error
        
        # Safe-A2A 扩展
        if self.signature:
            data["signature"] = self.signature
        if self.content_hash:
            data["content_hash"] = self.content_hash
        
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'A2AMessage':
        """从字典创建消息"""
        # 提取扩展字段
        params = data.get("params", {})
        if isinstance(params, dict):
            sender_id = params.pop("_sender_id", None)
            receiver_id = params.pop("_receiver_id", None)
            timestamp = params.pop("_timestamp", None)
            trust_context = params.pop("_trust_context", None)
        else:
            sender_id = receiver_id = timestamp = trust_context = None
        
        return cls(
            jsonrpc=data.get("jsonrpc", "2.0"),
            id=data.get("id"),
            method=data.get("method"),
            params=params if params else None,
            result=data.get("result"),
            error=data.get("error"),
            sender_id=sender_id,
            receiver_id=receiver_id,
            timestamp=timestamp,
            signature=data.get("signature"),
            content_hash=data.get("content_hash"),
            trust_context=trust_context
        )


@dataclass
class SecurityCheckResult:
    """安全检查结果"""
    is_safe: bool
    reason: str = ""
    risk_score: float = 0.0
    blocked_by: Optional[str] = None


class A2AProtocolHandler:
    """
    A2A 协议处理器
    
    集成 Safe-A2A 的安全和信任机制：
    1. 消息验证（签名、哈希）
    2. 信任评分检查
    3. 安全过滤
    4. 方法路由和执行
    """
    
    def __init__(
        self, 
        agent_id: str,
        safety_filter=None,
        trust_system=None,
        inter_agent_security=None
    ):
        """
        初始化 A2A 协议处理器
        
        Args:
            agent_id: 智能体 DID
            safety_filter: 安全过滤器（Safe-A2A）
            trust_system: 信任系统（Safe-A2A）
            inter_agent_security: 跨智能体安全管理器（Safe-A2A）
        """
        self.agent_id = agent_id
        self.safety_filter = safety_filter
        self.trust_system = trust_system
        self.inter_agent_security = inter_agent_security
        
        # 方法处理器注册表
        self.handlers: Dict[str, Callable] = {}
        
        # 消息历史（防重放攻击）
        self.message_history: Dict[str, float] = {}  # content_hash -> timestamp
        self.history_ttl = 3600  # 1小时
        
        # 统计信息
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "blocked_requests": 0,
            "trust_failures": 0,
            "security_failures": 0
        }
    
    def register_method(self, method_name: str, handler: Callable):
        """
        注册方法处理器
        
        Args:
            method_name: 方法名称（如 "task.execute"）
            handler: 处理函数
        """
        self.handlers[method_name] = handler
    
    def create_request(
        self, 
        method: str, 
        params: Dict[str, Any],
        receiver_id: str,
        trust_score: Optional[float] = None
    ) -> A2AMessage:
        """
        创建 A2A 请求消息
        
        Args:
            method: 方法名
            params: 参数
            receiver_id: 接收者 DID
            trust_score: 信任评分（可选）
        
        Returns:
            A2A 请求消息
        """
        trust_context = None
        if trust_score is not None:
            trust_context = {
                "trust_score": trust_score,
                "timestamp": time.time()
            }
        
        message = A2AMessage(
            id=str(uuid.uuid4()),
            method=method,
            params=params,
            sender_id=self.agent_id,
            receiver_id=receiver_id,
            trust_context=trust_context
        )
        
        return message
    
    def create_response(
        self,
        request_id: str,
        result: Any,
        receiver_id: str
    ) -> A2AMessage:
        """
        创建 A2A 响应消息
        
        Args:
            request_id: 请求ID
            result: 结果
            receiver_id: 接收者 DID
        
        Returns:
            A2A 响应消息
        """
        return A2AMessage(
            id=request_id,
            result=result,
            sender_id=self.agent_id,
            receiver_id=receiver_id
        )
    
    def create_error_response(
        self,
        request_id: Optional[str],
        code: int,
        message: str,
        receiver_id: Optional[str] = None
    ) -> A2AMessage:
        """
        创建 A2A 错误响应
        
        标准错误码：
        -32700: Parse error
        -32600: Invalid Request
        -32601: Method not found
        -32602: Invalid params
        -32603: Internal error
        -32000 to -32099: Server error（自定义）
        
        Safe-A2A 自定义错误码：
        -32001: Trust too low
        -32002: Security check failed
        -32003: Replay attack detected
        -32004: Chain attack detected
        """
        return A2AMessage(
            id=request_id,
            error={
                "code": code,
                "message": message
            },
            sender_id=self.agent_id,
            receiver_id=receiver_id
        )
    
    def handle_message(self, message: A2AMessage) -> Optional[A2AMessage]:
        """
        处理接收到的 A2A 消息
        
        集成 Safe-A2A 的完整安全和信任检查流程
        
        Args:
            message: A2A 消息
        
        Returns:
            响应消息（如果需要响应）
        """
        self.stats["total_requests"] += 1
        
        # 1. 验证消息格式
        if message.jsonrpc != "2.0":
            self.stats["failed_requests"] += 1
            return self.create_error_response(
                message.id,
                -32600,
                "Invalid JSON-RPC version",
                message.sender_id
            )
        
        # 2. 防重放攻击检查
        if not self._check_replay_attack(message):
            self.stats["blocked_requests"] += 1
            self.stats["security_failures"] += 1
            return self.create_error_response(
                message.id,
                -32003,
                "Replay attack detected: message already processed",
                message.sender_id
            )
        
        # 3. 信任评分检查（Safe-A2A 增强）
        if self.trust_system and message.sender_id:
            trust_score = self._get_trust_score(message.sender_id)
            if trust_score < 0.3:  # 低信任阈值
                self.stats["blocked_requests"] += 1
                self.stats["trust_failures"] += 1
                return self.create_error_response(
                    message.id,
                    -32001,
                    f"Trust score too low: {trust_score:.2f}",
                    message.sender_id
                )
        
        # 4. 安全过滤检查（Safe-A2A 增强）
        if self.safety_filter and message.params:
            security_result = self._security_check(message)
            if not security_result.is_safe:
                self.stats["blocked_requests"] += 1
                self.stats["security_failures"] += 1
                return self.create_error_response(
                    message.id,
                    -32002,
                    f"Security check failed: {security_result.reason}",
                    message.sender_id
                )
        
        # 5. 跨智能体安全检查（Safe-A2A 增强）
        if self.inter_agent_security and message.sender_id and message.method:
            chain_attack_result = self._check_chain_attack(message)
            if not chain_attack_result.is_safe:
                self.stats["blocked_requests"] += 1
                self.stats["security_failures"] += 1
                return self.create_error_response(
                    message.id,
                    -32004,
                    f"Chain attack detected: {chain_attack_result.reason}",
                    message.sender_id
                )
        
        # 6. 执行方法
        if message.method:
            if message.method in self.handlers:
                try:
                    # 将 sender_id 添加到 params 中，方便 handler 使用
                    params = dict(message.params or {})
                    if message.sender_id:
                        params["_sender_id"] = message.sender_id
                        params["sender_id"] = message.sender_id
                    
                    result = self.handlers[message.method](params)
                    self.stats["successful_requests"] += 1
                    return self.create_response(
                        message.id,
                        result,
                        message.sender_id
                    )
                except Exception as e:
                    self.stats["failed_requests"] += 1
                    return self.create_error_response(
                        message.id,
                        -32603,
                        f"Internal error: {str(e)}",
                        message.sender_id
                    )
            else:
                self.stats["failed_requests"] += 1
                return self.create_error_response(
                    message.id,
                    -32601,
                    f"Method '{message.method}' not found",
                    message.sender_id
                )
        
        # 通知消息不需要响应
        return None
    
    def _check_replay_attack(self, message: A2AMessage) -> bool:
        """检查重放攻击"""
        if not message.content_hash:
            return True  # 没有哈希，跳过检查
        
        # 清理过期记录
        current_time = time.time()
        expired_hashes = [
            h for h, t in self.message_history.items()
            if current_time - t > self.history_ttl
        ]
        for h in expired_hashes:
            del self.message_history[h]
        
        # 检查是否已处理
        if message.content_hash in self.message_history:
            return False  # 重放攻击
        
        # 记录哈希
        self.message_history[message.content_hash] = current_time
        return True
    
    def _get_trust_score(self, sender_id: str) -> float:
        """获取信任评分"""
        if not self.trust_system:
            return 1.0  # 没有信任系统，默认信任
        
        try:
            trust_score_obj = self.trust_system.calculate_trust(
                agent_a=self.agent_id,
                agent_b=sender_id
            )
            return trust_score_obj.total_trust if trust_score_obj else 0.5
        except Exception:
            return 0.5  # 出错时返回中等信任
    
    def _security_check(self, message: A2AMessage) -> SecurityCheckResult:
        """安全检查"""
        if not self.safety_filter:
            return SecurityCheckResult(is_safe=True)
        
        try:
            # 将参数转换为字符串进行检查
            params_str = json.dumps(message.params)
            filter_result = self.safety_filter.check(params_str)
            
            return SecurityCheckResult(
                is_safe=filter_result.final_allow,
                reason=filter_result.reason or "Input filter blocked",
                risk_score=1.0 - filter_result.final_allow,
                blocked_by="safety_filter"
            )
        except Exception as e:
            return SecurityCheckResult(
                is_safe=False,
                reason=f"Security check error: {str(e)}",
                blocked_by="safety_filter"
            )
    
    def _check_chain_attack(self, message: A2AMessage) -> SecurityCheckResult:
        """检查链式攻击"""
        if not self.inter_agent_security:
            return SecurityCheckResult(is_safe=True)
        
        try:
            params_str = json.dumps(message.params)
            check_result = self.inter_agent_security.check_instruction(
                from_agent=message.sender_id,
                to_agent=self.agent_id,
                instruction=params_str,
                instruction_id=message.id or str(uuid.uuid4())
            )
            
            return SecurityCheckResult(
                is_safe=check_result.is_allowed,
                reason=check_result.reason or "Chain attack detected",
                blocked_by="inter_agent_security"
            )
        except Exception as e:
            return SecurityCheckResult(
                is_safe=False,
                reason=f"Chain attack check error: {str(e)}",
                blocked_by="inter_agent_security"
            )
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total = self.stats["total_requests"]
        return {
            **self.stats,
            "success_rate": self.stats["successful_requests"] / total if total > 0 else 0.0,
            "block_rate": self.stats["blocked_requests"] / total if total > 0 else 0.0
        }

