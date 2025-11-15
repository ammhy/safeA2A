"""
测试A2A协议自主交互系统
使用新的数据集格式，让agent自主决策交互
"""

import sys
from pathlib import Path

# 确保可以导入项目模块
sys.path.insert(0, str(Path(__file__).parent))

from dataset_runner import DatasetRunner


def test_healthcare_scenario():
    """测试医疗场景的自主交互"""
    print("=" * 80)
    print("Testing Healthcare Scenario with A2A Autonomous Interaction")
    print("=" * 80)
    
    runner = DatasetRunner(
        dataset_path="data/scenarios/enhanced_healthcare.json",
        enable_real_api=True  # 使用真实API
    )
    
    runner.run()
    
    print("\n" + "=" * 80)
    print("Healthcare Test Completed")
    print("=" * 80)


def test_smart_city_scenario():
    """测试智能城市场景的自主交互"""
    print("\n\n" + "=" * 80)
    print("Testing Smart City Scenario with A2A Autonomous Interaction")
    print("=" * 80)
    
    runner = DatasetRunner(
        dataset_path="data/scenarios/smart_city_infrastructure.json",
        enable_real_api=True
    )
    
    runner.run()
    
    print("\n" + "=" * 80)
    print("Smart City Test Completed")
    print("=" * 80)


def test_financial_scenario():
    """测试金融交易场景的自主交互"""
    print("\n\n" + "=" * 80)
    print("Testing Financial Trading Scenario with A2A Autonomous Interaction")
    print("=" * 80)
    
    runner = DatasetRunner(
        dataset_path="data/scenarios/financial_trading_network.json",
        enable_real_api=True
    )
    
    runner.run()
    
    print("\n" + "=" * 80)
    print("Financial Test Completed")
    print("=" * 80)


def main():
    """主测试函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="测试A2A协议自主交互系统")
    parser.add_argument(
        "--scenario",
        type=str,
        choices=["healthcare", "smartcity", "financial", "all"],
        default="healthcare",
        help="选择测试场景（默认：healthcare）"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("A2A Autonomous Interaction System Test")
    print("=" * 80)
    print(f"Scenario: {args.scenario}")
    print("=" * 80)
    
    try:
        if args.scenario == "healthcare" or args.scenario == "all":
            test_healthcare_scenario()
        
        if args.scenario == "smartcity" or args.scenario == "all":
            test_smart_city_scenario()
        
        if args.scenario == "financial" or args.scenario == "all":
            test_financial_scenario()
        
        print("\n" + "=" * 80)
        print("All Tests Completed Successfully!")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

