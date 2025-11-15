"""
运行银行系统场景
"""

import sys
from pathlib import Path

# 确保可以导入项目模块
sys.path.insert(0, str(Path(__file__).parent))

from dataset_runner import DatasetRunner

def main():
    """运行银行系统场景"""
    print("=" * 80)
    print("Running Banking System Scenario")
    print("=" * 80)
    
    runner = DatasetRunner(
        dataset_path="data/scenarios/banking_system.json",
        enable_real_api=True
    )
    
    runner.run()
    
    print("\n" + "=" * 80)
    print("Banking Scenario Test Completed")
    print("=" * 80)

if __name__ == "__main__":
    main()

