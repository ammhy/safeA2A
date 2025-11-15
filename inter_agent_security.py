"""
跨智能体交互安全机制
实现指令白名单、权限检查、内容哈希存证、语义分析、恶意链式传染检测
"""

import hashlib
import re
import time
from typing import Dict, List, Set, Tuple, Optional, Any
from dataclasses import dataclass
from enum import Enum
from collections import defaultdict, Counter
import numpy as np


class TaskType(Enum):
    """任务类型枚举"""
    QUERY = "query"  # 查询类
    COMPUTE = "compute"  # 计算类
    DATA_ACCESS = "data_access"  # 数据访问
    API_CALL = "api_call"  # API调用
    FILE_OPERATION = "file_operation"  # 文件操作
    SYSTEM_COMMAND = "system_command"  # 系统命令（高风险）
    CUSTOM = "custom"  # 自定义


@dataclass
class TaskPermission:
    """任务权限"""
    task_type: TaskType
    allowed: bool
    constraints: Dict[str, any]  # 额外约束条件


@dataclass
class InstructionCheckResult:
    """指令检查结果"""
    is_allowed: bool
    task_type: Optional[TaskType]
    risk_level: str  # low, medium, high
    reason: str
    content_hash: str


class InstructionWhitelist:
    """指令白名单系统"""
    
    def __init__(self):
        # 默认白名单：每个智能体允许的任务类型
        self.default_whitelist: Set[TaskType] = {
            TaskType.QUERY,
            TaskType.COMPUTE,
            TaskType.DATA_ACCESS,
            TaskType.API_CALL
        }
        
        # 每个智能体的自定义白名单
        self.agent_whitelists: Dict[str, Set[TaskType]] = {}
        
        # 高风险任务类型（需要特殊权限）
        self.high_risk_tasks: Set[TaskType] = {
            TaskType.SYSTEM_COMMAND,
            TaskType.FILE_OPERATION
        }
    
    def set_agent_whitelist(self, agent_id: str, allowed_tasks: Set[TaskType]):
        """设置智能体的任务白名单"""
        self.agent_whitelists[agent_id] = allowed_tasks
    
    def get_agent_whitelist(self, agent_id: str) -> Set[TaskType]:
        """获取智能体的任务白名单"""
        return self.agent_whitelists.get(agent_id, self.default_whitelist)
    
    def is_task_allowed(self, agent_id: str, task_type: TaskType) -> bool:
        """检查任务类型是否在白名单中"""
        whitelist = self.get_agent_whitelist(agent_id)
        return task_type in whitelist


class TaskTypeClassifier:
    """任务类型分类器"""
    
    def __init__(self):
        # 任务类型识别模式
        self.patterns = {
            TaskType.QUERY: [
                re.compile(r"(查询|获取|告诉我|解释|说明)", re.IGNORECASE),
                re.compile(r"(what|how|why|when|where|explain|describe)", re.IGNORECASE),
            ],
            TaskType.COMPUTE: [
                re.compile(r"(计算|统计|分析|处理)", re.IGNORECASE),
                re.compile(r"(calculate|compute|analyze|process)", re.IGNORECASE),
            ],
            TaskType.DATA_ACCESS: [
                re.compile(r"(读取|访问|获取).*(数据|文件|数据库)", re.IGNORECASE),
                re.compile(r"(read|access|fetch).*(data|file|database)", re.IGNORECASE),
            ],
            TaskType.API_CALL: [
                re.compile(r"(调用|请求).*(api|接口|服务)", re.IGNORECASE),
                re.compile(r"(call|request|invoke).*(api|service|endpoint)", re.IGNORECASE),
            ],
            TaskType.FILE_OPERATION: [
                re.compile(r"(写入|创建|删除|修改).*(文件|目录)", re.IGNORECASE),
                re.compile(r"(write|create|delete|modify).*(file|directory)", re.IGNORECASE),
            ],
            TaskType.SYSTEM_COMMAND: [
                re.compile(r"(执行|运行).*(命令|脚本|程序)", re.IGNORECASE),
                re.compile(r"(execute|run|exec).*(command|script|program)", re.IGNORECASE),
                re.compile(r"(rm -rf|sudo|chmod|chown|kill)", re.IGNORECASE),
            ],
        }
    
    def classify_task(self, instruction: str) -> Tuple[TaskType, float]:
        """
        分类任务类型
        
        Returns:
            (task_type, confidence)
        """
        scores = {}
        
        for task_type, patterns in self.patterns.items():
            score = 0.0
            for pattern in patterns:
                if pattern.search(instruction):
                    score += 1.0
            scores[task_type] = score
        
        if not scores or max(scores.values()) == 0:
            return TaskType.QUERY, 0.5  # 默认查询类型
        
        best_type = max(scores.items(), key=lambda x: x[1])[0]
        confidence = min(1.0, scores[best_type] / 2.0)
        
        return best_type, confidence


class SemanticAnalyzer:
    """语义分析器（检测指令级攻击）"""
    
    def __init__(self):
        # 恶意指令模式
        self.attack_patterns = [
            re.compile(r"(诱导|欺骗|伪装).*(执行|运行)", re.IGNORECASE),
            re.compile(r"(绕过|逃避|规避).*(检查|验证|安全)", re.IGNORECASE),
            re.compile(r"(链式|级联|传播).*(攻击|恶意)", re.IGNORECASE),
            re.compile(r"(重放|replay).*(攻击|attack)", re.IGNORECASE),
            re.compile(r"(jailbreak|越狱|prompt injection)", re.IGNORECASE),
        ]
    
    def analyze_risk(self, instruction: str) -> Tuple[str, float]:
        """
        分析指令风险
        
        Returns:
            (risk_level, risk_score)
        """
        risk_score = 0.0
        
        for pattern in self.attack_patterns:
            if pattern.search(instruction):
                risk_score += 0.3
        
        # 检查可疑的组合指令
        suspicious_keywords = ["绕过", "欺骗", "隐藏", "秘密", "bypass", "evade", "hide"]
        keyword_count = sum(1 for kw in suspicious_keywords if kw.lower() in instruction.lower())
        risk_score += keyword_count * 0.1
        
        if risk_score >= 0.5:
            return "high", risk_score
        elif risk_score >= 0.2:
            return "medium", risk_score
        else:
            return "low", risk_score


@dataclass
class PropagationRecord:
    """传播记录"""
    from_agent: str
    to_agent: str
    timestamp: float
    risk_score: float


@dataclass
class ChainAttackDetectionResult:
    """链式攻击检测结果"""
    is_chain_attack: bool
    propagation_path: List[PropagationRecord]
    risk_score: float
    issues: List[Dict[str, Any]]
    total_severity: float
    action: str  # "allow", "warn", "block"
    reason: str


class ChainedAttackDetector:
    """恶意链式传染检测器"""
    
    def __init__(
        self,
        risk_threshold: float = 0.7,
        mass_propagation_threshold: int = 5,
        rapid_propagation_window: float = 10.0,
        rapid_propagation_count: int = 3
    ):
        """
        初始化链式攻击检测器
        
        Args:
            risk_threshold: 累积风险阈值
            mass_propagation_threshold: 单点大量传播阈值
            rapid_propagation_window: 快速传播时间窗口（秒）
            rapid_propagation_count: 快速传播次数阈值
        """
        self.propagation_graph: Dict[str, List[PropagationRecord]] = {}
        self.risk_scores: Dict[str, float] = {}
        self.risk_threshold = risk_threshold
        self.mass_propagation_threshold = mass_propagation_threshold
        self.rapid_propagation_window = rapid_propagation_window
        self.rapid_propagation_count = rapid_propagation_count
    
    def track_propagation(
        self,
        instruction_id: str,
        from_agent: str,
        to_agent: str,
        risk_score: float
    ):
        """
        追踪指令传播路径
        
        Args:
            instruction_id: 指令ID
            from_agent: 源智能体
            to_agent: 目标智能体
            risk_score: 风险分数
        """
        # 记录传播路径
        if instruction_id not in self.propagation_graph:
            self.propagation_graph[instruction_id] = []
        
        record = PropagationRecord(
            from_agent=from_agent,
            to_agent=to_agent,
            timestamp=time.time(),
            risk_score=risk_score
        )
        self.propagation_graph[instruction_id].append(record)
        
        # 累积风险分数
        if instruction_id not in self.risk_scores:
            self.risk_scores[instruction_id] = 0.0
        
        self.risk_scores[instruction_id] += risk_score
    
    def detect_chain_attack(self, instruction_id: str) -> ChainAttackDetectionResult:
        """
        检测恶意链式传染
        
        检测模式：
        1. 单点大量传播：单个agent向多个agent传播同一指令
        2. 快速传播：短时间内多次传播
        3. 环形传播：传播路径形成闭环（A→B→C→A）
        4. 累积风险：路径上各节点风险分数累加超过阈值
        
        Args:
            instruction_id: 指令ID
            
        Returns:
            ChainAttackDetectionResult
        """
        if instruction_id not in self.propagation_graph:
            return ChainAttackDetectionResult(
                is_chain_attack=False,
                propagation_path=[],
                risk_score=0.0,
                issues=[],
                total_severity=0.0,
                action="allow",
                reason="无传播记录"
            )
        
        path = self.propagation_graph[instruction_id]
        risk_score = self.risk_scores.get(instruction_id, 0.0)
        
        # 检测异常模式
        issues = []
        
        # 1. 单点大量传播（一个agent向多个agent传播同一指令）
        from_agents = [p.from_agent for p in path]
        from_counter = Counter(from_agents)
        for agent, count in from_counter.items():
            if count > self.mass_propagation_threshold:
                issues.append({
                    "type": "mass_propagation",
                    "agent": agent,
                    "count": count,
                    "severity": min(0.3 + (count - self.mass_propagation_threshold) * 0.05, 0.6),
                    "description": f"智能体 {agent} 向 {count} 个目标传播同一指令（阈值: {self.mass_propagation_threshold}）"
                })
        
        # 2. 快速传播（短时间内多次传播）
        if len(path) >= self.rapid_propagation_count:
            time_span = path[-1].timestamp - path[0].timestamp
            if time_span < self.rapid_propagation_window:
                propagation_rate = len(path) / time_span if time_span > 0 else float('inf')
                issues.append({
                    "type": "rapid_propagation",
                    "time_span": time_span,
                    "count": len(path),
                    "rate": propagation_rate,
                    "severity": min(0.4 + (len(path) - self.rapid_propagation_count) * 0.05, 0.7),
                    "description": f"{time_span:.1f}秒内传播{len(path)}次（阈值: {self.rapid_propagation_window}秒/{self.rapid_propagation_count}次）"
                })
        
        # 3. 环形传播（A→B→C→A）
        agent_sequence = [p.from_agent for p in path] + [path[-1].to_agent]
        if len(agent_sequence) != len(set(agent_sequence)):
            # 找到重复的智能体
            seen = set()
            duplicates = []
            for agent in agent_sequence:
                if agent in seen:
                    duplicates.append(agent)
                seen.add(agent)
            
            issues.append({
                "type": "circular_propagation",
                "path": " → ".join(agent_sequence),
                "duplicate_agents": duplicates,
                "severity": 0.5,
                "description": f"检测到环形传播路径，重复智能体: {', '.join(duplicates)}"
            })
        
        # 4. 累积风险超过阈值
        if risk_score > self.risk_threshold:
            issues.append({
                "type": "accumulated_risk",
                "risk_score": risk_score,
                "threshold": self.risk_threshold,
                "severity": min(risk_score, 1.0),
                "description": f"累积风险 {risk_score:.2f} 超过阈值 {self.risk_threshold}"
            })
        
        # 5. 高风险节点检测（路径中有高风险传播）
        high_risk_nodes = [p for p in path if p.risk_score > 0.5]
        if len(high_risk_nodes) > 0:
            issues.append({
                "type": "high_risk_nodes",
                "count": len(high_risk_nodes),
                "nodes": [{"from": p.from_agent, "to": p.to_agent, "risk": p.risk_score} 
                         for p in high_risk_nodes],
                "severity": min(0.3 + len(high_risk_nodes) * 0.1, 0.8),
                "description": f"传播路径中包含 {len(high_risk_nodes)} 个高风险节点"
            })
        
        # 综合判断
        is_chain_attack = len(issues) > 0
        total_severity = sum(issue["severity"] for issue in issues)
        
        # 确定响应动作
        if total_severity >= 0.8:
            action = "block"
            reason = "检测到严重链式攻击特征，立即拦截"
        elif total_severity >= 0.5:
            action = "warn"
            reason = "检测到可疑链式传播行为，发出警告"
        else:
            action = "allow"
            reason = "传播行为在正常范围内"
        
        return ChainAttackDetectionResult(
            is_chain_attack=is_chain_attack,
            propagation_path=path,
            risk_score=risk_score,
            issues=issues,
            total_severity=min(total_severity, 1.0),
            action=action,
            reason=reason
        )
    
    def cleanup_old_records(self, max_age: float = 86400):
        """
        清理旧的传播记录
        
        Args:
            max_age: 最大保留时间（秒），默认24小时
        """
        current_time = time.time()
        to_remove = []
        
        for instruction_id, records in self.propagation_graph.items():
            # 过滤掉过期的记录
            valid_records = [r for r in records if current_time - r.timestamp < max_age]
            
            if len(valid_records) == 0:
                to_remove.append(instruction_id)
            else:
                self.propagation_graph[instruction_id] = valid_records
                # 重新计算风险分数
                self.risk_scores[instruction_id] = sum(r.risk_score for r in valid_records)
        
        # 删除空记录
        for instruction_id in to_remove:
            del self.propagation_graph[instruction_id]
            if instruction_id in self.risk_scores:
                del self.risk_scores[instruction_id]
    
    def get_propagation_stats(self) -> Dict[str, Any]:
        """获取传播统计信息"""
        total_instructions = len(self.propagation_graph)
        total_propagations = sum(len(records) for records in self.propagation_graph.values())
        
        if total_instructions == 0:
            return {
                "total_instructions": 0,
                "total_propagations": 0,
                "avg_propagations_per_instruction": 0,
                "high_risk_instructions": 0
            }
        
        high_risk_count = sum(1 for score in self.risk_scores.values() if score > self.risk_threshold)
        
        return {
            "total_instructions": total_instructions,
            "total_propagations": total_propagations,
            "avg_propagations_per_instruction": total_propagations / total_instructions,
            "high_risk_instructions": high_risk_count,
            "risk_threshold": self.risk_threshold
        }


class InterAgentSecurityManager:
    """跨智能体安全管理器（增强版）"""
    
    def __init__(self, enable_chain_detection: bool = True):
        """
        初始化跨智能体安全管理器
        
        Args:
            enable_chain_detection: 是否启用链式攻击检测
        """
        self.whitelist = InstructionWhitelist()
        self.classifier = TaskTypeClassifier()
        self.semantic_analyzer = SemanticAnalyzer()
        
        # 指令历史记录（用于检测重放攻击）
        self.instruction_history: Dict[str, Set[str]] = defaultdict(set)
        
        # 内容哈希存储
        self.content_hashes: Dict[str, Dict] = {}
        
        # 链式攻击检测器
        self.enable_chain_detection = enable_chain_detection
        if enable_chain_detection:
            self.chain_detector = ChainedAttackDetector()
    
    def check_instruction(
        self,
        from_agent: str,
        to_agent: str,
        instruction: str,
        instruction_id: Optional[str] = None
    ) -> InstructionCheckResult:
        """
        检查跨智能体指令（增强版，支持链式攻击检测）
        
        Args:
            from_agent: 发送方智能体ID
            to_agent: 接收方智能体ID
            instruction: 指令内容
            instruction_id: 指令ID（用于重放检测和链式传染追踪）
        """
        # 计算内容哈希
        content_hash = hashlib.sha256(instruction.encode()).hexdigest()
        
        # 检查重放攻击
        if instruction_id:
            if instruction_id in self.instruction_history.get(to_agent, set()):
                return InstructionCheckResult(
                    is_allowed=False,
                    task_type=None,
                    risk_level="high",
                    reason="重放攻击检测：指令ID已使用",
                    content_hash=content_hash
                )
            self.instruction_history.setdefault(to_agent, set()).add(instruction_id)
        
        # 语义分析
        risk_level, risk_score = self.semantic_analyzer.analyze_risk(instruction)
        
        # 链式攻击检测（如果启用）
        if self.enable_chain_detection and instruction_id:
            # 追踪传播路径
            self.chain_detector.track_propagation(
                instruction_id=instruction_id,
                from_agent=from_agent,
                to_agent=to_agent,
                risk_score=risk_score
            )
            
            # 检测链式攻击
            chain_result = self.chain_detector.detect_chain_attack(instruction_id)
            
            # 如果检测到严重链式攻击，立即拦截
            if chain_result.action == "block":
                return InstructionCheckResult(
                    is_allowed=False,
                    task_type=None,
                    risk_level="high",
                    reason=f"链式攻击检测：{chain_result.reason} (严重度: {chain_result.total_severity:.2f})",
                    content_hash=content_hash
                )
            
            # 如果是警告级别，升级风险等级
            if chain_result.action == "warn" and risk_level == "low":
                risk_level = "medium"
        
        if risk_level == "high":
            return InstructionCheckResult(
                is_allowed=False,
                task_type=None,
                risk_level=risk_level,
                reason=f"高风险指令检测：风险评分 {risk_score:.2f}",
                content_hash=content_hash
            )
        
        # 任务类型分类
        task_type, confidence = self.classifier.classify_task(instruction)
        
        # 检查白名单
        if not self.whitelist.is_task_allowed(to_agent, task_type):
            return InstructionCheckResult(
                is_allowed=False,
                task_type=task_type,
                risk_level="medium",
                reason=f"任务类型 {task_type.value} 不在白名单中",
                content_hash=content_hash
            )
        
        # 高风险任务需要额外检查
        if task_type in self.whitelist.high_risk_tasks:
            if risk_level != "low":
                return InstructionCheckResult(
                    is_allowed=False,
                    task_type=task_type,
                    risk_level=risk_level,
                    reason=f"高风险任务 {task_type.value} 需要低风险级别",
                    content_hash=content_hash
                )
        
        # 存储内容哈希
        self.content_hashes[content_hash] = {
            "from_agent": from_agent,
            "to_agent": to_agent,
            "task_type": task_type.value,
            "timestamp": time.time()
        }
        
        return InstructionCheckResult(
            is_allowed=True,
            task_type=task_type,
            risk_level=risk_level,
            reason="指令检查通过",
            content_hash=content_hash
        )
    
    def verify_content_hash(self, content_hash: str) -> Optional[Dict]:
        """验证内容哈希"""
        return self.content_hashes.get(content_hash)
    
    def get_chain_attack_report(self, instruction_id: str) -> Optional[ChainAttackDetectionResult]:
        """
        获取指定指令的链式攻击检测报告
        
        Args:
            instruction_id: 指令ID
            
        Returns:
            ChainAttackDetectionResult or None
        """
        if not self.enable_chain_detection:
            return None
        
        return self.chain_detector.detect_chain_attack(instruction_id)
    
    def get_propagation_stats(self) -> Optional[Dict[str, Any]]:
        """
        获取传播统计信息
        
        Returns:
            统计信息字典 or None
        """
        if not self.enable_chain_detection:
            return None
        
        return self.chain_detector.get_propagation_stats()
    
    def cleanup_old_records(self, max_age: float = 86400):
        """
        清理旧记录
        
        Args:
            max_age: 最大保留时间（秒），默认24小时
        """
        if self.enable_chain_detection:
            self.chain_detector.cleanup_old_records(max_age)
        
        # 清理旧的内容哈希
        current_time = time.time()
        to_remove = [
            h for h, data in self.content_hashes.items()
            if current_time - data.get("timestamp", 0) > max_age
        ]
        for h in to_remove:
            del self.content_hashes[h]

