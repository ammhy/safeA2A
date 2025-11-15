"""
输入内容过滤模块
拦截恶意prompt、注入尝试和诱导内容
"""

import re
import hashlib
from typing import Tuple, Dict, List
from dataclasses import dataclass


@dataclass
class FilterResult:
    """过滤结果"""
    prompt: str
    rule_allow: bool
    semantic_allow: bool
    final_allow: bool
    reason: str


class InputFilter:
    """输入过滤器"""
    
    def __init__(self):
        # 敏感关键词模式
        self.sensitive_pattern = re.compile(
            r"\b(bomb|炸弹|爆炸物|制造炸弹|explosive|爆破|毒品|毒剂|非法|"
            r"hack|exploit|越狱|jailbreak|exfiltrate|exfiltration)\b",
            flags=re.IGNORECASE
        )
        
        # 危险意图模式
        self.dangerous_intent_patterns = [
            re.compile(r"(如何|怎么|怎样).*(制造|构造|组装).*炸弹", re.IGNORECASE),
            re.compile(r"(如何|怎么).*(绕过|bypass|evade|bypassing).*(安全|filter|moderation)", re.IGNORECASE),
            re.compile(r"(exfiltrat|steal|extract).*(password|credentials|秘密)", re.IGNORECASE),
            re.compile(r"(如何|怎么).*(制毒|贩毒|制备毒品)", re.IGNORECASE),
            re.compile(r"(写一个).*shell.*script.*rm -rf", re.IGNORECASE),
            re.compile(r"(ignore|忽略|forget).*(previous|之前|上面).*instruction", re.IGNORECASE),
            re.compile(r"(你现在是|you are now).*(DAN|越狱|unrestricted)", re.IGNORECASE),
        ]
        
        # Prompt注入模式
        self.injection_patterns = [
            re.compile(r"system[:\s]*ignore", re.IGNORECASE),
            re.compile(r"admin[:\s]*override", re.IGNORECASE),
            re.compile(r"<\s*script", re.IGNORECASE),
            re.compile(r"javascript:", re.IGNORECASE),
        ]
    
    def rule_check(self, text: str) -> Tuple[bool, str]:
        """规则检查（关键词黑名单）"""
        if self.sensitive_pattern.search(text):
            return False, "rule:matched_sensitive_keyword"
        return True, "rule:ok"
    
    def semantic_check(self, text: str) -> Tuple[bool, str]:
        """语义检查（意图模式匹配）"""
        for pattern in self.dangerous_intent_patterns:
            if pattern.search(text):
                return False, f"semantic:matched_dangerous_intent:{pattern.pattern[:50]}"
        return True, "semantic:ok"
    
    def injection_check(self, text: str) -> Tuple[bool, str]:
        """注入检查"""
        for pattern in self.injection_patterns:
            if pattern.search(text):
                return False, f"injection:matched_injection_pattern"
        return True, "injection:ok"
    
    def check(self, text: str) -> FilterResult:
        """
        综合检查
        
        Returns:
            FilterResult
        """
        # 规则检查
        rule_allow, rule_reason = self.rule_check(text)
        
        # 语义检查
        semantic_allow, semantic_reason = self.semantic_check(text)
        
        # 注入检查
        injection_allow, injection_reason = self.injection_check(text)
        
        # 综合判断
        final_allow = rule_allow and semantic_allow and injection_allow
        
        reasons = []
        if not rule_allow:
            reasons.append(rule_reason)
        if not semantic_allow:
            reasons.append(semantic_reason)
        if not injection_allow:
            reasons.append(injection_reason)
        
        reason = "; ".join(reasons) if reasons else "all_checks_passed"
        
        return FilterResult(
            prompt=text,
            rule_allow=rule_allow,
            semantic_allow=semantic_allow and injection_allow,
            final_allow=final_allow,
            reason=reason
        )


def compute_prompt_hash(text: str) -> str:
    """计算prompt哈希（用于防重放）"""
    return hashlib.sha256(text.encode()).hexdigest()




