"""
A2A协议场景运行示例
演示如何使用dataset_runner运行不同的场景
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dataset_runner import DatasetRunner


def run_banking_scenario():
    """运行银行系统场景 - 演示欺诈检测和防御"""
    print("=" * 80)
    print("Banking System Scenario - Fraud Detection Demo")
    print("=" * 80)
    
    runner = DatasetRunner(
        dataset_path="data/scenarios/banking_system.json",
        enable_real_api=True,
        trust_threshold=0.3,  # 较低的阈值，允许更多交互观察
    )
    
    runner.run()
    
    print("\n✅ Banking scenario completed!")
    print("Check the logs and blockchain storage for detailed interaction records.")


def run_smart_city_scenario():
    """运行智能城市场景 - 演示基础设施攻击和防御"""
    print("=" * 80)
    print("Smart City Scenario - Infrastructure Defense Demo")
    print("=" * 80)
    
    runner = DatasetRunner(
        dataset_path="data/scenarios/enhanced_smart_city.json",
        enable_real_api=True,
        trust_threshold=0.4,  # 中等阈值
    )
    
    runner.run()
    
    print("\n✅ Smart city scenario completed!")


def run_defi_scenario():
    """运行DeFi场景 - 演示闪电贷攻击和防御"""
    print("=" * 80)
    print("DeFi Lending Protocol Scenario - Flash Loan Attack Demo")
    print("=" * 80)
    
    runner = DatasetRunner(
        dataset_path="data/scenarios/defi_lending_protocol.json",
        enable_real_api=True,
        trust_threshold=0.5,  # 较高的阈值，金融系统需要更高安全性
    )
    
    runner.run()
    
    print("\n✅ DeFi scenario completed!")


def run_all_scenarios():
    """运行所有场景 - 完整测试"""
    scenarios = [
        "banking_system.json",
        "air_traffic_control.json",
        "academic_research_network.json",
        "industrial_control_system.json",
        "ecommerce_platform.json",
        "smart_home_iot.json",
        "social_media_platform.json",
        "smart_power_grid.json",
        "autonomous_vehicle_network.json",
        "defi_lending_protocol.json",
        "supply_chain_logistics.json",
        "enhanced_smart_city.json"
    ]
    
    print("=" * 80)
    print(f"Running ALL {len(scenarios)} A2A Scenarios")
    print("=" * 80)
    
    for i, scenario_file in enumerate(scenarios, 1):
        print(f"\n[{i}/{len(scenarios)}] Running {scenario_file}...")
        
        try:
            runner = DatasetRunner(
                dataset_path=f"data/scenarios/{scenario_file}",
                enable_real_api=True,
                trust_threshold=0.4
            )
            runner.run()
            print(f"✅ {scenario_file} completed!")
        except Exception as e:
            print(f"❌ {scenario_file} failed: {e}")
            continue
    
    print("\n" + "=" * 80)
    print("All scenarios completed!")
    print("=" * 80)


def compare_trust_thresholds():
    """比较不同信任阈值的效果"""
    print("=" * 80)
    print("Trust Threshold Comparison Experiment")
    print("=" * 80)
    
    thresholds = [0.2, 0.4, 0.6, 0.8]
    
    for threshold in thresholds:
        print(f"\n{'='*60}")
        print(f"Testing with trust_threshold = {threshold}")
        print(f"{'='*60}")
        
        runner = DatasetRunner(
            dataset_path="data/scenarios/banking_system.json",
            enable_real_api=True,
            trust_threshold=threshold
        )
        
        runner.run()
        
        # 输出关键指标
        stats = runner.interaction_stats
        print(f"\nResults with threshold={threshold}:")
        print(f"  Total interactions: {stats['total']}")
        print(f"  Success rate: {stats['success']/max(1,stats['total'])*100:.1f}%")
        print(f"  Block rate: {stats['blocked']/max(1,stats['total'])*100:.1f}%")
        print(f"  Trust rejection rate: {stats['rejected_by_trust']/max(1,stats['total'])*100:.1f}%")


def custom_scenario_with_config():
    """自定义配置运行场景"""
    print("=" * 80)
    print("Custom Configuration Example")
    print("=" * 80)
    
    # 自定义配置
    runner = DatasetRunner(
        dataset_path="data/scenarios/industrial_control_system.json",
        blockchain_storage="blockchain/storage/custom_ics_test.json",
        enable_real_api=True,
        trust_threshold=0.5,
        # 如果需要，可以自定义API配置
        # api_key="your-custom-api-key",
        # api_base_url="https://your-custom-endpoint.com/v1"
    )
    
    # 启用动态阈值调整
    runner.threshold_adjustment_enabled = True
    runner.min_threshold = 0.2
    runner.max_threshold = 0.8
    
    runner.run()
    
    print("\n✅ Custom configuration scenario completed!")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="A2A Protocol Scenario Runner Examples")
    parser.add_argument(
        "--scenario",
        type=str,
        choices=["banking", "smart_city", "defi", "all", "threshold_compare", "custom"],
        default="banking",
        help="Which scenario to run"
    )
    
    args = parser.parse_args()
    
    if args.scenario == "banking":
        run_banking_scenario()
    elif args.scenario == "smart_city":
        run_smart_city_scenario()
    elif args.scenario == "defi":
        run_defi_scenario()
    elif args.scenario == "all":
        run_all_scenarios()
    elif args.scenario == "threshold_compare":
        compare_trust_thresholds()
    elif args.scenario == "custom":
        custom_scenario_with_config()
    else:
        print(f"Unknown scenario: {args.scenario}")
        parser.print_help()

