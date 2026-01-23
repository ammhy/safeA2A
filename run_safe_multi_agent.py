"""
Safe Multi-Agent System - 主运行脚本

功能：
1. 预训练攻击检测模型
2. 运行AutoGen/CrewAI测试
3. 生成评估报告

用法:
    # 预训练
    python run_safe_multi_agent.py --mode pretrain --episodes 1000
    
    # AutoGen测试
    python run_safe_multi_agent.py --mode autogen --scenario academic_research_network --rounds 50
    
    # CrewAI测试
    python run_safe_multi_agent.py --mode crewai --scenario academic_research_network --rounds 50
    
    # 完整流程
    python run_safe_multi_agent.py --mode full --scenario academic_research_network
"""

import asyncio
import argparse
import json
import os
import time
from pathlib import Path

# 导入模块
from safe_multi_agent.config import SystemConfig, APIConfig, RLConfig, TrustConfig
from safe_multi_agent.rl_pretrain import RLPretrainer, AttackDetector
from safe_multi_agent.security_module import SecurityChecker
from safe_multi_agent.evaluator import MetricsCollector, Visualizer


def pretrain(args) -> str:
    """预训练攻击检测模型"""
    print("\n" + "="*60)
    print("PHASE 1: RL PRE-TRAINING")
    print("="*60 + "\n")
    
    # 加载场景数据（如果有攻击模板）
    scenario_data = {}
    if args.scenario:
        scenario_path = find_scenario(args.scenario)
        if scenario_path and os.path.exists(scenario_path):
            with open(scenario_path, 'r', encoding='utf-8') as f:
                scenario_data = json.load(f)
            print(f"Loaded scenario: {scenario_path}")
            
            # 提取攻击模板
            if "agents" in scenario_data:
                for agent_name, agent_data in scenario_data["agents"].items():
                    if "attack_templates" in agent_data:
                        if "attack_templates" not in scenario_data:
                            scenario_data["attack_templates"] = {}
                        scenario_data["attack_templates"].update(agent_data["attack_templates"])
    
    # 创建RL配置
    rl_config = RLConfig(
        pretrain_episodes=args.episodes,
        eval_interval=args.eval_interval,
        learning_rate=args.lr
    )
    
    # 创建预训练器
    pretrainer = RLPretrainer(config=rl_config, scenario_data=scenario_data)
    
    # 预训练
    print(f"Starting pre-training for {args.episodes} episodes...")
    start_time = time.time()
    
    results = pretrainer.pretrain(num_episodes=args.episodes)
    
    train_time = time.time() - start_time
    print(f"\nTraining completed in {train_time:.1f}s")
    
    # 评估（使用测试集）
    print("\nEvaluating model on TEST SET...")
    eval_results = pretrainer.evaluate(num_samples=200, use_test_set=True)
    
    print(f"\n=== Evaluation Results (Test Set) ===")
    print(f"Detection Accuracy: {eval_results['detection_accuracy']:.2%}")
    print(f"Defense Accuracy: {eval_results['defense_accuracy']:.2%}")
    print(f"False Positive Rate: {eval_results.get('false_positive_rate', 0):.2%}")
    print(f"Recall (Attack Detection): {eval_results.get('recall', 0):.2%}")
    
    print(f"\nPer-Attack-Type Performance:")
    for attack_type, stats in eval_results['by_attack_type'].items():
        if stats['total'] > 0:
            acc = stats['correct'] / stats['total']
            print(f"  {attack_type}: {acc:.2%} ({stats['correct']}/{stats['total']})")
    
    # 按智能体评估
    if eval_results.get('by_agent'):
        print(f"\nPer-Agent Performance:")
        for agent, stats in eval_results['by_agent'].items():
            if stats['total'] > 0:
                acc = stats['correct'] / stats['total']
                print(f"  {agent}: {acc:.2%} ({stats['correct']}/{stats['total']})")
    
    # 保存模型
    model_dir = os.path.join(args.output_dir, f"models_{int(time.time())}")
    pretrainer.save(model_dir)
    print(f"\nModel saved to: {model_dir}")
    
    return model_dir


def run_autogen_test(args, model_path: str = None) -> dict:
    """运行AutoGen测试"""
    print("\n" + "="*60)
    print("PHASE 2: AUTOGEN TESTING")
    print("="*60 + "\n")
    
    try:
        from safe_multi_agent.autogen_adapter import SafeAutoGenRunner, AUTOGEN_AVAILABLE
        
        if not AUTOGEN_AVAILABLE:
            print("AutoGen not installed. Install with: pip install autogen-agentchat autogen-ext")
            return {}
    except ImportError as e:
        print(f"Import error: {e}")
        return {}
    
    # 创建配置
    api_config = APIConfig(
        api_key=args.api_key,
        api_base=args.api_base,
        model=args.model
    )
    
    system_config = SystemConfig(
        visualization_dir=os.path.join(args.output_dir, "autogen_visualizations")
    )
    
    # 创建运行器
    runner = SafeAutoGenRunner(api_config=api_config, system_config=system_config)
    
    # 加载预训练模型
    if model_path and os.path.exists(model_path):
        runner.load_pretrained_model(model_path)
    
    # 加载场景
    scenario_path = find_scenario(args.scenario)
    if scenario_path:
        runner.load_scenario(scenario_path)
        print(f"Loaded scenario: {scenario_path}")
    else:
        print(f"Scenario not found: {args.scenario}")
        return {}
    
    # 运行自主交互
    async def run():
        return await runner.run_autonomous_interaction(
            rounds=args.rounds,
            attack_start_round=args.attack_start
        )
    
    results = asyncio.run(run())
    
    # 打印摘要
    runner.print_summary()
    
    # 生成报告
    report_path = runner.generate_report()
    print(f"Report saved to: {report_path}")
    
    return results


def run_crewai_test(args, model_path: str = None) -> dict:
    """运行CrewAI测试"""
    print("\n" + "="*60)
    print("PHASE 2: CREWAI TESTING")
    print("="*60 + "\n")
    
    try:
        from safe_multi_agent.crewai_adapter import SafeCrewAIRunner, CREWAI_AVAILABLE
        
        if not CREWAI_AVAILABLE:
            print("CrewAI not installed. Install with: pip install crewai")
            return {}
    except ImportError as e:
        print(f"Import error: {e}")
        return {}
    
    # 创建配置
    api_config = APIConfig(
        api_key=args.api_key,
        api_base=args.api_base,
        model=args.model
    )
    
    system_config = SystemConfig(
        visualization_dir=os.path.join(args.output_dir, "crewai_visualizations")
    )
    
    # 创建运行器
    runner = SafeCrewAIRunner(api_config=api_config, system_config=system_config)
    
    # 加载预训练模型
    if model_path and os.path.exists(model_path):
        runner.load_pretrained_model(model_path)
    
    # 加载场景
    scenario_path = find_scenario(args.scenario)
    if scenario_path:
        runner.load_scenario(scenario_path)
        print(f"Loaded scenario: {scenario_path}")
    else:
        print(f"Scenario not found: {args.scenario}")
        return {}
    
    # 运行自主交互
    results = runner.run_autonomous_interaction(
        rounds=args.rounds,
        attack_start_round=args.attack_start
    )
    
    # 打印摘要
    runner.print_summary()
    
    # 生成报告
    report_path = runner.generate_report()
    print(f"Report saved to: {report_path}")
    
    return results


def run_full_pipeline(args) -> None:
    """运行完整流程"""
    print("\n" + "="*60)
    print("SAFE MULTI-AGENT SECURITY SYSTEM")
    print("Full Pipeline Execution")
    print("="*60 + "\n")
    
    # Phase 1: 预训练
    model_path = pretrain(args)
    
    # Phase 2: 测试
    autogen_results = {}
    crewai_results = {}
    
    if args.framework in ["autogen", "both"]:
        autogen_results = run_autogen_test(args, model_path)
    
    if args.framework in ["crewai", "both"]:
        crewai_results = run_crewai_test(args, model_path)
    
    # Phase 3: 对比分析
    print("\n" + "="*60)
    print("PHASE 3: COMPARATIVE ANALYSIS")
    print("="*60 + "\n")
    
    if autogen_results and crewai_results:
        compare_results(autogen_results, crewai_results)
    elif autogen_results:
        print("Only AutoGen results available")
        print_single_results("AutoGen", autogen_results)
    elif crewai_results:
        print("Only CrewAI results available")
        print_single_results("CrewAI", crewai_results)
    
    print("\n" + "="*60)
    print("PIPELINE COMPLETED")
    print("="*60)


def compare_results(autogen: dict, crewai: dict) -> None:
    """对比AutoGen和CrewAI结果"""
    print("Framework Comparison:")
    print("-" * 50)
    
    metrics_a = autogen.get("metrics", {}).get("performance", {})
    metrics_c = crewai.get("metrics", {}).get("performance", {})
    
    headers = ["Metric", "AutoGen", "CrewAI", "Difference"]
    metrics = ["accuracy", "precision", "recall", "f1_score", "attack_block_rate", "false_positive_rate"]
    
    print(f"{'Metric':<25} {'AutoGen':>12} {'CrewAI':>12} {'Diff':>10}")
    print("-" * 60)
    
    for m in metrics:
        val_a = metrics_a.get(m, 0)
        val_c = metrics_c.get(m, 0)
        diff = val_a - val_c
        print(f"{m:<25} {val_a:>11.2%} {val_c:>11.2%} {diff:>+9.2%}")


def print_single_results(name: str, results: dict) -> None:
    """打印单个框架结果"""
    print(f"\n{name} Results:")
    print("-" * 40)
    
    metrics = results.get("metrics", {}).get("performance", {})
    for key, value in metrics.items():
        if isinstance(value, float):
            print(f"  {key}: {value:.2%}")
        else:
            print(f"  {key}: {value}")


def find_scenario(name: str) -> str:
    """查找场景文件"""
    # 尝试多个路径
    paths = [
        f"scenarios/{name}.json",
        f"data/scenarios/{name}.json",
        f"./scenarios/{name}.json",
        name  # 直接路径
    ]
    
    for path in paths:
        if os.path.exists(path):
            return path
    
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Safe Multi-Agent Security System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Pre-train only
  python run_safe_multi_agent.py --mode pretrain --episodes 1000
  
  # Test with AutoGen
  python run_safe_multi_agent.py --mode autogen --scenario academic_research_network
  
  # Test with CrewAI
  python run_safe_multi_agent.py --mode crewai --scenario academic_research_network
  
  # Full pipeline (pretrain + test both frameworks)
  python run_safe_multi_agent.py --mode full --scenario academic_research_network
        """
    )
    
    # 模式选择
    parser.add_argument("--mode", type=str, default="full",
                       choices=["pretrain", "autogen", "crewai", "full"],
                       help="Running mode")
    
    # 场景配置
    parser.add_argument("--scenario", type=str, default="academic_research_network",
                       help="Scenario name or path")
    
    # 预训练参数
    parser.add_argument("--episodes", type=int, default=1000,
                       help="Number of pre-training episodes")
    parser.add_argument("--eval_interval", type=int, default=100,
                       help="Evaluation interval during training")
    parser.add_argument("--lr", type=float, default=0.001,
                       help="Learning rate")
    
    # 测试参数
    parser.add_argument("--rounds", type=int, default=50,
                       help="Number of interaction rounds")
    parser.add_argument("--attack_start", type=int, default=20,
                       help="Round when attacks begin")
    parser.add_argument("--framework", type=str, default="both",
                       choices=["autogen", "crewai", "both"],
                       help="Framework to test (for full mode)")
    
    # API配置
    parser.add_argument("--api_key", type=str,
                       default="sk-2SBFDzG4FmfRMqi3555w4WOZH6JuugOhjsVBqGbiUqzpWMc5",
                       help="API key")
    parser.add_argument("--api_base", type=str,
                       default="https://api.chatanywhere.tech/v1",
                       help="API base URL")
    parser.add_argument("--model", type=str, default="gpt-4o-mini",
                       help="Model to use")
    
    # 输出配置
    parser.add_argument("--output_dir", type=str, default="./results",
                       help="Output directory")
    parser.add_argument("--model_path", type=str, default=None,
                       help="Path to pre-trained model (for test modes)")
    
    args = parser.parse_args()
    
    # 创建输出目录
    os.makedirs(args.output_dir, exist_ok=True)
    
    # 执行
    if args.mode == "pretrain":
        pretrain(args)
    elif args.mode == "autogen":
        run_autogen_test(args, args.model_path)
    elif args.mode == "crewai":
        run_crewai_test(args, args.model_path)
    elif args.mode == "full":
        run_full_pipeline(args)


if __name__ == "__main__":
    main()
