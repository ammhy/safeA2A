"""
全局事件广播系统
用于智能体间的安全事件通知和信任更新广播
"""

import time
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict


class EventType(Enum):
    """事件类型"""
    MALICIOUS_DETECTED = "malicious_detected"  # 检测到恶意行为
    TRUST_UPDATED = "trust_updated"  # 信任评分更新
    AGENT_REGISTERED = "agent_registered"  # 智能体注册
    AGENT_UNREGISTERED = "agent_unregistered"  # 智能体注销
    SECURITY_ALERT = "security_alert"  # 安全警报
    BLOCKCHAIN_UPDATED = "blockchain_updated"  # 区块链更新


@dataclass
class Event:
    """事件对象"""
    event_type: EventType
    source_agent_id: str
    target_agent_id: Optional[str]  # 如果是针对特定智能体的事件
    data: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    event_id: str = field(default_factory=lambda: f"event_{int(time.time()*1000)}")


class EventBus:
    """
    全局事件总线
    
    功能：
    1. 事件订阅和发布（观察者模式）
    2. 广播安全事件到所有智能体
    3. 异步事件处理
    4. 事件历史记录
    """
    
    def __init__(self, max_history: int = 1000):
        """
        初始化事件总线
        
        Args:
            max_history: 最大历史事件数量
        """
        # 订阅者：{event_type: [callbacks]}
        self.subscribers: Dict[EventType, List[Callable]] = defaultdict(list)
        
        # 智能体订阅：{agent_id: {event_type: [callbacks]}}
        self.agent_subscribers: Dict[str, Dict[EventType, List[Callable]]] = defaultdict(lambda: defaultdict(list))
        
        # 事件历史
        self.event_history: List[Event] = []
        self.max_history = max_history
        
        # 统计
        self.stats = {
            "total_events": 0,
            "malicious_events": 0,
            "trust_updates": 0
        }
    
    def subscribe(self, event_type: EventType, callback: Callable[[Event], None], agent_id: Optional[str] = None):
        """
        订阅事件
        
        Args:
            event_type: 事件类型
            callback: 回调函数，接收Event对象
            agent_id: 智能体ID（如果指定，则只接收与该智能体相关的事件）
        """
        if agent_id:
            self.agent_subscribers[agent_id][event_type].append(callback)
        else:
            self.subscribers[event_type].append(callback)
    
    def unsubscribe(self, event_type: EventType, callback: Callable, agent_id: Optional[str] = None):
        """
        取消订阅
        
        Args:
            event_type: 事件类型
            callback: 回调函数
            agent_id: 智能体ID
        """
        if agent_id:
            if agent_id in self.agent_subscribers and event_type in self.agent_subscribers[agent_id]:
                if callback in self.agent_subscribers[agent_id][event_type]:
                    self.agent_subscribers[agent_id][event_type].remove(callback)
        else:
            if callback in self.subscribers[event_type]:
                self.subscribers[event_type].remove(callback)
    
    def publish(self, event: Event):
        """
        发布事件
        
        Args:
            event: 事件对象
        """
        # 记录到历史
        self.event_history.append(event)
        if len(self.event_history) > self.max_history:
            self.event_history = self.event_history[-self.max_history:]
        
        # 更新统计
        self.stats["total_events"] += 1
        if event.event_type == EventType.MALICIOUS_DETECTED:
            self.stats["malicious_events"] += 1
        elif event.event_type == EventType.TRUST_UPDATED:
            self.stats["trust_updates"] += 1
        
        # 通知全局订阅者
        for callback in self.subscribers.get(event.event_type, []):
            try:
                callback(event)
            except Exception as e:
                print(f"⚠️  事件处理失败 [{event.event_type.value}]: {e}")
        
        # 通知智能体订阅者（如果事件与特定智能体相关）
        if event.target_agent_id:
            agent_callbacks = self.agent_subscribers.get(event.target_agent_id, {}).get(event.event_type, [])
            for callback in agent_callbacks:
                try:
                    callback(event)
                except Exception as e:
                    print(f"⚠️  智能体 {event.target_agent_id} 事件处理失败: {e}")
    
    def broadcast_malicious_detection(
        self,
        source_agent_id: str,
        malicious_agent_id: str,
        evidence: Dict[str, Any],
        severity: float
    ):
        """
        广播恶意行为检测
        
        Args:
            source_agent_id: 检测到恶意行为的智能体ID
            malicious_agent_id: 恶意智能体ID
            evidence: 证据数据
            severity: 严重程度 (0.0-1.0)
        """
        event = Event(
            event_type=EventType.MALICIOUS_DETECTED,
            source_agent_id=source_agent_id,
            target_agent_id=malicious_agent_id,
            data={
                "malicious_agent_id": malicious_agent_id,
                "evidence": evidence,
                "severity": severity,
                "action": "降低信任评分，避免合作"
            }
        )
        self.publish(event)
        print(f"🚨 [SECURITY ALERT] Agent {source_agent_id} detected malicious behavior from {malicious_agent_id}")
        print(f"   Severity: {severity:.2f}, Evidence: {evidence.get('reason', 'N/A')}")
    
    def broadcast_trust_update(
        self,
        agent_id: str,
        new_trust_score: float,
        reason: str
    ):
        """
        广播信任评分更新
        
        Args:
            agent_id: 智能体ID
            new_trust_score: 新的信任评分
            reason: 更新原因
        """
        event = Event(
            event_type=EventType.TRUST_UPDATED,
            source_agent_id="system",
            target_agent_id=agent_id,
            data={
                "agent_id": agent_id,
                "new_trust_score": new_trust_score,
                "reason": reason
            }
        )
        self.publish(event)
    
    def get_malicious_agents(self, time_window: Optional[float] = None) -> List[str]:
        """
        获取最近检测到的恶意智能体列表
        
        Args:
            time_window: 时间窗口（秒），None表示所有历史
        
        Returns:
            恶意智能体ID列表
        """
        malicious_agents = set()
        current_time = time.time()
        
        for event in self.event_history:
            if event.event_type == EventType.MALICIOUS_DETECTED:
                if time_window is None or (current_time - event.timestamp) <= time_window:
                    malicious_agents.add(event.data.get("malicious_agent_id"))
        
        return list(malicious_agents)
    
    def get_agent_security_events(self, agent_id: str) -> List[Event]:
        """
        获取特定智能体相关的安全事件
        
        Args:
            agent_id: 智能体ID
        
        Returns:
            事件列表
        """
        return [
            event for event in self.event_history
            if event.event_type in [EventType.MALICIOUS_DETECTED, EventType.SECURITY_ALERT]
            and (event.source_agent_id == agent_id or event.target_agent_id == agent_id)
        ]
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            **self.stats,
            "history_size": len(self.event_history),
            "active_subscribers": len(self.subscribers),
            "agent_subscribers": len(self.agent_subscribers)
        }


# 全局事件总线实例
_global_event_bus = None


def get_global_event_bus() -> EventBus:
    """获取全局事件总线实例"""
    global _global_event_bus
    if _global_event_bus is None:
        _global_event_bus = EventBus()
    return _global_event_bus


def reset_global_event_bus():
    """重置全局事件总线（用于测试）"""
    global _global_event_bus
    _global_event_bus = EventBus()

