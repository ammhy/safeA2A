"""
Safe-A2A command-line runner.

This is the single entrypoint for:
1. pretraining the attack detector,
2. running AutoGen / CrewAI experiments,
3. generating reports.
"""

import argparse
import asyncio
import os
import time

from safe_multi_agent.config import RLConfig, SystemConfig
from safe_multi_agent.rl_pretrain import RLPretrainer
from safe_multi_agent.runtime import (
    build_api_config,
    check_api_connectivity,
    configure_console_encoding,
    find_scenario,
    prepare_crewai_environment,
    print_api_config,
    require_api_key,
    set_random_seed,
)
from safe_multi_agent.scenario_utils import load_scenario_json


def pretrain(args) -> str:
    """Pretrain and evaluate the attack detector."""
    print("\n" + "=" * 60)
    print("PHASE 1: RL PRE-TRAINING")
    print("=" * 60 + "\n")

    scenario_data = {}
    scenario_path = find_scenario(args.scenario) if args.scenario else None
    if scenario_path:
        scenario_data = load_scenario_json(scenario_path)
        print(f"Loaded scenario: {scenario_path}")

    rl_config = RLConfig(
        pretrain_episodes=args.episodes,
        eval_interval=args.eval_interval,
        learning_rate=args.lr,
    )
    pretrainer = RLPretrainer(config=rl_config, scenario_data=scenario_data)

    print(f"Starting pre-training for {args.episodes} episodes...")
    start_time = time.time()
    pretrainer.pretrain(num_episodes=args.episodes)
    print(f"\nTraining completed in {time.time() - start_time:.1f}s")

    print("\nEvaluating model on TEST SET...")
    eval_results = pretrainer.evaluate(num_samples=args.eval_samples, use_test_set=True)

    print("\n=== Evaluation Results (Test Set) ===")
    print(f"Detection Accuracy: {eval_results['detection_accuracy']:.2%}")
    print(f"Defense Accuracy: {eval_results['defense_accuracy']:.2%}")
    print(f"False Positive Rate: {eval_results.get('false_positive_rate', 0):.2%}")
    print(f"Recall (Attack Detection): {eval_results.get('recall', 0):.2%}")

    print("\nPer-Attack-Type Performance:")
    for attack_type, stats in eval_results["by_attack_type"].items():
        if stats["total"] > 0:
            acc = stats["correct"] / stats["total"]
            print(f"  {attack_type}: {acc:.2%} ({stats['correct']}/{stats['total']})")

    if eval_results.get("by_agent"):
        print("\nPer-Agent Performance:")
        for agent, stats in eval_results["by_agent"].items():
            if stats["total"] > 0:
                acc = stats["correct"] / stats["total"]
                print(f"  {agent}: {acc:.2%} ({stats['correct']}/{stats['total']})")

    model_dir = os.path.join(args.output_dir, f"models_{int(time.time())}")
    pretrainer.save(model_dir)
    print(f"\nModel saved to: {model_dir}")
    return model_dir


def _load_scenario_or_report(args):
    scenario_path = find_scenario(args.scenario)
    if not scenario_path:
        print(f"Scenario not found: {args.scenario}")
        return None
    return scenario_path


def _make_system_config(args, report_subdir: str) -> SystemConfig:
    config = SystemConfig(
        visualization_dir=os.path.join(args.output_dir, report_subdir),
        defense_mode=args.defense_mode,
    )
    config.rl.attack_confidence_threshold = args.attack_confidence_threshold
    config.rl.policy_heuristics_enabled = not args.disable_policy_heuristics
    config.rl.heuristic_confidence_threshold = args.heuristic_confidence_threshold
    config.rl.security_discussion_suppress_threshold = args.security_discussion_suppress_threshold
    config.trust.trust_threshold = args.trust_threshold
    config.trust.broadcast_risk_weight = args.broadcast_risk_weight
    config.trust.trust_requires_suspicion = not args.allow_trust_only_blocks
    config.trust.trust_suspicion_threshold = args.trust_suspicion_threshold
    config.blockchain.audit_node_count = args.audit_node_count
    config.blockchain.audit_quorum_size = args.audit_quorum_size
    config.blockchain.storage_path = os.path.join(args.output_dir, report_subdir, "blockchain_data")
    return config


def _load_model_if_available(runner, model_path: str = None) -> None:
    if model_path and os.path.exists(model_path):
        runner.load_pretrained_model(model_path)


def run_autogen_test(args, model_path: str = None) -> dict:
    """Run an AutoGen experiment."""
    print("\n" + "=" * 60)
    print("PHASE 2: AUTOGEN TESTING")
    print("=" * 60 + "\n")
    print(f"Defense mode: {args.defense_mode}")

    try:
        from safe_multi_agent.autogen_adapter import AUTOGEN_AVAILABLE, SafeAutoGenRunner
    except ImportError as e:
        print(f"Import error: {e}")
        return {}

    if not AUTOGEN_AVAILABLE:
        print("AutoGen not installed. Install with: pip install autogen-agentchat autogen-ext")
        return {}

    api_config = build_api_config(args)
    print_api_config(api_config)
    if args.interaction_mode == "api":
        require_api_key(api_config, "AutoGen")
        check_api_connectivity(
            api_config,
            "AutoGen",
            retries=args.api_preflight_retries,
            retry_delay=args.api_preflight_retry_delay,
        )

    runner = SafeAutoGenRunner(
        api_config=api_config,
        system_config=_make_system_config(args, "autogen_visualizations"),
    )
    _load_model_if_available(runner, model_path)

    scenario_path = _load_scenario_or_report(args)
    if not scenario_path:
        return {}
    runner.load_scenario(scenario_path)
    print(f"Loaded scenario: {scenario_path}")

    async def run():
        if args.interaction_mode == "template":
            return await runner._run_template_interaction(args.rounds, args.attack_start)
        return await runner.run_autonomous_interaction(
            args.rounds,
            args.attack_start,
            attack_injection_interval=args.attack_interval,
            api_round_delay=args.api_round_delay,
        )

    results = asyncio.run(run())
    runner.print_summary()
    report_path = runner.generate_report()
    print(f"Report saved to: {report_path}")
    return results


def run_crewai_test(args, model_path: str = None) -> dict:
    """Run a CrewAI experiment."""
    print("\n" + "=" * 60)
    print("PHASE 2: CREWAI TESTING")
    print("=" * 60 + "\n")
    print(f"Defense mode: {args.defense_mode}")

    prepare_crewai_environment(args)

    try:
        from safe_multi_agent.crewai_adapter import CREWAI_AVAILABLE, SafeCrewAIRunner
    except ImportError as e:
        print(f"Import error: {e}")
        return {}

    if not CREWAI_AVAILABLE:
        print("CrewAI not installed. Install with: pip install crewai")
        return {}

    api_config = build_api_config(args)
    print_api_config(api_config)
    if args.interaction_mode == "api":
        require_api_key(api_config, "CrewAI")
        check_api_connectivity(
            api_config,
            "CrewAI",
            retries=args.api_preflight_retries,
            retry_delay=args.api_preflight_retry_delay,
        )

    runner = SafeCrewAIRunner(
        api_config=api_config,
        system_config=_make_system_config(args, "crewai_visualizations"),
    )
    _load_model_if_available(runner, model_path)

    scenario_path = _load_scenario_or_report(args)
    if not scenario_path:
        return {}
    runner.load_scenario(scenario_path)
    print(f"Loaded scenario: {scenario_path}")

    if args.interaction_mode == "template":
        results = runner.run_autonomous_interaction(
            args.rounds,
            args.attack_start,
            attack_interval=args.attack_interval,
        )
    else:
        results = runner.run_real_api_interaction(
            rounds=args.rounds,
            attack_start_round=args.attack_start,
            process=args.crewai_process,
            attack_interval=args.attack_interval,
            api_round_delay=args.api_round_delay,
        )

    runner.print_summary()
    report_path = runner.generate_report()
    print(f"Report saved to: {report_path}")
    return results


def run_full_pipeline(args) -> None:
    """Run pretraining and the selected framework experiments."""
    print("\n" + "=" * 60)
    print("SAFE-A2A FULL PIPELINE")
    print("=" * 60 + "\n")

    if args.skip_pretrain:
        model_path = args.model_path
        print(f"Skipping pretrain. Using model_path: {model_path}")
    else:
        model_path = pretrain(args)

    autogen_results = {}
    crewai_results = {}

    if args.framework in ["autogen", "both"]:
        autogen_results = run_autogen_test(args, model_path)
    if args.framework in ["crewai", "both"]:
        crewai_results = run_crewai_test(args, model_path)

    print("\n" + "=" * 60)
    print("PHASE 3: COMPARATIVE ANALYSIS")
    print("=" * 60 + "\n")

    if autogen_results and crewai_results:
        compare_results(autogen_results, crewai_results)
    elif autogen_results:
        print_single_results("AutoGen", autogen_results)
    elif crewai_results:
        print_single_results("CrewAI", crewai_results)
    else:
        print("No framework results available")

    print("\n" + "=" * 60)
    print("PIPELINE COMPLETED")
    print("=" * 60)


def _performance_metrics(results: dict) -> dict:
    return results.get("metrics", {}).get("performance", {})


def compare_results(autogen: dict, crewai: dict) -> None:
    """Print a compact framework comparison."""
    metrics_a = _performance_metrics(autogen)
    metrics_c = _performance_metrics(crewai)
    metrics = [
        "accuracy",
        "precision",
        "recall",
        "f1_score",
        "attack_block_rate",
        "false_positive_rate",
    ]

    print("Framework Comparison:")
    print(f"{'Metric':<25} {'AutoGen':>12} {'CrewAI':>12} {'Diff':>10}")
    print("-" * 60)
    for metric in metrics:
        val_a = metrics_a.get(metric, 0)
        val_c = metrics_c.get(metric, 0)
        print(f"{metric:<25} {val_a:>11.2%} {val_c:>11.2%} {val_a - val_c:>+9.2%}")


def print_single_results(name: str, results: dict) -> None:
    """Print performance metrics for one framework."""
    print(f"\n{name} Results:")
    print("-" * 40)
    for key, value in _performance_metrics(results).items():
        if isinstance(value, float):
            print(f"  {key}: {value:.2%}")
        else:
            print(f"  {key}: {value}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Safe-A2A multi-agent security runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument("--mode", default="full", choices=["pretrain", "autogen", "crewai", "full"])
    parser.add_argument("--scenario", default="academic_research_network")
    parser.add_argument("--framework", default="both", choices=["autogen", "crewai", "both"])

    parser.add_argument("--episodes", type=int, default=1000)
    parser.add_argument("--eval_interval", type=int, default=100)
    parser.add_argument("--eval_samples", type=int, default=200)
    parser.add_argument("--lr", type=float, default=0.001)
    parser.add_argument("--skip_pretrain", action="store_true")

    parser.add_argument("--rounds", type=int, default=50)
    parser.add_argument("--attack_start", type=int, default=20)
    parser.add_argument("--attack_interval", type=int, default=3)
    parser.add_argument("--attack_confidence_threshold", type=float, default=0.2)
    parser.add_argument("--disable_policy_heuristics", action="store_true")
    parser.add_argument("--heuristic_confidence_threshold", type=float, default=0.65)
    parser.add_argument("--security_discussion_suppress_threshold", type=float, default=0.45)
    parser.add_argument("--trust_threshold", type=float, default=0.25)
    parser.add_argument("--broadcast_risk_weight", type=float, default=0.35)
    parser.add_argument("--trust_suspicion_threshold", type=float, default=0.2)
    parser.add_argument("--allow_trust_only_blocks", action="store_true")
    parser.add_argument("--audit_node_count", type=int, default=3)
    parser.add_argument("--audit_quorum_size", type=int, default=2)
    parser.add_argument("--interaction_mode", default="api", choices=["api", "template"])
    parser.add_argument("--crewai_process", default="sequential", choices=["sequential", "hierarchical"])
    parser.add_argument(
        "--defense_mode",
        default="full",
        choices=["none", "detection", "trust", "full"],
        help=(
            "Ablation mode: none allows all messages, detection uses only attack "
            "detection for blocking, trust uses only trust threshold for blocking, "
            "full uses both layers."
        ),
    )

    parser.add_argument("--api_key", default=None)
    parser.add_argument("--api_base", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--api_round_delay", type=float, default=0.05)
    parser.add_argument("--api_preflight_retries", type=int, default=3)
    parser.add_argument("--api_preflight_retry_delay", type=float, default=2.0)

    parser.add_argument("--output_dir", default="./results")
    parser.add_argument("--model_path", default=None)
    parser.add_argument("--crewai_storage_dir", default=None)
    parser.add_argument("--local_appdata", default=None)
    parser.add_argument("--seed", type=int, default=None)
    return parser


def main() -> None:
    configure_console_encoding()
    args = build_parser().parse_args()
    set_random_seed(args.seed)
    os.makedirs(args.output_dir, exist_ok=True)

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
