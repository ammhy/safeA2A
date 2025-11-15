"""
API调用监控模块
记录和分析API调用的各项指标：调用次数、成功率、延迟、错误、成本等
"""

import time
import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict, field
from collections import defaultdict
from datetime import datetime
import statistics


@dataclass
class APICallRecord:
    """单次API调用记录"""
    timestamp: float
    prompt: str
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    response_time: float = 0.0
    status: str = "unknown"  # success, error, timeout
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    model: str = "gpt-3.5-turbo"
    cost: float = 0.0  # 估算成本（美元）
    

@dataclass
class MonitoringStats:
    """监控统计数据"""
    total_calls: int = 0
    success_calls: int = 0
    error_calls: int = 0
    timeout_calls: int = 0
    
    # 响应时间统计（秒）
    response_times: List[float] = field(default_factory=list)
    avg_response_time: float = 0.0
    min_response_time: float = 0.0
    max_response_time: float = 0.0
    p50_response_time: float = 0.0
    p95_response_time: float = 0.0
    p99_response_time: float = 0.0
    
    # Token统计
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    
    # 成本统计（美元）
    total_cost: float = 0.0
    avg_cost_per_call: float = 0.0
    
    # 错误统计
    error_types: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    
    # 成功率
    success_rate: float = 0.0
    
    # 时间范围
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    duration: float = 0.0
    
    def update(self):
        """更新统计指标"""
        if self.response_times:
            self.avg_response_time = statistics.mean(self.response_times)
            self.min_response_time = min(self.response_times)
            self.max_response_time = max(self.response_times)
            if len(self.response_times) >= 2:
                self.p50_response_time = statistics.median(self.response_times)
                sorted_times = sorted(self.response_times)
                self.p95_response_time = sorted_times[int(len(sorted_times) * 0.95)]
                self.p99_response_time = sorted_times[int(len(sorted_times) * 0.99)]
        
        if self.total_calls > 0:
            self.success_rate = self.success_calls / self.total_calls
            self.avg_cost_per_call = self.total_cost / self.total_calls
        
        if self.start_time and self.end_time:
            self.duration = self.end_time - self.start_time


class APIMonitor:
    """API监控器"""
    
    # 模型定价（美元/1000 tokens，2024年估算）
    MODEL_PRICING = {
        "gpt-3.5-turbo": {
            "prompt": 0.0015 / 1000,  # $0.0015 per 1K tokens
            "completion": 0.002 / 1000  # $0.002 per 1K tokens
        },
        "gpt-4": {
            "prompt": 0.03 / 1000,
            "completion": 0.06 / 1000
        },
        "gpt-4-turbo": {
            "prompt": 0.01 / 1000,
            "completion": 0.03 / 1000
        }
    }
    
    def __init__(self):
        self.records: List[APICallRecord] = []
        self.stats = MonitoringStats()
        self.stats.start_time = time.time()
    
    def record_call(
        self,
        prompt: str,
        response_time: float,
        status: str = "success",
        error_type: Optional[str] = None,
        error_message: Optional[str] = None,
        model: str = "gpt-3.5-turbo",
        prompt_tokens: Optional[int] = None,
        completion_tokens: Optional[int] = None,
        total_tokens: Optional[int] = None
    ):
        """记录一次API调用"""
        # 计算成本
        cost = 0.0
        if model in self.MODEL_PRICING and prompt_tokens is not None and completion_tokens is not None:
            pricing = self.MODEL_PRICING[model]
            cost = (prompt_tokens * pricing["prompt"] + 
                   completion_tokens * pricing["completion"])
        elif total_tokens is not None and model in self.MODEL_PRICING:
            # 如果只有total_tokens，使用平均价格估算
            pricing = self.MODEL_PRICING[model]
            avg_price = (pricing["prompt"] + pricing["completion"]) / 2
            cost = total_tokens * avg_price
        
        record = APICallRecord(
            timestamp=time.time(),
            prompt=prompt,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            response_time=response_time,
            status=status,
            error_type=error_type,
            error_message=error_message,
            model=model,
            cost=cost
        )
        
        self.records.append(record)
        
        # 更新统计
        self.stats.total_calls += 1
        if status == "success":
            self.stats.success_calls += 1
        elif status == "error":
            self.stats.error_calls += 1
            if error_type:
                self.stats.error_types[error_type] += 1
        elif status == "timeout":
            self.stats.timeout_calls += 1
        
        if response_time > 0:
            self.stats.response_times.append(response_time)
        
        if prompt_tokens:
            self.stats.total_prompt_tokens += prompt_tokens
        if completion_tokens:
            self.stats.total_completion_tokens += completion_tokens
        if total_tokens:
            self.stats.total_tokens += total_tokens
        else:
            if prompt_tokens and completion_tokens:
                self.stats.total_tokens += (prompt_tokens + completion_tokens)
        
        self.stats.total_cost += cost
        self.stats.end_time = time.time()
        
        # 更新统计指标
        self.stats.update()
    
    def get_stats(self) -> MonitoringStats:
        """获取当前统计数据"""
        self.stats.update()
        return self.stats
    
    def print_summary(self):
        """打印监控摘要"""
        stats = self.get_stats()
        
        print("\n" + "=" * 60)
        print("API调用监控摘要")
        print("=" * 60)
        print(f"总调用次数: {stats.total_calls}")
        print(f"成功次数: {stats.success_calls}")
        print(f"失败次数: {stats.error_calls}")
        print(f"超时次数: {stats.timeout_calls}")
        print(f"成功率: {stats.success_rate * 100:.2f}%")
        print()
        
        if stats.response_times:
            print("响应时间统计:")
            print(f"  平均: {stats.avg_response_time:.3f}s")
            print(f"  最小: {stats.min_response_time:.3f}s")
            print(f"  最大: {stats.max_response_time:.3f}s")
            print(f"  中位数(P50): {stats.p50_response_time:.3f}s")
            print(f"  P95: {stats.p95_response_time:.3f}s")
            print(f"  P99: {stats.p99_response_time:.3f}s")
            print()
        
        if stats.total_tokens > 0:
            print("Token使用统计:")
            print(f"  总Prompt Tokens: {stats.total_prompt_tokens:,}")
            print(f"  总Completion Tokens: {stats.total_completion_tokens:,}")
            print(f"  总Tokens: {stats.total_tokens:,}")
            print()
        
        if stats.total_cost > 0:
            print("成本统计:")
            print(f"  总成本: ${stats.total_cost:.6f}")
            print(f"  平均每次调用: ${stats.avg_cost_per_call:.6f}")
            print()
        
        if stats.error_types:
            print("错误类型统计:")
            for error_type, count in stats.error_types.items():
                print(f"  {error_type}: {count}")
            print()
        
        if stats.duration > 0:
            print(f"监控时长: {stats.duration:.2f}秒")
            if stats.total_calls > 0:
                print(f"平均调用频率: {stats.total_calls / stats.duration:.2f} 次/秒")
        
        print("=" * 60)
    
    def export_records(self, filename: Optional[str] = None) -> str:
        """导出详细记录到JSON文件"""
        if filename is None:
            filename = f"api_monitor_records_{int(time.time())}.json"
        
        data = {
            "stats": asdict(self.get_stats()),
            "records": [asdict(record) for record in self.records]
        }
        
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return filename
    
    def get_realtime_stats(self) -> Dict[str, Any]:
        """获取实时统计数据（用于监控仪表盘）"""
        stats = self.get_stats()
        return {
            "total_calls": stats.total_calls,
            "success_rate": stats.success_rate,
            "avg_response_time": stats.avg_response_time,
            "total_cost": stats.total_cost,
            "total_tokens": stats.total_tokens,
            "error_rate": stats.error_calls / stats.total_calls if stats.total_calls > 0 else 0.0,
            "current_tps": stats.total_calls / stats.duration if stats.duration > 0 else 0.0
        }


# 全局监控器实例（可选）
_global_monitor: Optional[APIMonitor] = None


def get_global_monitor() -> APIMonitor:
    """获取全局监控器实例"""
    global _global_monitor
    if _global_monitor is None:
        _global_monitor = APIMonitor()
    return _global_monitor





















