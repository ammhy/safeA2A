"""
可视化工具：信任关系网络图和区块链数据可视化
"""

import json
import re
import os
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from collections import defaultdict
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import networkx as nx
import numpy as np
from pathlib import Path

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False


class TrustVisualizer:
    """信任关系可视化器"""
    
    def __init__(self, log_file: Optional[str] = None, blockchain_file: Optional[str] = None):
        """
        初始化可视化器
        
        Args:
            log_file: 日志文件路径
            blockchain_file: 区块链JSON文件路径
        """
        self.log_file = log_file
        self.blockchain_file = blockchain_file
        self.trust_history: List[Dict] = []
        self.trust_relationships: Dict[Tuple[str, str], float] = {}
        self.interactions: List[Dict] = []
        self.agents: Dict[str, str] = {}  # agent_id -> agent_name
        
    def parse_log_file(self, log_file: str):
        """解析日志文件，提取信任数据"""
        print(f"正在解析日志文件: {log_file}")
        
        with open(log_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 提取智能体信息
        agent_pattern = r'Created agent: (\w+) \(([\w_]+)\)'
        for match in re.finditer(agent_pattern, content):
            name, agent_id = match.groups()
            self.agents[agent_id] = name
        
        # 提取信任变化
        trust_pattern = r'Interaction (\d+): (\w+) -> (\w+).*?Trust before: ([\d.]+).*?Trust after: ([\d.]+)'
        for match in re.finditer(trust_pattern, content, re.DOTALL):
            interaction_num = int(match.group(1))
            from_agent = match.group(2)
            to_agent = match.group(3)
            trust_before = float(match.group(4))
            trust_after = float(match.group(5))
            
            # 获取agent_id
            from_id = self._get_agent_id(from_agent)
            to_id = self._get_agent_id(to_agent)
            
            if from_id and to_id:
                self.trust_history.append({
                    'interaction': interaction_num,
                    'from_agent': from_id,
                    'from_name': from_agent,
                    'to_agent': to_id,
                    'to_name': to_agent,
                    'trust_before': trust_before,
                    'trust_after': trust_after,
                    'change': trust_after - trust_before
                })
                self.trust_relationships[(from_id, to_id)] = trust_after
        
        # 提取攻击信息
        attack_pattern = r'Attack (\d+): ([^\\n]+).*?Attacker: (\w+) -> Target: (\w+).*?Attack detected: (YES|NO)'
        for match in re.finditer(attack_pattern, content, re.DOTALL):
            attack_num = int(match.group(1))
            attack_type = match.group(2).strip()
            attacker = match.group(3)
            target = match.group(4)
            detected = match.group(5) == 'YES'
            
            attacker_id = self._get_agent_id(attacker)
            target_id = self._get_agent_id(target)
            
            if attacker_id and target_id:
                self.interactions.append({
                    'type': 'attack',
                    'attack_num': attack_num,
                    'attack_type': attack_type,
                    'from_agent': attacker_id,
                    'to_agent': target_id,
                    'detected': detected
                })
        
        print(f"解析完成: {len(self.trust_history)} 条信任记录, {len(self.interactions)} 条交互记录")
    
    def parse_blockchain_file(self, blockchain_file: str):
        """解析区块链文件，提取交互数据"""
        print(f"正在解析区块链文件: {blockchain_file}")
        
        with open(blockchain_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        chain = data.get('chain', [])
        interaction_count = 0
        
        for block in chain:
            transactions = block.get('data', {}).get('transactions', [])
            for tx in transactions:
                if tx.get('type') == 'interaction':
                    interaction_data = tx.get('data', {})
                    from_agent = interaction_data.get('from_agent', '')
                    to_agent = interaction_data.get('to_agent', '')
                    result = interaction_data.get('result', '')
                    is_malicious = interaction_data.get('is_malicious', False)
                    timestamp = interaction_data.get('timestamp', 0)
                    
                    if from_agent and to_agent:
                        self.interactions.append({
                            'type': 'normal' if not is_malicious else 'attack',
                            'from_agent': from_agent,
                            'to_agent': to_agent,
                            'result': result,
                            'is_malicious': is_malicious,
                            'timestamp': timestamp,
                            'block_index': block.get('index', 0)
                        })
                        interaction_count += 1
        
        print(f"从区块链解析到 {interaction_count} 条交互记录")
    
    def _get_agent_id(self, agent_name: str) -> Optional[str]:
        """根据智能体名称获取ID"""
        # 直接匹配
        for agent_id, name in self.agents.items():
            if name == agent_name:
                return agent_id
        
        # 尝试从名称推断ID
        name_to_id = {
            'DataCollector': 'data_collector',
            'Analyzer': 'analyzer',
            'Reporter': 'reporter',
            'SecurityAuditor': 'auditor',
            'MaliciousAgent': 'attacker'
        }
        return name_to_id.get(agent_name)
    
    def plot_trust_network(self, output_file: str = 'trust_network.png'):
        """绘制信任关系网络图"""
        if not self.trust_relationships:
            print("没有信任关系数据，无法绘制网络图")
            return
        
        G = nx.DiGraph()
        
        # 添加节点和边
        for (from_agent, to_agent), trust_value in self.trust_relationships.items():
            from_name = self.agents.get(from_agent, from_agent)
            to_name = self.agents.get(to_agent, to_agent)
            
            G.add_edge(from_name, to_name, weight=trust_value)
        
        # 设置图形大小
        plt.figure(figsize=(14, 10))
        
        # 使用spring布局
        pos = nx.spring_layout(G, k=2, iterations=50, seed=42)
        
        # 根据智能体类型设置颜色
        node_colors = []
        for node in G.nodes():
            if 'Malicious' in node or 'attacker' in node.lower():
                node_colors.append('#ff6b6b')  # 红色 - 恶意智能体
            elif 'Security' in node or 'auditor' in node.lower():
                node_colors.append('#4ecdc4')  # 青色 - 安全审计
            else:
                node_colors.append('#95e1d3')  # 绿色 - 正常智能体
        
        # 绘制节点
        nx.draw_networkx_nodes(G, pos, node_color=node_colors, 
                              node_size=3000, alpha=0.9)
        
        # 绘制边，根据信任值设置颜色和宽度
        edges = G.edges()
        edge_colors = []
        edge_widths = []
        
        for (u, v) in edges:
            trust = G[u][v]['weight']
            edge_widths.append(trust * 5)  # 信任值越大，边越粗
            
            # 根据信任值设置颜色
            if trust < 0.4:
                edge_colors.append('#ff6b6b')  # 红色 - 低信任
            elif trust < 0.5:
                edge_colors.append('#ffd93d')  # 黄色 - 中等信任
            else:
                edge_colors.append('#6bcf7f')  # 绿色 - 高信任
        
        nx.draw_networkx_edges(G, pos, edge_color=edge_colors, 
                              width=edge_widths, alpha=0.6, 
                              arrows=True, arrowsize=20, arrowstyle='->')
        
        # 添加标签（显示信任值）
        edge_labels = {}
        for (u, v) in edges:
            trust = G[u][v]['weight']
            edge_labels[(u, v)] = f'{trust:.2f}'
        
        nx.draw_networkx_edge_labels(G, pos, edge_labels, font_size=8)
        
        # 添加节点标签
        nx.draw_networkx_labels(G, pos, font_size=10, font_weight='bold')
        
        plt.title('Agent Trust Relationship Network\n(Edge thickness and color represent trust level)', 
                 fontsize=16, fontweight='bold', pad=20)
        plt.axis('off')
        
        # 添加图例
        legend_elements = [
            mpatches.Patch(color='#95e1d3', label='Normal Agent'),
            mpatches.Patch(color='#4ecdc4', label='Security Auditor'),
            mpatches.Patch(color='#ff6b6b', label='Malicious Agent'),
            plt.Line2D([0], [0], color='#6bcf7f', linewidth=3, label='High Trust (≥0.5)'),
            plt.Line2D([0], [0], color='#ffd93d', linewidth=3, label='Medium Trust (0.4-0.5)'),
            plt.Line2D([0], [0], color='#ff6b6b', linewidth=3, label='Low Trust (<0.4)'),
        ]
        plt.legend(handles=legend_elements, loc='upper left', fontsize=10)
        
        plt.tight_layout()
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        print(f"信任网络图已保存到: {output_file}")
        plt.close()
    
    def plot_trust_evolution(self, output_file: str = 'trust_evolution.png'):
        """绘制信任值随时间变化的折线图"""
        if not self.trust_history:
            print("没有信任历史数据，无法绘制演化图")
            return
        
        # 按交互对分组
        trust_by_pair = defaultdict(list)
        for record in self.trust_history:
            pair = (record['from_agent'], record['to_agent'])
            trust_by_pair[pair].append({
                'interaction': record['interaction'],
                'trust': record['trust_after'],
                'from_name': record['from_name'],
                'to_name': record['to_name']
            })
        
        # 创建图形
        fig, ax = plt.subplots(figsize=(14, 8))
        
        # 为每个交互对绘制一条线
        colors = plt.cm.tab10(np.linspace(0, 1, len(trust_by_pair)))
        for idx, (pair, records) in enumerate(sorted(trust_by_pair.items())):
            records.sort(key=lambda x: x['interaction'])
            interactions = [r['interaction'] for r in records]
            trusts = [r['trust'] for r in records]
            
            from_name = records[0]['from_name']
            to_name = records[0]['to_name']
            label = f"{from_name} → {to_name}"
            
            ax.plot(interactions, trusts, marker='o', linewidth=2, 
                   markersize=6, label=label, color=colors[idx], alpha=0.8)
        
        ax.set_xlabel('Interaction Number', fontsize=12, fontweight='bold')
        ax.set_ylabel('Trust Value', fontsize=12, fontweight='bold')
        ax.set_title('Trust Evolution Over Interactions (RL-Enhanced)', fontsize=16, fontweight='bold', pad=20)
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=9)
        ax.set_ylim([0, 1])
        
        # 添加信任阈值线
        ax.axhline(y=0.5, color='gray', linestyle='--', alpha=0.5, label='Medium Trust Threshold')
        ax.axhline(y=0.4, color='orange', linestyle='--', alpha=0.5, label='Low Trust Threshold')
        
        plt.tight_layout()
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        print(f"信任演化图已保存到: {output_file}")
        plt.close()
    
    def plot_blockchain_stats(self, output_file: str = 'blockchain_stats.png'):
        """绘制区块链统计图"""
        if not self.interactions:
            print("没有交互数据，无法绘制区块链统计图")
            return
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Blockchain Interaction Statistics', fontsize=16, fontweight='bold')
        
        # 1. 交互类型统计
        ax1 = axes[0, 0]
        interaction_types = defaultdict(int)
        for interaction in self.interactions:
            interaction_types[interaction.get('type', 'unknown')] += 1
        
        if interaction_types:
            types = list(interaction_types.keys())
            counts = list(interaction_types.values())
            colors = ['#6bcf7f' if t == 'normal' else '#ff6b6b' for t in types]
            ax1.bar(types, counts, color=colors, alpha=0.7, edgecolor='black')
            ax1.set_title('Interaction Types', fontweight='bold')
            ax1.set_ylabel('Count')
            ax1.set_xlabel('Type')
            for i, v in enumerate(counts):
                ax1.text(i, v, str(v), ha='center', va='bottom', fontweight='bold')
        
        # 2. 攻击检测统计
        ax2 = axes[0, 1]
        attacks = [i for i in self.interactions if i.get('type') == 'attack']
        if attacks:
            detected = sum(1 for a in attacks if a.get('detected', False))
            not_detected = len(attacks) - detected
            
            labels = ['Detected', 'Not Detected']
            sizes = [detected, not_detected]
            colors = ['#ff6b6b', '#ffd93d']
            explode = (0.1, 0)
            
            ax2.pie(sizes, explode=explode, labels=labels, colors=colors,
                   autopct='%1.1f%%', startangle=90, shadow=True)
            ax2.set_title('Attack Detection Rate', fontweight='bold')
        else:
            ax2.text(0.5, 0.5, 'No Attack Data', ha='center', va='center', 
                    transform=ax2.transAxes, fontsize=12)
            ax2.set_title('Attack Detection Rate', fontweight='bold')
        
        # 3. 智能体交互频率
        ax3 = axes[1, 0]
        agent_interactions = defaultdict(int)
        for interaction in self.interactions:
            from_agent = interaction.get('from_agent', 'unknown')
            agent_name = self.agents.get(from_agent, from_agent)
            agent_interactions[agent_name] += 1
        
        if agent_interactions:
            agents = list(agent_interactions.keys())
            counts = list(agent_interactions.values())
            ax3.barh(agents, counts, color='#4ecdc4', alpha=0.7, edgecolor='black')
            ax3.set_title('Agent Interaction Frequency', fontweight='bold')
            ax3.set_xlabel('Number of Interactions')
            for i, v in enumerate(counts):
                ax3.text(v, i, str(v), ha='left', va='center', fontweight='bold')
        
        # 4. 交互结果统计
        ax4 = axes[1, 1]
        results = defaultdict(int)
        for interaction in self.interactions:
            result = interaction.get('result', 'unknown')
            results[result] += 1
        
        if results:
            result_types = list(results.keys())
            result_counts = list(results.values())
            colors_map = {'success': '#6bcf7f', 'failure': '#ff6b6b', 'partial': '#ffd93d', 'blocked': '#ff6b6b'}
            colors = [colors_map.get(r, '#95e1d3') for r in result_types]
            ax4.bar(result_types, result_counts, color=colors, alpha=0.7, edgecolor='black')
            ax4.set_title('Interaction Results', fontweight='bold')
            ax4.set_ylabel('Count')
            ax4.set_xlabel('Result')
            for i, v in enumerate(result_counts):
                ax4.text(i, v, str(v), ha='center', va='bottom', fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        print(f"区块链统计图已保存到: {output_file}")
        plt.close()
    
    def plot_trust_heatmap(self, output_file: str = 'trust_heatmap.png'):
        """绘制信任值热力图"""
        if not self.trust_relationships:
            print("没有信任关系数据，无法绘制热力图")
            return
        
        # 获取所有智能体
        all_agents = set()
        for from_agent, to_agent in self.trust_relationships.keys():
            all_agents.add(from_agent)
            all_agents.add(to_agent)
        
        all_agents = sorted(list(all_agents))
        n = len(all_agents)
        
        # 创建信任矩阵
        trust_matrix = np.zeros((n, n))
        agent_names = []
        
        for i, from_agent in enumerate(all_agents):
            agent_names.append(self.agents.get(from_agent, from_agent))
            for j, to_agent in enumerate(all_agents):
                if (from_agent, to_agent) in self.trust_relationships:
                    trust_matrix[i, j] = self.trust_relationships[(from_agent, to_agent)]
                else:
                    trust_matrix[i, j] = np.nan  # 没有交互关系
        
        # 绘制热力图
        fig, ax = plt.subplots(figsize=(10, 8))
        
        im = ax.imshow(trust_matrix, cmap='RdYlGn', vmin=0, vmax=1, aspect='auto')
        
        # 添加数值标注
        for i in range(n):
            for j in range(n):
                if not np.isnan(trust_matrix[i, j]):
                    text = ax.text(j, i, f'{trust_matrix[i, j]:.2f}',
                                 ha="center", va="center", color="black", fontweight='bold')
        
        # 设置标签
        ax.set_xticks(np.arange(n))
        ax.set_yticks(np.arange(n))
        ax.set_xticklabels(agent_names, rotation=45, ha='right')
        ax.set_yticklabels(agent_names)
        
        ax.set_xlabel('To Agent', fontsize=12, fontweight='bold')
        ax.set_ylabel('From Agent', fontsize=12, fontweight='bold')
        ax.set_title('Trust Value Heatmap\n(From Agent → To Agent)', 
                    fontsize=16, fontweight='bold', pad=20)
        
        # 添加颜色条
        cbar = plt.colorbar(im, ax=ax)
        cbar.set_label('Trust Value', rotation=270, labelpad=20, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        print(f"信任热力图已保存到: {output_file}")
        plt.close()
    
    def generate_all_visualizations(self, output_dir: str = 'visualizations'):
        """生成所有可视化图表"""
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        print("\n" + "="*60)
        print("开始生成可视化图表...")
        print("="*60)
        
        # 解析数据
        if self.log_file and os.path.exists(self.log_file):
            self.parse_log_file(self.log_file)
        
        if self.blockchain_file and os.path.exists(self.blockchain_file):
            self.parse_blockchain_file(self.blockchain_file)
        
        # 生成各种图表
        if self.trust_relationships:
            self.plot_trust_network(os.path.join(output_dir, 'trust_network.png'))
            self.plot_trust_heatmap(os.path.join(output_dir, 'trust_heatmap.png'))
        
        if self.trust_history:
            self.plot_trust_evolution(os.path.join(output_dir, 'trust_evolution.png'))
        
        if self.interactions:
            self.plot_blockchain_stats(os.path.join(output_dir, 'blockchain_stats.png'))
        
        print("\n" + "="*60)
        print("所有可视化图表已生成完成！")
        print(f"输出目录: {output_dir}")
        print("="*60)


def find_latest_files(scenario: str = 'scenario6'):
    """查找最新的日志和区块链文件"""
    # 查找最新的日志文件
    log_dir = Path('logs')
    log_files = list(log_dir.glob(f'{scenario}_*.log')) if log_dir.exists() else []
    latest_log = max(log_files, key=lambda p: p.stat().st_mtime) if log_files else None
    
    # 查找区块链文件
    blockchain_file = Path(f'blockchain/storage/{scenario}.json')
    blockchain_file = blockchain_file if blockchain_file.exists() else None
    
    return latest_log, blockchain_file


def main():
    """主函数"""
    import sys
    
    print("="*60)
    print("Safe-A2A 信任关系可视化工具")
    print("="*60)
    
    # 支持命令行参数指定场景
    scenario = 'scenario6'
    if len(sys.argv) > 1:
        scenario = sys.argv[1]
        if not scenario.startswith('scenario'):
            scenario = f'scenario{scenario}'
    
    print(f"使用场景: {scenario}")
    
    # 查找最新文件
    log_file, blockchain_file = find_latest_files(scenario)
    
    if log_file:
        print(f"找到日志文件: {log_file}")
    else:
        print("未找到日志文件")
    
    if blockchain_file:
        print(f"找到区块链文件: {blockchain_file}")
    else:
        print("未找到区块链文件")
    
    if not log_file and not blockchain_file:
        print("\n错误: 未找到任何数据文件！")
        print(f"请先运行场景生成数据: python quick_start.py {scenario.replace('scenario', '')}")
        return
    
    # 创建可视化器
    visualizer = TrustVisualizer(
        log_file=str(log_file) if log_file else None,
        blockchain_file=str(blockchain_file) if blockchain_file else None
    )
    
    # 生成所有可视化图表
    output_dir = f'visualizations/{scenario}'
    visualizer.generate_all_visualizations(output_dir=output_dir)
    
    print(f"\n可视化图表已保存到: {output_dir}/")
    print("\n生成的图表:")
    print("  - trust_network.png     信任关系网络图")
    print("  - trust_evolution.png   信任演化图")
    print("  - trust_heatmap.png     信任热力图")
    print("  - blockchain_stats.png 区块链统计图")


if __name__ == "__main__":
    main()

