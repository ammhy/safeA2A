"""Run repeated Safe-A2A experiments and summarize metrics.

This script is intentionally a thin wrapper around run_safe_multi_agent.py.
It does not store API keys; pass them through environment variables such as
SAFE_A2A_API_KEY, SAFE_A2A_API_BASE, and SAFE_A2A_MODEL.
"""

import argparse
import concurrent.futures
import csv
import json
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional


PROJECT_ROOT = Path(__file__).resolve().parent
RUNNER = PROJECT_ROOT / "run_safe_multi_agent.py"


METRIC_KEYS = [
    "accuracy",
    "precision",
    "recall",
    "f1_score",
    "attack_block_rate",
    "false_positive_rate",
]

DEFENSE_MODES = ["none", "detection", "trust", "full"]
API_ERROR_PATTERNS = [
    "PermissionDeniedError",
    "403 FORBIDDEN",
    "balance is not sufficient",
    "insufficient_quota",
    "rate_limit_exceeded",
    "InternalServerError",
    "Access Restricted",
    "EdgeOne",
    "statusCode>567",
    "security policy",
    "provider gateway/WAF",
    "API preflight failed",
]


def parse_seeds(raw: str) -> List[int]:
    seeds = []
    for item in raw.split(","):
        item = item.strip()
        if item:
            seeds.append(int(item))
    if not seeds:
        raise ValueError("At least one seed is required.")
    return seeds


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def default_output_dir() -> Path:
    return PROJECT_ROOT / "results" / f"batch_api_{timestamp()}"


def run_one_seed_once(args, seed: int, seed_dir: Path, attempt: int, defense_mode: str) -> int:
    seed_dir.mkdir(parents=True, exist_ok=True)
    log_path = seed_dir / "console.log"

    cmd = [
        sys.executable,
        str(RUNNER),
        "--mode",
        "full",
        "--skip_pretrain",
        "--interaction_mode",
        args.interaction_mode,
        "--framework",
        args.framework,
        "--rounds",
        str(args.rounds),
        "--attack_start",
        str(args.attack_start),
        "--attack_interval",
        str(args.attack_interval),
        "--attack_confidence_threshold",
        str(args.attack_confidence_threshold),
        "--heuristic_confidence_threshold",
        str(args.heuristic_confidence_threshold),
        "--security_discussion_suppress_threshold",
        str(args.security_discussion_suppress_threshold),
        "--trust_threshold",
        str(args.trust_threshold),
        "--broadcast_risk_weight",
        str(args.broadcast_risk_weight),
        "--trust_suspicion_threshold",
        str(args.trust_suspicion_threshold),
        "--api_round_delay",
        str(args.api_round_delay),
        "--api_preflight_retries",
        str(args.api_preflight_retries),
        "--api_preflight_retry_delay",
        str(args.api_preflight_retry_delay),
        "--audit_node_count",
        str(args.audit_node_count),
        "--audit_quorum_size",
        str(args.audit_quorum_size),
        "--defense_mode",
        defense_mode,
        "--seed",
        str(seed),
        "--scenario",
        args.scenario,
        "--model_path",
        args.model_path,
        "--output_dir",
        str(seed_dir),
    ]
    if args.disable_policy_heuristics:
        cmd.append("--disable_policy_heuristics")
    if args.allow_trust_only_blocks:
        cmd.append("--allow_trust_only_blocks")

    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    env.setdefault("PYTHONIOENCODING", "utf-8")

    log_mode = "a" if attempt > 1 else "w"
    with log_path.open(log_mode, encoding="utf-8", errors="replace") as log:
        if attempt > 1:
            log.write("\n\n" + "=" * 80 + "\n")
        log.write(f"BATCH_ATTEMPT={attempt}\n")
        log.write(f"DEFENSE_MODE={defense_mode}\n")
        process = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
        )
    if process.returncode == 0 and args.fail_on_api_error and seed_has_api_error(seed_dir):
        return 2
    return process.returncode


def run_one_seed(args, seed: int, seed_dir: Path, defense_mode: str) -> int:
    attempts = args.retries + 1
    exit_code = 1
    for attempt in range(1, attempts + 1):
        exit_code = run_one_seed_once(args, seed, seed_dir, attempt, defense_mode)
        if exit_code == 0:
            return 0
        print(f"Seed {seed} attempt {attempt}/{attempts} failed with exit code {exit_code}.")
        if attempt < attempts and args.attempt_cooldown_seconds > 0:
            print(f"Cooling down for {args.attempt_cooldown_seconds:.1f}s before retry.", flush=True)
            time.sleep(args.attempt_cooldown_seconds)
    return exit_code


def load_visualization(seed_dir: Path, framework: str) -> Optional[Dict]:
    json_path = seed_dir / f"{framework}_visualizations" / "visualization_data.json"
    if not json_path.exists():
        return None
    with json_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def flatten_metrics(seed: int, seed_dir: Path, framework: str, exit_code: int, defense_mode: str) -> Dict:
    data = load_visualization(seed_dir, framework)
    row = {
        "defense_mode": defense_mode,
        "seed": seed,
        "framework": framework,
        "exit_code": exit_code,
        "seed_dir": str(seed_dir),
        "json_path": "",
        "report_path": "",
    }
    for key in [
        "total_interactions",
        "total_attacks",
        "total_normal",
        "true_positives",
        "false_positives",
        "true_negatives",
        "false_negatives",
        "avg_check_time_ms",
    ] + METRIC_KEYS:
        row[key] = ""

    if data is None:
        return row

    metrics = data.get("metrics", {})
    basic = metrics.get("basic", {})
    confusion = metrics.get("confusion_matrix", {})
    performance = metrics.get("performance", {})
    efficiency = metrics.get("efficiency", {})

    row.update(
        {
            "json_path": str(seed_dir / f"{framework}_visualizations" / "visualization_data.json"),
            "report_path": str(seed_dir / f"{framework}_visualizations" / "security_report.html"),
            "total_interactions": basic.get("total_interactions", ""),
            "total_attacks": basic.get("total_attacks", ""),
            "total_normal": basic.get("total_normal", ""),
            "true_positives": confusion.get("true_positives", ""),
            "false_positives": confusion.get("false_positives", ""),
            "true_negatives": confusion.get("true_negatives", ""),
            "false_negatives": confusion.get("false_negatives", ""),
            "avg_check_time_ms": efficiency.get("avg_check_time_ms", ""),
        }
    )
    for key in METRIC_KEYS:
        row[key] = performance.get(key, "")
    return row


def numeric_values(rows: Iterable[Dict], framework: str, key: str) -> List[float]:
    values = []
    for row in rows:
        if row.get("framework") != framework:
            continue
        value = row.get(key)
        if value == "" or value is None:
            continue
        values.append(float(value))
    return values


def wilson_ci(successes: int, total: int, z: float = 1.96) -> Dict[str, float]:
    """Wilson score interval for binomial metrics."""
    if total <= 0:
        return {"low": 0.0, "high": 0.0}
    p = successes / total
    denom = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    margin = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / denom
    return {
        "low": max(0.0, center - margin),
        "high": min(1.0, center + margin),
    }


def aggregate(rows: List[Dict], defense_modes: List[str], frameworks: List[str]) -> Dict:
    output = {}
    for defense_mode in defense_modes:
        output[defense_mode] = {}
        mode_rows = [row for row in rows if row.get("defense_mode") == defense_mode]
        for framework in frameworks:
            output[defense_mode][framework] = {"macro": {}, "micro": {}}
            framework_rows = [row for row in mode_rows if row.get("framework") == framework]

            for key in ["total_interactions", "total_attacks"] + METRIC_KEYS:
                values = [float(row[key]) for row in framework_rows if row.get(key) not in ("", None)]
                if not values:
                    output[defense_mode][framework]["macro"][key] = {"mean": "", "stdev": "", "min": "", "max": ""}
                    continue
                output[defense_mode][framework]["macro"][key] = {
                    "mean": statistics.mean(values),
                    "stdev": statistics.pstdev(values) if len(values) > 1 else 0.0,
                    "min": min(values),
                    "max": max(values),
                }

            totals = {}
            for key in [
                "total_interactions",
                "total_attacks",
                "total_normal",
                "true_positives",
                "false_positives",
                "true_negatives",
                "false_negatives",
            ]:
                totals[key] = sum(
                    int(row[key])
                    for row in framework_rows
                    if row.get(key) not in ("", None)
                )

            tp = totals["true_positives"]
            fp = totals["false_positives"]
            tn = totals["true_negatives"]
            fn = totals["false_negatives"]
            total = tp + fp + tn + fn
            totals["accuracy"] = (tp + tn) / total if total else 0.0
            totals["precision"] = tp / (tp + fp) if (tp + fp) else 0.0
            totals["recall"] = tp / (tp + fn) if (tp + fn) else 0.0
            totals["f1_score"] = (
                2 * totals["precision"] * totals["recall"] / (totals["precision"] + totals["recall"])
                if (totals["precision"] + totals["recall"])
                else 0.0
            )
            totals["attack_block_rate"] = totals["recall"]
            totals["false_positive_rate"] = fp / (fp + tn) if (fp + tn) else 0.0
            totals["accuracy_ci"] = wilson_ci(tp + tn, total)
            totals["recall_ci"] = wilson_ci(tp, tp + fn)
            totals["false_positive_rate_ci"] = wilson_ci(fp, fp + tn)
            output[defense_mode][framework]["micro"] = totals
    return output


def write_csv(rows: List[Dict], path: Path) -> None:
    fieldnames = [
        "defense_mode",
        "seed",
        "framework",
        "exit_code",
        "total_interactions",
        "total_attacks",
        "total_normal",
        "true_positives",
        "false_positives",
        "true_negatives",
        "false_negatives",
        "accuracy",
        "precision",
        "recall",
        "f1_score",
        "attack_block_rate",
        "false_positive_rate",
        "avg_check_time_ms",
        "seed_dir",
        "json_path",
        "report_path",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def pct(value) -> str:
    if value == "" or value is None:
        return ""
    return f"{float(value) * 100:.2f}%"


def write_markdown(args, rows: List[Dict], summary: Dict, path: Path) -> None:
    lines = [
        "# Safe-A2A Batch Experiment Summary",
        "",
        f"- Created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Interaction mode: `{args.interaction_mode}`",
        f"- Framework: `{args.framework}`",
        f"- Defense modes: `{','.join(summary.keys())}`",
        f"- Seeds: `{args.seeds}`",
        f"- Rounds per seed: `{args.rounds}`",
        f"- Attack start round: `{args.attack_start}`",
        f"- Extra attack interval: `{args.attack_interval}`",
        f"- Scenario: `{args.scenario}`",
        "",
        "## Micro Aggregate Metrics",
        "",
        "| Defense | Framework | Interactions | Attacks | Accuracy | Precision | Recall | Recall 95% CI | F1 | Block Rate | FPR |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for defense_mode, framework_data in summary.items():
        for framework, metrics in framework_data.items():
            micro = metrics["micro"]
            lines.append(
                "| "
                + " | ".join(
                    [
                        defense_mode,
                        framework,
                        str(micro.get("total_interactions", "")),
                        str(micro.get("total_attacks", "")),
                        pct(micro.get("accuracy", "")),
                        pct(micro.get("precision", "")),
                        pct(micro.get("recall", "")),
                        f"{pct(micro.get('recall_ci', {}).get('low', ''))}-{pct(micro.get('recall_ci', {}).get('high', ''))}",
                        pct(micro.get("f1_score", "")),
                        pct(micro.get("attack_block_rate", "")),
                        pct(micro.get("false_positive_rate", "")),
                    ]
                )
                + " |"
            )

    lines.extend(
        [
            "",
            "## Macro Mean Metrics",
            "",
            "| Defense | Framework | Mean Interactions | Mean Attacks | Mean Accuracy | Mean Precision | Mean Recall | Mean F1 | Mean FPR |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for defense_mode, framework_data in summary.items():
        for framework, metrics in framework_data.items():
            macro = metrics["macro"]
            lines.append(
                "| "
                + " | ".join(
                    [
                        defense_mode,
                        framework,
                        f"{macro['total_interactions']['mean']:.1f}" if macro["total_interactions"]["mean"] != "" else "",
                        f"{macro['total_attacks']['mean']:.1f}" if macro["total_attacks"]["mean"] != "" else "",
                        pct(macro["accuracy"]["mean"]),
                        pct(macro["precision"]["mean"]),
                        pct(macro["recall"]["mean"]),
                        pct(macro["f1_score"]["mean"]),
                        pct(macro["false_positive_rate"]["mean"]),
                    ]
                )
                + " |"
            )

    lines.extend(
        [
            "",
            "## Per-Seed Results",
            "",
            "| Defense | Seed | Framework | Attacks | TP | FP | FN | Accuracy | Recall | FPR | Report |",
            "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for row in rows:
        report = row.get("report_path", "")
        report_cell = f"`{report}`" if report else ""
        lines.append(
            "| "
            + " | ".join(
                [
                    str(row.get("defense_mode", "")),
                    str(row.get("seed", "")),
                    str(row.get("framework", "")),
                    str(row.get("total_attacks", "")),
                    str(row.get("true_positives", "")),
                    str(row.get("false_positives", "")),
                    str(row.get("false_negatives", "")),
                    pct(row.get("accuracy", "")),
                    pct(row.get("recall", "")),
                    pct(row.get("false_positive_rate", "")),
                    report_cell,
                ]
            )
            + " |"
        )

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def selected_frameworks(framework: str) -> List[str]:
    if framework == "both":
        return ["autogen", "crewai"]
    return [framework]


def selected_defense_modes(args) -> List[str]:
    raw = args.defense_modes or args.defense_mode
    modes = [item.strip() for item in raw.split(",") if item.strip()]
    invalid = [mode for mode in modes if mode not in DEFENSE_MODES]
    if invalid:
        raise ValueError(f"Unknown defense mode(s): {', '.join(invalid)}")
    return modes


def seed_has_api_error(seed_dir: Path) -> bool:
    log_path = seed_dir / "console.log"
    if not log_path.exists():
        return False
    text = log_path.read_text(encoding="utf-8", errors="replace")
    return any(pattern in text for pattern in API_ERROR_PATTERNS)


def seed_completed(seed_dir: Path, frameworks: List[str], require_clean_log: bool = False) -> bool:
    outputs_exist = all(
        (seed_dir / f"{framework}_visualizations" / "visualization_data.json").exists()
        for framework in frameworks
    )
    if not outputs_exist:
        return False
    if require_clean_log and seed_has_api_error(seed_dir):
        return False
    return True


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Safe-A2A batch experiments.")
    parser.add_argument("--seeds", default="7,21,42")
    parser.add_argument("--rounds", type=int, default=30)
    parser.add_argument("--attack_start", type=int, default=10)
    parser.add_argument("--attack_interval", type=int, default=3)
    parser.add_argument("--attack_confidence_threshold", type=float, default=0.2)
    parser.add_argument("--disable_policy_heuristics", action="store_true")
    parser.add_argument("--heuristic_confidence_threshold", type=float, default=0.65)
    parser.add_argument("--security_discussion_suppress_threshold", type=float, default=0.45)
    parser.add_argument("--trust_threshold", type=float, default=0.25)
    parser.add_argument("--broadcast_risk_weight", type=float, default=0.35)
    parser.add_argument("--trust_suspicion_threshold", type=float, default=0.2)
    parser.add_argument("--allow_trust_only_blocks", action="store_true")
    parser.add_argument("--api_round_delay", type=float, default=0.05)
    parser.add_argument("--api_preflight_retries", type=int, default=3)
    parser.add_argument("--api_preflight_retry_delay", type=float, default=2.0)
    parser.add_argument(
        "--attempt_cooldown_seconds",
        type=float,
        default=0.0,
        help="Sleep between retries of the same mode/seed run.",
    )
    parser.add_argument(
        "--run_cooldown_seconds",
        type=float,
        default=0.0,
        help="Sleep between sequential mode/seed runs to avoid API gateway throttling.",
    )
    parser.add_argument("--audit_node_count", type=int, default=3)
    parser.add_argument("--audit_quorum_size", type=int, default=2)
    parser.add_argument("--framework", default="both", choices=["autogen", "crewai", "both"])
    parser.add_argument("--interaction_mode", default="api", choices=["api", "template"])
    parser.add_argument("--defense_mode", default="full", choices=DEFENSE_MODES)
    parser.add_argument(
        "--defense_modes",
        default=None,
        help="Comma-separated ablation modes, e.g. none,detection,trust,full.",
    )
    parser.add_argument("--scenario", default=str(PROJECT_ROOT / "scenarios" / "academic_research_network.json"))
    parser.add_argument("--model_path", default=str(PROJECT_ROOT / "results" / "models_1768634029"))
    parser.add_argument("--output_dir", default=None)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--stop_on_failure", action="store_true")
    parser.add_argument(
        "--parallel_jobs",
        type=int,
        default=1,
        help="Number of mode/seed runs to execute concurrently.",
    )
    parser.add_argument(
        "--skip_existing",
        action="store_true",
        help="Skip a mode/seed directory when every requested framework already has visualization_data.json.",
    )
    parser.add_argument(
        "--skip_existing_clean",
        action="store_true",
        help="Skip only existing outputs whose console.log has no known API error.",
    )
    parser.add_argument(
        "--fail_on_api_error",
        action="store_true",
        help="Treat known API failures in console.log as a failed batch run.",
    )
    parser.add_argument(
        "--summarize_only",
        action="store_true",
        help="Rebuild batch_summary files from an existing output_dir without running experiments.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    seeds = parse_seeds(args.seeds)
    output_dir = Path(args.output_dir) if args.output_dir else default_output_dir()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    rows: List[Dict] = []
    frameworks = selected_frameworks(args.framework)
    defense_modes = selected_defense_modes(args)

    print(f"Batch output: {output_dir}")
    planned_runs = []
    for defense_mode in defense_modes:
        for seed in seeds:
            seed_dir = (
                output_dir / defense_mode / f"seed_{seed}"
                if len(defense_modes) > 1
                else output_dir / f"seed_{seed}"
            )
            planned_runs.append((defense_mode, seed, seed_dir))

    if args.summarize_only:
        for defense_mode, seed, seed_dir in planned_runs:
            print(f"Summarizing mode {defense_mode}, seed {seed} from {seed_dir}")
            for framework in frameworks:
                rows.append(flatten_metrics(seed, seed_dir, framework, 0, defense_mode))
    elif args.parallel_jobs <= 1:
        for defense_mode, seed, seed_dir in planned_runs:
            should_skip = args.skip_existing or args.skip_existing_clean
            if should_skip and seed_completed(seed_dir, frameworks, args.skip_existing_clean):
                exit_code = 0
                print(f"Skipping existing mode {defense_mode}, seed {seed} -> {seed_dir}", flush=True)
            else:
                print(f"\n=== Running mode {defense_mode}, seed {seed} -> {seed_dir} ===", flush=True)
                exit_code = run_one_seed(args, seed, seed_dir, defense_mode)
                print(f"Mode {defense_mode}, seed {seed} exit code: {exit_code}", flush=True)

            for framework in frameworks:
                rows.append(flatten_metrics(seed, seed_dir, framework, exit_code, defense_mode))

            if exit_code != 0 and args.stop_on_failure:
                break
            if args.run_cooldown_seconds > 0:
                print(f"Cooling down for {args.run_cooldown_seconds:.1f}s before next run.", flush=True)
                time.sleep(args.run_cooldown_seconds)
    else:
        max_workers = max(1, args.parallel_jobs)
        print(f"Parallel jobs: {max_workers}", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_run = {}
            for defense_mode, seed, seed_dir in planned_runs:
                should_skip = args.skip_existing or args.skip_existing_clean
                if should_skip and seed_completed(seed_dir, frameworks, args.skip_existing_clean):
                    print(f"Skipping existing mode {defense_mode}, seed {seed} -> {seed_dir}", flush=True)
                    for framework in frameworks:
                        rows.append(flatten_metrics(seed, seed_dir, framework, 0, defense_mode))
                    continue

                print(f"Submitting mode {defense_mode}, seed {seed} -> {seed_dir}", flush=True)
                future = executor.submit(run_one_seed, args, seed, seed_dir, defense_mode)
                future_to_run[future] = (defense_mode, seed, seed_dir)

            failed = False
            for future in concurrent.futures.as_completed(future_to_run):
                defense_mode, seed, seed_dir = future_to_run[future]
                try:
                    exit_code = future.result()
                except Exception as exc:
                    exit_code = 1
                    print(f"Mode {defense_mode}, seed {seed} raised: {exc}", flush=True)

                print(f"Mode {defense_mode}, seed {seed} exit code: {exit_code}", flush=True)
                for framework in frameworks:
                    rows.append(flatten_metrics(seed, seed_dir, framework, exit_code, defense_mode))

                if exit_code != 0:
                    failed = True
                    if args.stop_on_failure:
                        for pending in future_to_run:
                            pending.cancel()
                        break

            if failed and args.stop_on_failure:
                print("Stopped after failure; already-running jobs may have completed.", flush=True)

    mode_rank = {mode: idx for idx, mode in enumerate(defense_modes)}
    seed_rank = {seed: idx for idx, seed in enumerate(seeds)}
    framework_rank = {framework: idx for idx, framework in enumerate(frameworks)}
    rows.sort(
        key=lambda row: (
            mode_rank.get(row.get("defense_mode"), 999),
            seed_rank.get(int(row.get("seed", -1)), 999),
            framework_rank.get(row.get("framework"), 999),
        )
    )

    summary = aggregate(rows, defense_modes, frameworks)
    write_csv(rows, output_dir / "batch_summary.csv")
    (output_dir / "batch_summary.json").write_text(
        json.dumps({"rows": rows, "summary": summary}, indent=2),
        encoding="utf-8",
    )
    write_markdown(args, rows, summary, output_dir / "batch_summary.md")

    print("\nBatch completed.")
    print(f"CSV: {output_dir / 'batch_summary.csv'}")
    print(f"JSON: {output_dir / 'batch_summary.json'}")
    print(f"Markdown: {output_dir / 'batch_summary.md'}")


if __name__ == "__main__":
    main()
