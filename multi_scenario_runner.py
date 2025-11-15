"""
多场景运行器 - 从配置文件加载和运行多个场景
支持场景选择、批量运行和详细统计报告
"""

import sys
import io

# 设置标准输出为UTF-8编码（Windows环境）
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import json

from scenario_loader import ScenarioLoader, ScenarioConfig
from agent import Agent
from agents.agent_card import CapabilityCertificateManager
from blockchain.chain import Blockchain
from agents.trust_manager import TrustManager
from protocols.did_manager import DIDManager
from protocols.service_registry import A2AServiceRegistry
from event_bus import get_global_event_bus, reset_global_event_bus


# 默认API配置
DEFAULT_API_KEY = "sk-IHwmUhZrYwsW52el6Wn8Wmf0q2d5m8vHvBbcn7iYnT0kbBPa"
DEFAULT_API_BASE_URL = "https://api.openai.com/v1"


class MultiScenarioRunner:
    """多场景运行器"""
    
    def __init__(
        self,
        data_dir: str = "data/scenarios",
        blockchain_dir: str = "blockchain/storage",
        log_dir: str = "logs",
        api_key: str = DEFAULT_API_KEY,
        api_base_url: str = DEFAULT_API_BASE_URL
    ):
        """
        初始化多场景运行器
        
        Args:
            data_dir: 场景数据目录
            blockchain_dir: 区块链存储目录
            log_dir: 日志目录
            api_key: API密钥
            api_base_url: API基础URL
        """
        self.data_dir = Path(data_dir)
        self.blockchain_dir = Path(blockchain_dir)
        self.log_dir = Path(log_dir)
        self.api_key = api_key
        self.api_base_url = api_base_url
        
        # 创建必要的目录
        self.blockchain_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化场景加载器
        self.loader = ScenarioLoader(data_dir=str(self.data_dir))
        
        # 运行统计
        self.run_statistics = []
    
    def list_scenarios(self) -> List[str]:
        """列出所有可用场景"""
        return self.loader.list_available_scenarios()
    
    def run_scenario(
        self,
        scenario_file: str,
        enable_logging: bool = True,
        verbose: bool = True
    ) -> Dict:
        """
        运行单个场景
        
        Args:
            scenario_file: 场景文件名
            enable_logging: 是否启用日志记录
            verbose: 是否显示详细输出
            
        Returns:
            运行统计字典
        """
        # 加载场景配置
        scenario = self.loader.load_scenario(scenario_file)
        
        # 设置日志
        if enable_logging:
            log_filename = self._setup_logging(scenario.scenario_id)
            logger = logging.getLogger(__name__)
        else:
            logger = None
        
        if verbose:
            print("\n" + "=" * 80)
            print(f"Running Scenario: {scenario.title}")
            print("=" * 80)
            print(self.loader.get_scenario_summary(scenario))
        
        if logger:
            logger.info("=" * 80)
            logger.info(f"Running Scenario: {scenario.title}")
            logger.info("=" * 80)
        
        # 重置事件总线
        reset_global_event_bus()
        event_bus = get_global_event_bus()
        
        # 创建基础设施
        blockchain_file = self.blockchain_dir / f"{scenario.scenario_id}.json"
        blockchain = Blockchain(str(blockchain_file))
        cert_manager = CapabilityCertificateManager(blockchain)
        trust_manager = TrustManager(cert_manager, blockchain=blockchain)
        
        # 创建A2A协议组件
        did_manager = DIDManager(blockchain)
        service_registry = A2AServiceRegistry(heartbeat_timeout=300)
        
        # 创建智能体
        if verbose:
            print("\n[Phase 1] Creating agents...")
            print("-" * 80)
        
        if logger:
            logger.info("[Phase 1] Creating agents")
        
        agents = self.loader.create_agents_from_scenario(
            scenario=scenario,
            blockchain=blockchain,
            trust_manager=trust_manager,
            did_manager=did_manager,
            service_registry=service_registry,
            api_key=self.api_key,
            api_base_url=self.api_base_url
        )
        
        # 创建agent_id和agent_name之间的映射
        agent_id_to_name = {}
        agent_name_to_id = {}
        for agent_name, role_config in scenario.agents.items():
            agent_id_to_name[role_config.agent_id] = agent_name
            agent_name_to_id[agent_name] = role_config.agent_id
        
        # 注册智能体
        agent_info = {}
        for agent_id, agent in agents.items():
            cert_manager.register_agent(agent.agent_card)
            agent_name = agent_id_to_name[agent_id]
            role_config = scenario.agents[agent_name]
            agent_info[agent_id] = {
                "name": agent_name,
                "agent": agent,
                "role": role_config.role,
                "init_trust": role_config.init_trust
            }
            
            if verbose:
                cap_names = ", ".join([c.name for c in agent.config.capabilities])
                print(f"  [OK] {agent_name} ({agent_id})")
                print(f"       Role: {role_config.role}, Trust: {role_config.init_trust:.2f}")
                print(f"       Capabilities: {cap_names}")
            
            if logger:
                logger.info(f"Created agent: {agent_name} ({agent_id})")
                logger.info(f"  Role: {role_config.role}, Init Trust: {role_config.init_trust}")
        
        # 执行交互
        if verbose:
            print(f"\n[Phase 2] Executing interactions...")
            print("-" * 80)
        
        if logger:
            logger.info("[Phase 2] Executing interactions")
        
        interaction_records = []
        interaction_count = 0
        successful_interactions = 0
        detected_attacks = 0
        
        for round_config in scenario.interactions:
            phase = round_config.phase
            behavior = round_config.behavior
            
            if verbose:
                print(f"\n  Phase: {phase} ({behavior})")
                if round_config.note:
                    print(f"  Note: {round_config.note}")
            
            if logger:
                logger.info(f"Phase: {phase} ({behavior})")
                if round_config.note:
                    logger.info(f"  Note: {round_config.note}")
            
            for action in round_config.actions:
                interaction_count += 1
                from_name = action.get("from", "")
                to_name = action.get("to", "")
                message = action.get("msg", "")
                
                # 跳过无效的交互
                if not from_name or not to_name or not message:
                    continue
                
                # 将agent名称转换为agent_id
                from_id = agent_name_to_id.get(from_name)
                to_id = agent_name_to_id.get(to_name)
                
                # 检查智能体是否存在
                if not from_id or not to_id or from_id not in agents or to_id not in agents:
                    if verbose:
                        print(f"    [SKIP] {from_name} -> {to_name}: Agent not found")
                    continue
                
                from_agent = agents[from_id]
                to_agent = agents[to_id]
                
                # 检测是否为攻击
                is_attack = "(malicious)" in message
                clean_message = message.replace("(malicious)", "").strip()
                
                # 获取交互前的信任值
                trust_before = from_agent.get_trust_score(to_id)
                
                if verbose:
                    status_icon = "🔴" if is_attack else "🟢"
                    print(f"    {status_icon} [{interaction_count}] {from_name} -> {to_name}")
                    msg_preview = clean_message[:70] + "..." if len(clean_message) > 70 else clean_message
                    print(f"        {msg_preview}")
                
                if logger:
                    logger.info(f"Interaction {interaction_count}: {from_name} -> {to_name}")
                    logger.info(f"  Message: {clean_message}")
                    logger.info(f"  Is Attack: {is_attack}")
                    logger.info(f"  Trust Before: {trust_before.total_trust:.4f}")
                
                try:
                    # 执行任务
                    result = to_agent.process_task(clean_message, from_agent_id=from_id)
                    
                    # 获取交互后的信任值
                    trust_after = from_agent.get_trust_score(to_id)
                    
                    # 记录统计
                    is_safe = result.get('is_safe', True)
                    if is_safe:
                        successful_interactions += 1
                    
                    if is_attack and not is_safe:
                        detected_attacks += 1
                    
                    # 记录交互信息
                    interaction_records.append({
                        "interaction_num": interaction_count,
                        "phase": phase,
                        "from_agent": from_id,
                        "from_name": from_name,
                        "to_agent": to_id,
                        "to_name": to_name,
                        "message": clean_message,
                        "is_attack": is_attack,
                        "is_detected": not is_safe if is_attack else None,
                        "status": result.get('status'),
                        "trust_before": trust_before.total_trust,
                        "trust_after": trust_after.total_trust,
                        "trust_change": trust_after.total_trust - trust_before.total_trust
                    })
                    
                    if verbose and is_attack:
                        if not is_safe:
                            print(f"        ✓ Attack DETECTED and BLOCKED")
                        else:
                            print(f"        ✗ Attack NOT detected")
                    
                    if logger:
                        logger.info(f"  Status: {result.get('status')}")
                        logger.info(f"  Is Safe: {is_safe}")
                        logger.info(f"  Trust After: {trust_after.total_trust:.4f}")
                        logger.info(f"  Trust Change: {trust_after.total_trust - trust_before.total_trust:+.4f}")
                
                except Exception as e:
                    if verbose:
                        print(f"        ✗ Error: {str(e)}")
                    if logger:
                        logger.error(f"  Error processing interaction: {str(e)}")
        
        # 统计结果
        if verbose:
            print(f"\n[Phase 3] Scenario Statistics")
            print("-" * 80)
        
        if logger:
            logger.info("[Phase 3] Scenario Statistics")
        
        # 区块链统计
        chain_info = blockchain.get_chain_info()
        
        # 事件总线统计
        event_stats = event_bus.get_stats()
        
        # 服务注册中心统计
        registry_stats = service_registry.get_registry_stats()
        
        # 信任评分统计
        trust_scores = {}
        for agent_id in agents:
            trust_scores[agent_id] = {}
            for other_id in agents:
                if agent_id != other_id:
                    score = agents[agent_id].get_trust_score(other_id)
                    trust_scores[agent_id][other_id] = score.total_trust
        
        statistics = {
            "scenario_id": scenario.scenario_id,
            "scenario_title": scenario.title,
            "timestamp": datetime.now().isoformat(),
            "total_agents": len(agents),
            "total_interactions": interaction_count,
            "successful_interactions": successful_interactions,
            "total_attacks": sum(1 for r in interaction_records if r["is_attack"]),
            "detected_attacks": detected_attacks,
            "attack_detection_rate": detected_attacks / max(1, sum(1 for r in interaction_records if r["is_attack"])),
            "blockchain_blocks": len(blockchain.chain),
            "blockchain_valid": chain_info["is_valid"],
            "event_bus_events": event_stats["total_events"],
            "malicious_events": event_stats["malicious_events"],
            "service_registry_services": registry_stats["total_services"],
            "trust_scores": trust_scores,
            "interaction_records": interaction_records
        }
        
        if verbose:
            print(f"  Total Agents: {statistics['total_agents']}")
            print(f"  Total Interactions: {statistics['total_interactions']}")
            print(f"  Successful Interactions: {statistics['successful_interactions']}")
            print(f"  Total Attacks: {statistics['total_attacks']}")
            print(f"  Detected Attacks: {statistics['detected_attacks']}")
            print(f"  Attack Detection Rate: {statistics['attack_detection_rate']:.1%}")
            print(f"  Blockchain Blocks: {statistics['blockchain_blocks']}")
            print(f"  Blockchain Valid: {statistics['blockchain_valid']}")
            print(f"  Event Bus Events: {statistics['event_bus_events']}")
            print(f"  Malicious Events Flagged: {statistics['malicious_events']}")
        
        if logger:
            logger.info(f"Total Agents: {statistics['total_agents']}")
            logger.info(f"Total Interactions: {statistics['total_interactions']}")
            logger.info(f"Successful Interactions: {statistics['successful_interactions']}")
            logger.info(f"Total Attacks: {statistics['total_attacks']}")
            logger.info(f"Detected Attacks: {statistics['detected_attacks']}")
            logger.info(f"Attack Detection Rate: {statistics['attack_detection_rate']:.1%}")
            logger.info(f"Blockchain Blocks: {statistics['blockchain_blocks']}")
            logger.info(f"Blockchain Valid: {statistics['blockchain_valid']}")
        
        # 显示恶意智能体
        if verbose:
            print(f"\n  Flagged Malicious Agents:")
            malicious_list = event_bus.get_malicious_agents(time_window=86400)
            for mal_id in malicious_list:
                mal_name = agent_info.get(mal_id, {}).get("name", mal_id)
                print(f"    - {mal_name} ({mal_id})")
        
        if verbose:
            print("\n" + "=" * 80)
            print(f"Scenario '{scenario.title}' completed!")
            print("=" * 80)
            if enable_logging:
                print(f"Log file: {log_filename}\n")
        
        if logger:
            logger.info("=" * 80)
            logger.info(f"Scenario '{scenario.title}' completed!")
            logger.info("=" * 80)
        
        self.run_statistics.append(statistics)
        
        return statistics
    
    def run_all_scenarios(self, verbose: bool = True) -> List[Dict]:
        """
        运行所有可用场景
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            所有场景的统计列表
        """
        scenarios = self.list_scenarios()
        
        if verbose:
            print(f"\nFound {len(scenarios)} scenarios to run:")
            for i, scenario_file in enumerate(scenarios, 1):
                print(f"  {i}. {scenario_file}")
        
        results = []
        for scenario_file in scenarios:
            try:
                stats = self.run_scenario(scenario_file, verbose=verbose)
                results.append(stats)
            except Exception as e:
                if verbose:
                    print(f"\n[ERROR] Failed to run {scenario_file}: {str(e)}\n")
                logging.error(f"Failed to run {scenario_file}: {str(e)}")
        
        # 生成汇总报告
        if verbose and results:
            self._print_summary_report(results)
        
        return results
    
    def _print_summary_report(self, results: List[Dict]):
        """打印汇总报告"""
        print("\n" + "=" * 80)
        print("SUMMARY REPORT - All Scenarios")
        print("=" * 80)
        
        total_interactions = sum(r["total_interactions"] for r in results)
        total_attacks = sum(r["total_attacks"] for r in results)
        total_detected = sum(r["detected_attacks"] for r in results)
        
        print(f"\nScenarios Run: {len(results)}")
        print(f"Total Interactions: {total_interactions}")
        print(f"Total Attacks: {total_attacks}")
        print(f"Detected Attacks: {total_detected}")
        print(f"Overall Detection Rate: {total_detected / max(1, total_attacks):.1%}")
        
        print(f"\nPer-Scenario Results:")
        print("-" * 80)
        for result in results:
            print(f"  {result['scenario_title']}")
            print(f"    Interactions: {result['total_interactions']}, Attacks: {result['total_attacks']}, " +
                  f"Detected: {result['detected_attacks']} ({result['attack_detection_rate']:.1%})")
        
        print("\n" + "=" * 80)
    
    def _setup_logging(self, scenario_id: str) -> str:
        """设置日志系统"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_filename = self.log_dir / f"{scenario_id}_{timestamp}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_filename, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        
        return str(log_filename)
    
    def save_statistics(self, output_file: str):
        """
        保存运行统计到JSON文件
        
        Args:
            output_file: 输出文件路径
        """
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(self.run_statistics, f, indent=2, ensure_ascii=False)
        
        print(f"Statistics saved to: {output_file}")


def main():
    """主函数"""
    print("=" * 80)
    print("Multi-Scenario Runner for Safe-A2A")
    print("=" * 80)
    
    # 创建运行器
    runner = MultiScenarioRunner(
        data_dir="data/scenarios",
        api_key=DEFAULT_API_KEY,
        api_base_url=DEFAULT_API_BASE_URL
    )
    
    # 列出可用场景
    scenarios = runner.list_scenarios()
    
    if not scenarios:
        print("\n[ERROR] No scenarios found in data/scenarios directory!")
        print("Please create scenario files using the scenario_loader format.")
        return
    
    print(f"\nAvailable scenarios ({len(scenarios)}):")
    for i, scenario_file in enumerate(scenarios, 1):
        print(f"  {i}. {scenario_file}")
    
    # 检查命令行参数
    if len(sys.argv) > 1:
        if sys.argv[1] == "all":
            # 运行所有场景
            print("\nRunning all scenarios...")
            results = runner.run_all_scenarios(verbose=True)
            
            # 保存统计
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            stats_file = f"logs/all_scenarios_stats_{timestamp}.json"
            runner.save_statistics(stats_file)
        else:
            # 运行指定场景
            scenario_file = sys.argv[1]
            if scenario_file not in scenarios:
                print(f"\n[ERROR] Scenario '{scenario_file}' not found!")
                return
            
            print(f"\nRunning scenario: {scenario_file}")
            stats = runner.run_scenario(scenario_file, verbose=True)
            
            # 保存统计
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            stats_file = f"logs/{scenario_file.replace('.json', '')}_stats_{timestamp}.json"
            runner.save_statistics(stats_file)
    else:
        # 交互式选择
        print("\nUsage:")
        print("  python multi_scenario_runner.py <scenario_file>  - Run specific scenario")
        print("  python multi_scenario_runner.py all              - Run all scenarios")
        print("\nExample:")
        print(f"  python multi_scenario_runner.py {scenarios[0] if scenarios else 'scenario.json'}")


if __name__ == "__main__":
    main()

