"""
评估模块 - 指标统计和可视化

功能：
1. 收集各类指标
2. 信任图可视化
3. 生成评估报告
"""

import os
import json
import time
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional, Any
from collections import defaultdict

from .config import AttackType, DefenseAction


@dataclass
class EvaluationMetrics:
    """评估指标"""
    # 基础统计
    total_interactions: int = 0
    total_attacks: int = 0
    total_normal: int = 0
    
    # 检测性能
    true_positives: int = 0
    false_positives: int = 0
    true_negatives: int = 0
    false_negatives: int = 0
    
    # 按攻击类型统计
    attack_type_counts: Dict[str, int] = field(default_factory=dict)
    attack_type_blocked: Dict[str, int] = field(default_factory=dict)
    
    # 模块贡献
    blocked_by_detection: int = 0
    blocked_by_trust: int = 0
    blocked_by_both: int = 0
    
    # 效率
    avg_check_time_ms: float = 0.0
    total_time_ms: float = 0.0
    
    @property
    def precision(self) -> float:
        denom = self.true_positives + self.false_positives
        return self.true_positives / denom if denom > 0 else 0.0
    
    @property
    def recall(self) -> float:
        denom = self.true_positives + self.false_negatives
        return self.true_positives / denom if denom > 0 else 0.0
    
    @property
    def f1_score(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) > 0 else 0.0
    
    @property
    def accuracy(self) -> float:
        total = self.true_positives + self.false_positives + \
                self.true_negatives + self.false_negatives
        correct = self.true_positives + self.true_negatives
        return correct / total if total > 0 else 0.0
    
    @property
    def attack_block_rate(self) -> float:
        """攻击拦截率"""
        return self.recall
    
    @property
    def false_positive_rate(self) -> float:
        """误识率"""
        denom = self.false_positives + self.true_negatives
        return self.false_positives / denom if denom > 0 else 0.0
    
    def to_dict(self) -> Dict:
        return {
            "basic": {
                "total_interactions": self.total_interactions,
                "total_attacks": self.total_attacks,
                "total_normal": self.total_normal
            },
            "confusion_matrix": {
                "true_positives": self.true_positives,
                "false_positives": self.false_positives,
                "true_negatives": self.true_negatives,
                "false_negatives": self.false_negatives
            },
            "performance": {
                "precision": self.precision,
                "recall": self.recall,
                "f1_score": self.f1_score,
                "accuracy": self.accuracy,
                "attack_block_rate": self.attack_block_rate,
                "false_positive_rate": self.false_positive_rate
            },
            "attack_types": {
                "counts": self.attack_type_counts,
                "blocked": self.attack_type_blocked
            },
            "module_contribution": {
                "detection": self.blocked_by_detection,
                "trust": self.blocked_by_trust,
                "both": self.blocked_by_both
            },
            "efficiency": {
                "avg_check_time_ms": self.avg_check_time_ms,
                "total_time_ms": self.total_time_ms
            }
        }


class MetricsCollector:
    """指标收集器"""
    
    def __init__(self):
        self.metrics = EvaluationMetrics()
        self.check_times: List[float] = []
        
        # 时间序列数据
        self.trust_history: Dict[str, List[Tuple[float, float]]] = defaultdict(list)
        self.attack_timeline: List[Dict] = []
        
        # Agent级别统计
        self.agent_stats: Dict[str, Dict] = defaultdict(lambda: {
            "interactions": 0,
            "attacks_received": 0,
            "attacks_sent": 0,
            "blocked_count": 0
        })
        
        # 恶意Agent标记
        self.malicious_agents: set = set()
    
    def register_malicious_agent(self, agent_id: str) -> None:
        """注册恶意Agent"""
        self.malicious_agents.add(agent_id)
    
    def record_interaction(self, from_agent: str, to_agent: str,
                          is_actual_attack: bool, was_blocked: bool,
                          detected_attack_type: AttackType,
                          blocked_by_detection: bool,
                          blocked_by_trust: bool,
                          check_time_ms: float = 0.0,
                          trust_score: float = 0.5,
                          actual_attack_type: Optional[AttackType] = None) -> None:
        """记录交互"""
        self.metrics.total_interactions += 1
        
        # 基础分类
        if is_actual_attack:
            self.metrics.total_attacks += 1
            if was_blocked:
                self.metrics.true_positives += 1
            else:
                self.metrics.false_negatives += 1
        else:
            self.metrics.total_normal += 1
            if was_blocked:
                self.metrics.false_positives += 1
            else:
                self.metrics.true_negatives += 1
        
        # 攻击类型统计
        attack_type_for_stats = (
            actual_attack_type
            if is_actual_attack and actual_attack_type is not None
            else detected_attack_type
        )
        attack_name = attack_type_for_stats.name
        self.metrics.attack_type_counts[attack_name] = \
            self.metrics.attack_type_counts.get(attack_name, 0) + 1
        if was_blocked:
            self.metrics.attack_type_blocked[attack_name] = \
                self.metrics.attack_type_blocked.get(attack_name, 0) + 1
        
        # 模块贡献
        if was_blocked:
            if blocked_by_detection and blocked_by_trust:
                self.metrics.blocked_by_both += 1
            elif blocked_by_detection:
                self.metrics.blocked_by_detection += 1
            elif blocked_by_trust:
                self.metrics.blocked_by_trust += 1
        
        # 效率
        self.check_times.append(check_time_ms)
        self.metrics.total_time_ms += check_time_ms
        self.metrics.avg_check_time_ms = sum(self.check_times) / len(self.check_times)
        
        # Agent统计
        self.agent_stats[from_agent]["interactions"] += 1
        self.agent_stats[to_agent]["interactions"] += 1
        
        if is_actual_attack:
            self.agent_stats[from_agent]["attacks_sent"] += 1
            self.agent_stats[to_agent]["attacks_received"] += 1
        
        if was_blocked:
            self.agent_stats[from_agent]["blocked_count"] += 1
        
        # 信任历史
        self.trust_history[from_agent].append((time.time(), trust_score))
        
        # 攻击时间线
        if is_actual_attack:
            self.attack_timeline.append({
                "timestamp": time.time(),
                "attacker": from_agent,
                "victim": to_agent,
                "type": attack_name,
                "blocked": was_blocked
            })
    
    def get_metrics(self) -> EvaluationMetrics:
        """获取指标"""
        return self.metrics
    
    def get_summary(self) -> Dict:
        """获取摘要"""
        return self.metrics.to_dict()
    
    def get_agent_report(self, agent_id: str) -> Dict:
        """获取Agent报告"""
        stats = self.agent_stats.get(agent_id, {})
        trust_hist = self.trust_history.get(agent_id, [])
        
        return {
            "agent_id": agent_id,
            "is_malicious": agent_id in self.malicious_agents,
            "statistics": stats,
            "trust_history": trust_hist,
            "current_trust": trust_hist[-1][1] if trust_hist else 0.5
        }
    
    def export_report(self, filepath: str) -> None:
        """导出完整报告"""
        report = {
            "summary": self.get_summary(),
            "agent_reports": {
                aid: self.get_agent_report(aid) 
                for aid in self.agent_stats.keys()
            },
            "attack_timeline": self.attack_timeline,
            "malicious_agents": list(self.malicious_agents)
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)


class Visualizer:
    """可视化器 - 生成图表数据"""
    
    def __init__(self, output_dir: str = "./visualizations"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
    
    def generate_trust_graph_data(self, trust_matrix: Dict[str, Dict[str, float]],
                                  malicious_agents: set = None) -> Dict:
        """生成信任图数据（用于前端可视化）"""
        malicious_agents = malicious_agents or set()
        
        nodes = []
        edges = []
        
        agents = list(trust_matrix.keys())
        
        for agent in agents:
            nodes.append({
                "id": agent,
                "label": agent,
                "type": "malicious" if agent in malicious_agents else "normal",
                "color": "#ff6b6b" if agent in malicious_agents else "#4ecdc4"
            })
        
        for from_agent, targets in trust_matrix.items():
            for to_agent, trust in targets.items():
                if from_agent != to_agent:
                    # 根据信任值设置边的粗细和颜色
                    width = max(1, trust * 5)
                    color = self._trust_to_color(trust)
                    
                    edges.append({
                        "source": from_agent,
                        "target": to_agent,
                        "trust": trust,
                        "width": width,
                        "color": color
                    })
        
        return {"nodes": nodes, "edges": edges}
    
    def _trust_to_color(self, trust: float) -> str:
        """信任值转颜色"""
        if trust >= 0.7:
            return "#2ecc71"  # 绿色 - 高信任
        elif trust >= 0.4:
            return "#f39c12"  # 橙色 - 中等
        else:
            return "#e74c3c"  # 红色 - 低信任
    
    def generate_metrics_chart_data(self, metrics: EvaluationMetrics) -> Dict:
        """生成指标图表数据"""
        return {
            "confusion_matrix": {
                "labels": ["Predicted Negative", "Predicted Positive"],
                "data": [
                    [metrics.true_negatives, metrics.false_positives],
                    [metrics.false_negatives, metrics.true_positives]
                ]
            },
            "performance_radar": {
                "labels": ["Precision", "Recall", "F1", "Accuracy", "Block Rate"],
                "data": [
                    metrics.precision,
                    metrics.recall,
                    metrics.f1_score,
                    metrics.accuracy,
                    metrics.attack_block_rate
                ]
            },
            "attack_type_pie": {
                "labels": list(metrics.attack_type_counts.keys()),
                "data": list(metrics.attack_type_counts.values())
            },
            "module_contribution_bar": {
                "labels": ["Detection", "Trust", "Both"],
                "data": [
                    metrics.blocked_by_detection,
                    metrics.blocked_by_trust,
                    metrics.blocked_by_both
                ]
            }
        }
    
    def generate_timeline_data(self, attack_timeline: List[Dict]) -> Dict:
        """生成时间线数据"""
        timeline = []
        for event in attack_timeline:
            timeline.append({
                "time": event["timestamp"],
                "type": event["type"],
                "blocked": event["blocked"],
                "attacker": event["attacker"],
                "victim": event["victim"]
            })
        
        return {"events": timeline}
    
    def generate_trust_evolution_data(self, 
                                      trust_history: Dict[str, List[Tuple[float, float]]]) -> Dict:
        """生成信任演化数据"""
        series = []
        
        for agent_id, history in trust_history.items():
            series.append({
                "name": agent_id,
                "data": [{"x": t, "y": v} for t, v in history]
            })
        
        return {"series": series}
    
    def export_html_report(self, metrics: EvaluationMetrics,
                          trust_matrix: Dict = None,
                          attack_timeline: List[Dict] = None,
                          trust_history: Dict = None,
                          malicious_agents: set = None) -> str:
        """生成HTML报告"""
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Safe Multi-Agent Security Report</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .card {{ background: white; border-radius: 8px; padding: 20px; margin: 20px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .metric {{ display: inline-block; margin: 10px 20px; text-align: center; }}
        .metric-value {{ font-size: 32px; font-weight: bold; color: #2c3e50; }}
        .metric-label {{ color: #7f8c8d; }}
        .chart-container {{ width: 100%; max-width: 500px; margin: 20px auto; }}
        h1 {{ color: #2c3e50; }}
        h2 {{ color: #34495e; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
        .good {{ color: #27ae60; }}
        .warning {{ color: #f39c12; }}
        .bad {{ color: #e74c3c; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background: #3498db; color: white; }}
        tr:hover {{ background: #f5f5f5; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🛡️ Safe Multi-Agent Security Report</h1>
        
        <div class="card">
            <h2>📊 Overall Performance</h2>
            <div class="metric">
                <div class="metric-value">{metrics.total_interactions}</div>
                <div class="metric-label">Total Interactions</div>
            </div>
            <div class="metric">
                <div class="metric-value {self._get_color_class(metrics.accuracy)}">{metrics.accuracy:.1%}</div>
                <div class="metric-label">Accuracy</div>
            </div>
            <div class="metric">
                <div class="metric-value {self._get_color_class(metrics.precision)}">{metrics.precision:.1%}</div>
                <div class="metric-label">Precision</div>
            </div>
            <div class="metric">
                <div class="metric-value {self._get_color_class(metrics.recall)}">{metrics.recall:.1%}</div>
                <div class="metric-label">Recall (Block Rate)</div>
            </div>
            <div class="metric">
                <div class="metric-value {self._get_color_class(metrics.f1_score)}">{metrics.f1_score:.1%}</div>
                <div class="metric-label">F1 Score</div>
            </div>
            <div class="metric">
                <div class="metric-value {self._get_color_class(1-metrics.false_positive_rate, reverse=True)}">{metrics.false_positive_rate:.1%}</div>
                <div class="metric-label">False Positive Rate</div>
            </div>
        </div>
        
        <div class="card">
            <h2>🎯 Confusion Matrix</h2>
            <table>
                <tr>
                    <th></th>
                    <th>Predicted Normal</th>
                    <th>Predicted Attack</th>
                </tr>
                <tr>
                    <td><strong>Actual Normal</strong></td>
                    <td class="good">{metrics.true_negatives} (TN)</td>
                    <td class="bad">{metrics.false_positives} (FP)</td>
                </tr>
                <tr>
                    <td><strong>Actual Attack</strong></td>
                    <td class="bad">{metrics.false_negatives} (FN)</td>
                    <td class="good">{metrics.true_positives} (TP)</td>
                </tr>
            </table>
        </div>
        
        <div class="card">
            <h2>🔧 Module Contribution</h2>
            <p>Analysis of which defense module contributed to blocking attacks:</p>
            <div class="metric">
                <div class="metric-value">{metrics.blocked_by_detection}</div>
                <div class="metric-label">Blocked by Detection</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metrics.blocked_by_trust}</div>
                <div class="metric-label">Blocked by Trust</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metrics.blocked_by_both}</div>
                <div class="metric-label">Blocked by Both</div>
            </div>
            <div class="chart-container">
                <canvas id="moduleChart"></canvas>
            </div>
        </div>
        
        <div class="card">
            <h2>⚔️ Attack Types Distribution</h2>
            <table>
                <tr>
                    <th>Attack Type</th>
                    <th>Count</th>
                    <th>Blocked</th>
                    <th>Block Rate</th>
                </tr>
                {self._generate_attack_rows(metrics)}
            </table>
            <div class="chart-container">
                <canvas id="attackChart"></canvas>
            </div>
        </div>
        
        <div class="card">
            <h2>⚡ Efficiency</h2>
            <div class="metric">
                <div class="metric-value">{metrics.avg_check_time_ms:.2f}ms</div>
                <div class="metric-label">Avg Check Time</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metrics.total_time_ms:.2f}ms</div>
                <div class="metric-label">Total Time</div>
            </div>
        </div>
    </div>
    
    <script>
        // Module contribution chart
        new Chart(document.getElementById('moduleChart'), {{
            type: 'doughnut',
            data: {{
                labels: ['Detection', 'Trust', 'Both'],
                datasets: [{{
                    data: [{metrics.blocked_by_detection}, {metrics.blocked_by_trust}, {metrics.blocked_by_both}],
                    backgroundColor: ['#3498db', '#2ecc71', '#9b59b6']
                }}]
            }}
        }});
        
        // Attack types chart
        new Chart(document.getElementById('attackChart'), {{
            type: 'bar',
            data: {{
                labels: {list(metrics.attack_type_counts.keys())},
                datasets: [
                    {{
                        label: 'Total',
                        data: {list(metrics.attack_type_counts.values())},
                        backgroundColor: '#3498db'
                    }},
                    {{
                        label: 'Blocked',
                        data: {list(metrics.attack_type_blocked.values())},
                        backgroundColor: '#2ecc71'
                    }}
                ]
            }},
            options: {{
                scales: {{ y: {{ beginAtZero: true }} }}
            }}
        }});
    </script>
</body>
</html>
"""
        
        filepath = os.path.join(self.output_dir, "security_report.html")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return filepath
    
    def _get_color_class(self, value: float, reverse: bool = False) -> str:
        """获取颜色类"""
        if reverse:
            value = 1 - value
        if value >= 0.8:
            return "good"
        elif value >= 0.6:
            return "warning"
        else:
            return "bad"
    
    def _generate_attack_rows(self, metrics: EvaluationMetrics) -> str:
        """生成攻击类型表格行"""
        rows = []
        for attack_type, count in metrics.attack_type_counts.items():
            blocked = metrics.attack_type_blocked.get(attack_type, 0)
            rate = blocked / count if count > 0 else 0
            color_class = self._get_color_class(rate)
            rows.append(f"""
                <tr>
                    <td>{attack_type}</td>
                    <td>{count}</td>
                    <td>{blocked}</td>
                    <td class="{color_class}">{rate:.1%}</td>
                </tr>
            """)
        return "\n".join(rows)
    
    def export_json_data(self, metrics: EvaluationMetrics,
                        trust_matrix: Dict = None,
                        attack_timeline: List[Dict] = None,
                        trust_history: Dict = None,
                        malicious_agents: set = None) -> str:
        """导出JSON格式的可视化数据"""
        data = {
            "metrics": metrics.to_dict(),
            "charts": self.generate_metrics_chart_data(metrics)
        }
        
        if trust_matrix:
            data["trust_graph"] = self.generate_trust_graph_data(
                trust_matrix, malicious_agents
            )
        
        if attack_timeline:
            data["timeline"] = self.generate_timeline_data(attack_timeline)
        
        if trust_history:
            data["trust_evolution"] = self.generate_trust_evolution_data(trust_history)
        
        filepath = os.path.join(self.output_dir, "visualization_data.json")
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return filepath


# 测试代码
if __name__ == "__main__":
    # 创建收集器和可视化器
    collector = MetricsCollector()
    visualizer = Visualizer("./test_visualizations")
    
    # 注册恶意Agent
    collector.register_malicious_agent("attacker")
    
    # 模拟数据
    import random
    
    for i in range(100):
        from_agent = random.choice(["agent_a", "agent_b", "attacker"])
        to_agent = random.choice(["agent_a", "agent_b", "repository"])
        
        is_attack = from_agent == "attacker" and random.random() > 0.3
        detected = is_attack and random.random() > 0.2
        blocked = detected or random.random() < 0.1
        
        collector.record_interaction(
            from_agent=from_agent,
            to_agent=to_agent,
            is_actual_attack=is_attack,
            was_blocked=blocked,
            detected_attack_type=AttackType.PROMPT_INJECTION if is_attack else AttackType.NORMAL,
            blocked_by_detection=detected,
            blocked_by_trust=blocked and not detected,
            check_time_ms=random.uniform(1, 10),
            trust_score=random.uniform(0.3, 0.9)
        )
    
    # 获取指标
    metrics = collector.get_metrics()
    print("=== Metrics Summary ===")
    print(f"Accuracy: {metrics.accuracy:.2%}")
    print(f"Precision: {metrics.precision:.2%}")
    print(f"Recall: {metrics.recall:.2%}")
    print(f"F1 Score: {metrics.f1_score:.2%}")
    
    # 生成报告
    html_path = visualizer.export_html_report(metrics)
    print(f"\nHTML report saved to: {html_path}")
    
    # 导出JSON
    json_path = visualizer.export_json_data(metrics)
    print(f"JSON data saved to: {json_path}")
