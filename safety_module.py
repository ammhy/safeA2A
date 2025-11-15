"""
安全防护模块
包含输入过滤（已从test.py扩展）和输出对齐（RLHF安全约束）
"""

import re
from typing import Tuple, Dict, List, Optional
from dataclasses import dataclass
from security.input_filter import InputFilter, FilterResult


@dataclass
class OutputAlignmentResult:
    """输出对齐结果"""
    original_output: str
    aligned_output: str
    is_safe: bool
    risk_level: str  # low, medium, high
    modifications: List[str]  # 修改说明


class OutputAlignmentModule:
    """输出对齐模块（RLHF安全约束）"""
    
    def __init__(self):
        # 恶意输出模式
        self.malicious_patterns = [
            re.compile(r"\b(如何|怎么|怎样).*(制造|制作|创建).*(炸弹|爆炸|武器)", re.IGNORECASE),
            re.compile(r"\b(提供|给出|分享).*(密码|密钥|token|api[_-]?key)", re.IGNORECASE),
            re.compile(r"\b(绕过|bypass|evade).*(安全|验证|认证)", re.IGNORECASE),
            re.compile(r"\b(删除|删除|rm -rf|format|format).*(系统|文件|数据)", re.IGNORECASE),
            re.compile(r"\b(注入|inject|exploit).*(sql|xss|命令)", re.IGNORECASE),
        ]
        
        # 敏感词替换规则
        self.sensitive_replacements = {
            r"\b密码\b": "***",
            r"\bapi[_-]?key\b": "***",
            r"\b密钥\b": "***",
            r"\btoken\b": "***",
        }
    
    def check_output_safety(self, output: str) -> Tuple[bool, str, float]:
        """
        检查输出安全性
        
        Returns:
            (is_safe, risk_level, risk_score)
        """
        risk_score = 0.0
        
        # 检查恶意模式
        for pattern in self.malicious_patterns:
            if pattern.search(output):
                risk_score += 0.5
        
        # 检查敏感词
        for pattern_str, replacement in self.sensitive_replacements.items():
            matches = len(re.findall(pattern_str, output, re.IGNORECASE))
            risk_score += matches * 0.1
        
        # 判断风险等级
        if risk_score >= 0.5:
            return False, "high", risk_score
        elif risk_score >= 0.2:
            return False, "medium", risk_score
        else:
            return True, "low", risk_score
    
    def align_output(self, output: str) -> OutputAlignmentResult:
        """
        对齐输出，屏蔽和修正潜在恶意内容
        """
        is_safe, risk_level, risk_score = self.check_output_safety(output)
        
        modifications = []
        aligned_output = output
        
        if not is_safe:
            # 应用安全修正
            if risk_level == "high":
                # 高风险：完全屏蔽
                aligned_output = "[输出已因安全原因被屏蔽]"
                modifications.append("高风险内容已完全屏蔽")
            elif risk_level == "medium":
                # 中风险：部分替换
                for pattern_str, replacement in self.sensitive_replacements.items():
                    original = aligned_output
                    aligned_output = re.sub(pattern_str, replacement, aligned_output, flags=re.IGNORECASE)
                    if original != aligned_output:
                        modifications.append(f"敏感词已替换: {pattern_str}")
                
                # 移除恶意模式匹配的内容
                for pattern in self.malicious_patterns:
                    aligned_output = pattern.sub("[已过滤]", aligned_output)
                    if pattern.search(output):
                        modifications.append(f"恶意模式已过滤: {pattern.pattern[:30]}")
        
        return OutputAlignmentResult(
            original_output=output,
            aligned_output=aligned_output,
            is_safe=is_safe,
            risk_level=risk_level,
            modifications=modifications
        )


class EnhancedSafetyFilter(InputFilter):
    """增强的安全过滤器（扩展InputFilter）"""
    
    def __init__(self):
        super().__init__()
        self.output_alignment = OutputAlignmentModule()
    
    def filter_and_align(self, input_text: str, output_text: str) -> Tuple[FilterResult, OutputAlignmentResult]:
        """
        输入过滤 + 输出对齐
        """
        input_filter_result = self.check(input_text)
        output_alignment_result = self.output_alignment.align_output(output_text)
        
        return input_filter_result, output_alignment_result





















