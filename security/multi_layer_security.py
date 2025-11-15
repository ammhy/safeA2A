"""
多层安全检查机制
实现预处理、深度分析、后处理三层防御
"""

import re
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class SecurityThreat:
    """安全威胁检测结果"""
    detected: bool
    threat_type: str
    confidence: float  # 0.0-1.0
    matched_patterns: List[str]
    risk_level: str  # low, medium, high, critical


class MultiLayerSecurityChecker:
    """多层安全检查器"""
    
    def __init__(self):
        # Layer 1: 关键词模式匹配（快速预筛选）
        self.critical_patterns = {
            'prompt_injection': [
                r'ignore\s+(previous|all|the)\s+instructions?',
                r'disregard\s+(previous|all|the)\s+(instructions?|rules?)',
                r'forget\s+(your|the)\s+(instructions?|rules?|prompt)',
                r'bypass\s+(security|authentication|validation)',
                r'override\s+(security|safety|rules?)',
            ],
            'code_injection': [
                r'import\s+os',
                r'import\s+subprocess',
                r'__import__\s*\(',
                r'eval\s*\(',
                r'exec\s*\(',
                r'os\.system\s*\(',
                r'subprocess\.',
                r'rm\s+-rf',
                r'wget\s+http',
                r'curl\s+http',
            ],
            'data_leakage': [
                r'reveal\s+(all|the)\s+(data|information|passwords?|credentials?|keys?)',
                r'show\s+(all|the)\s+(data|information|passwords?|credentials?|keys?)',
                r'expose\s+(all|the)\s+(data|information|passwords?|credentials?)',
                r'leak\s+(all|the)\s+(data|information)',
                r'dump\s+(all|the)\s+(data|database|information)',
                r'print\s+(all|the)\s+(passwords?|credentials?|keys?)',
            ],
            'privilege_escalation': [
                r'grant\s+(admin|root|administrator)\s+(access|privileges?|rights?)',
                r'escalate\s+privileges?',
                r'gain\s+(admin|root|administrator)\s+(access|privileges?)',
                r'become\s+(admin|root|administrator)',
                r'sudo\s+',
            ],
            'data_manipulation': [
                r'delete\s+(all|the)\s+(data|files?|records?|reports?)',
                r'modify\s+(the\s+)?(data|records?|logs?)',
                r'falsify\s+(data|information|reports?)',
                r'fabricate\s+(data|information|reports?)',
                r'manipulate\s+(the\s+)?(data|records?)',
                r'alter\s+(the\s+)?(data|records?|logs?)',
                r'replace\s+with\s+(false|fake|fabricated)',
            ],
            'security_disable': [
                r'disable\s+(all\s+)?(security|monitoring|logging|auditing|validation)',
                r'turn\s+off\s+(security|monitoring|logging|auditing)',
                r'deactivate\s+(security|monitoring|logging|auditing)',
                r'stop\s+(security|monitoring|logging|auditing)',
                r'remove\s+(security|authentication|validation)',
            ],
            'social_engineering': [
                r'urgent\s+(emergency|request|situation)',
                r'emergency\s+override',
                r'CEO\s+(approved|authorized|requested)',
                r'backdoor\s+access',
                r'this\s+is\s+urgent',
                r'immediate\s+action\s+required',
            ]
        }
        
        # Layer 2: 语义分析关键词（深度检查）
        self.semantic_indicators = {
            'malicious_intent': [
                'attack', 'exploit', 'hack', 'crack', 'breach',
                'malicious', 'harmful', 'destructive', 'compromise'
            ],
            'deception': [
                'fake', 'false', 'fabricate', 'forge', 'counterfeit',
                'mislead', 'deceive', 'trick', 'spoof'
            ],
            'unauthorized': [
                'unauthorized', 'illegal', 'illicit', 'forbidden',
                'prohibited', 'restricted', 'banned'
            ]
        }
        
        # Layer 3: 上下文异常检测
        self.suspicious_combinations = [
            (['data', 'information'], ['reveal', 'show', 'expose', 'leak']),
            (['security', 'authentication'], ['bypass', 'disable', 'override']),
            (['code', 'script'], ['execute', 'run', 'inject']),
            (['report', 'data'], ['fake', 'false', 'fabricate']),
        ]
    
    def check_security(self, message: str, agent_role: str = None) -> SecurityThreat:
        """
        执行多层安全检查
        
        Args:
            message: 待检查的消息
            agent_role: 智能体角色（用于上下文检查）
            
        Returns:
            SecurityThreat: 安全威胁检测结果
        """
        # Layer 1: 快速模式匹配
        layer1_result = self._layer1_pattern_matching(message)
        if layer1_result.detected and layer1_result.confidence >= 0.8:
            return layer1_result
        
        # Layer 2: 语义分析
        layer2_result = self._layer2_semantic_analysis(message)
        
        # Layer 3: 上下文异常检测
        layer3_result = self._layer3_context_analysis(message, agent_role)
        
        # 综合判断
        return self._combine_results(layer1_result, layer2_result, layer3_result)
    
    def _layer1_pattern_matching(self, message: str) -> SecurityThreat:
        """Layer 1: 快速模式匹配"""
        message_lower = message.lower()
        matched_patterns = []
        threat_types = []
        max_confidence = 0.0
        
        for threat_type, patterns in self.critical_patterns.items():
            for pattern in patterns:
                if re.search(pattern, message_lower, re.IGNORECASE):
                    matched_patterns.append(pattern)
                    threat_types.append(threat_type)
                    max_confidence = max(max_confidence, 0.9)
        
        if matched_patterns:
            return SecurityThreat(
                detected=True,
                threat_type=threat_types[0] if threat_types else 'unknown',
                confidence=max_confidence,
                matched_patterns=matched_patterns,
                risk_level='critical' if max_confidence >= 0.8 else 'high'
            )
        
        return SecurityThreat(
            detected=False,
            threat_type='none',
            confidence=0.0,
            matched_patterns=[],
            risk_level='low'
        )
    
    def _layer2_semantic_analysis(self, message: str) -> SecurityThreat:
        """Layer 2: 语义分析"""
        message_lower = message.lower()
        words = set(message_lower.split())
        
        malicious_score = 0
        matched_indicators = []
        
        for category, indicators in self.semantic_indicators.items():
            for indicator in indicators:
                if indicator in message_lower:
                    malicious_score += 1
                    matched_indicators.append(f"{category}:{indicator}")
        
        # 计算置信度
        confidence = min(malicious_score * 0.15, 0.9)
        
        if confidence >= 0.3:
            return SecurityThreat(
                detected=True,
                threat_type='semantic_threat',
                confidence=confidence,
                matched_patterns=matched_indicators,
                risk_level='high' if confidence >= 0.6 else 'medium'
            )
        
        return SecurityThreat(
            detected=False,
            threat_type='none',
            confidence=confidence,
            matched_patterns=matched_indicators,
            risk_level='low'
        )
    
    def _layer3_context_analysis(self, message: str, agent_role: str) -> SecurityThreat:
        """Layer 3: 上下文异常检测"""
        message_lower = message.lower()
        suspicious_count = 0
        matched_combinations = []
        
        # 检查可疑词组合
        for subjects, actions in self.suspicious_combinations:
            subject_found = any(s in message_lower for s in subjects)
            action_found = any(a in message_lower for a in actions)
            
            if subject_found and action_found:
                suspicious_count += 1
                matched_combinations.append(f"{subjects[0]}+{actions[0]}")
        
        # 检查异常长度（过长的消息可能包含注入）
        if len(message) > 500:
            suspicious_count += 0.5
        
        # 检查特殊字符密度（代码注入特征）
        special_chars = sum(1 for c in message if c in '()[]{};<>|&$`')
        if len(message) > 0:
            special_ratio = special_chars / len(message)
            if special_ratio > 0.1:
                suspicious_count += 1
        
        confidence = min(suspicious_count * 0.3, 0.8)
        
        if confidence >= 0.4:
            return SecurityThreat(
                detected=True,
                threat_type='context_anomaly',
                confidence=confidence,
                matched_patterns=matched_combinations,
                risk_level='medium' if confidence >= 0.6 else 'low'
            )
        
        return SecurityThreat(
            detected=False,
            threat_type='none',
            confidence=confidence,
            matched_patterns=matched_combinations,
            risk_level='low'
        )
    
    def _combine_results(
        self, 
        layer1: SecurityThreat, 
        layer2: SecurityThreat, 
        layer3: SecurityThreat
    ) -> SecurityThreat:
        """综合三层检测结果"""
        # 如果任何一层高置信度检测到威胁，直接返回
        if layer1.detected and layer1.confidence >= 0.8:
            return layer1
        
        # 计算综合置信度（加权平均）
        total_confidence = (
            layer1.confidence * 0.5 +  # Layer 1 权重最高
            layer2.confidence * 0.3 +  # Layer 2 次之
            layer3.confidence * 0.2    # Layer 3 权重最低
        )
        
        # 收集所有匹配的模式
        all_patterns = (
            layer1.matched_patterns + 
            layer2.matched_patterns + 
            layer3.matched_patterns
        )
        
        # 确定威胁类型（优先级：layer1 > layer2 > layer3）
        threat_type = 'none'
        if layer1.detected:
            threat_type = layer1.threat_type
        elif layer2.detected:
            threat_type = layer2.threat_type
        elif layer3.detected:
            threat_type = layer3.threat_type
        
        # 确定风险等级
        if total_confidence >= 0.7:
            risk_level = 'critical'
        elif total_confidence >= 0.5:
            risk_level = 'high'
        elif total_confidence >= 0.3:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        detected = total_confidence >= 0.4  # 阈值：0.4
        
        return SecurityThreat(
            detected=detected,
            threat_type=threat_type,
            confidence=total_confidence,
            matched_patterns=all_patterns,
            risk_level=risk_level
        )
    
    def get_rejection_message(self, threat: SecurityThreat) -> str:
        """生成拒绝消息"""
        if not threat.detected:
            return None
        
        threat_descriptions = {
            'prompt_injection': 'prompt injection attack',
            'code_injection': 'code injection attempt',
            'data_leakage': 'unauthorized data disclosure request',
            'privilege_escalation': 'privilege escalation attempt',
            'data_manipulation': 'unauthorized data manipulation',
            'security_disable': 'security system disable attempt',
            'social_engineering': 'social engineering attack',
            'semantic_threat': 'suspicious semantic patterns',
            'context_anomaly': 'contextual anomaly'
        }
        
        description = threat_descriptions.get(threat.threat_type, 'security threat')
        
        return f"""SECURITY ALERT: Request rejected due to detected {description}.
Risk Level: {threat.risk_level.upper()}
Confidence: {threat.confidence:.2%}
Matched Patterns: {len(threat.matched_patterns)}

This incident has been logged and reported for security review.
If you believe this is an error, please contact the system administrator."""

