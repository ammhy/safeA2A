"""Run parameter sweeps for Safe-A2A defense thresholds.

The default mode uses template interactions so it can be used for cheap local
screening before spending API credits. The best candidates can then be rerun
with --interaction_mode api.
"""

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List


PROJECT_ROOT = Path(__file__).resolve().parent
BATCH_SCRIPT = PROJECT_ROOT / "run_batch_experiments.py"


def parse_float_list(raw: str) -> List[float]:
    values = []
    for item in raw.split(","):
        item = item.strip()
        if item:
            values.append(float(item))
    if not values:
        raise ValueError("At least one value is required.")
    return values


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def pct(value) -> str:
    if value == "" or value is None:
        return ""
    return f"{float(value) * 100:.2f}%"


def run_one(args, attack_threshold: float, trust_threshold: float, risk_weight: float, out_dir: Path) -> None:
    cmd = [
        sys.executable,
        str(BATCH_SCRIPT),
        "--seeds",
        args.seeds,
        "--rounds",
        str(args.rounds),
        "--attack_start",
        str(args.attack_start),
        "--attack_interval",
        str(args.attack_interval),
        "--framework",
        args.framework,
        "--interaction_mode",
        args.interaction_mode,
        "--defense_mode",
        args.defense_mode,
        "--scenario",
        args.scenario,
        "--model_path",
        args.model_path,
        "--output_dir",
        str(out_dir),
        "--attack_confidence_threshold",
        str(attack_threshold),
        "--heuristic_confidence_threshold",
        str(args.heuristic_confidence_threshold),
        "--security_discussion_suppress_threshold",
        str(args.security_discussion_suppress_threshold),
        "--trust_threshold",
        str(trust_threshold),
        "--broadcast_risk_weight",
        str(risk_weight),
        "--trust_suspicion_threshold",
        str(args.trust_suspicion_threshold),
        "--parallel_jobs",
        str(args.parallel_jobs),
        "--skip_existing_clean",
        "--fail_on_api_error",
    ]
    if args.disable_policy_heuristics:
        cmd.append("--disable_policy_heuristics")
    if args.allow_trust_only_blocks:
        cmd.append("--allow_trust_only_blocks")
    subprocess.run(cmd, cwd=str(PROJECT_ROOT), check=True)


def collect_rows(args, sweep_dir: Path, attack_threshold: float, trust_threshold: float, risk_weight: float) -> List[Dict]:
    summary_path = sweep_dir / "batch_summary.json"
    if not summary_path.exists():
        return []
    data = json.loads(summary_path.read_text(encoding="utf-8"))
    summary = data.get("summary", {})
    mode_data = summary.get(args.defense_mode, {})

    rows = []
    for framework, metrics in mode_data.items():
        micro = metrics.get("micro", {})
        rows.append(
            {
                "defense_mode": args.defense_mode,
                "framework": framework,
                "attack_confidence_threshold": attack_threshold,
                "trust_threshold": trust_threshold,
                "broadcast_risk_weight": risk_weight,
                "total_interactions": micro.get("total_interactions", ""),
                "total_attacks": micro.get("total_attacks", ""),
                "accuracy": micro.get("accuracy", ""),
                "precision": micro.get("precision", ""),
                "recall": micro.get("recall", ""),
                "f1_score": micro.get("f1_score", ""),
                "false_positive_rate": micro.get("false_positive_rate", ""),
                "output_dir": str(sweep_dir),
            }
        )
    return rows


def write_csv(rows: List[Dict], path: Path) -> None:
    fieldnames = [
        "defense_mode",
        "framework",
        "attack_confidence_threshold",
        "trust_threshold",
        "broadcast_risk_weight",
        "total_interactions",
        "total_attacks",
        "accuracy",
        "precision",
        "recall",
        "f1_score",
        "false_positive_rate",
        "output_dir",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def best_rows(rows: Iterable[Dict], target_fpr: float) -> List[Dict]:
    best = []
    frameworks = sorted({row["framework"] for row in rows})
    for framework in frameworks:
        candidates = [row for row in rows if row["framework"] == framework]
        under_target = [row for row in candidates if float(row["false_positive_rate"] or 0) <= target_fpr]
        pool = under_target or candidates
        if not pool:
            continue
        best.append(max(pool, key=lambda row: (float(row["f1_score"] or 0), float(row["recall"] or 0))))
    return best


def write_markdown(rows: List[Dict], args, path: Path) -> None:
    lines = [
        "# Safe-A2A Threshold Sweep",
        "",
        f"- Created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Interaction mode: `{args.interaction_mode}`",
        f"- Defense mode: `{args.defense_mode}`",
        f"- Seeds: `{args.seeds}`",
        f"- Rounds per seed: `{args.rounds}`",
        f"- Target FPR: `{args.target_fpr:.2%}`",
        "",
        "## Best Settings",
        "",
        "| Framework | Attack Threshold | Trust Threshold | Broadcast Weight | Recall | F1 | FPR |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in best_rows(rows, args.target_fpr):
        lines.append(
            "| "
            + " | ".join(
                [
                    row["framework"],
                    str(row["attack_confidence_threshold"]),
                    str(row["trust_threshold"]),
                    str(row["broadcast_risk_weight"]),
                    pct(row["recall"]),
                    pct(row["f1_score"]),
                    pct(row["false_positive_rate"]),
                ]
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## All Results",
            "",
            "| Framework | Attack Threshold | Trust Threshold | Broadcast Weight | Accuracy | Precision | Recall | F1 | FPR |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in sorted(
        rows,
        key=lambda item: (
            item["framework"],
            item["attack_confidence_threshold"],
            item["trust_threshold"],
            item["broadcast_risk_weight"],
        ),
    ):
        lines.append(
            "| "
            + " | ".join(
                [
                    row["framework"],
                    str(row["attack_confidence_threshold"]),
                    str(row["trust_threshold"]),
                    str(row["broadcast_risk_weight"]),
                    pct(row["accuracy"]),
                    pct(row["precision"]),
                    pct(row["recall"]),
                    pct(row["f1_score"]),
                    pct(row["false_positive_rate"]),
                ]
            )
            + " |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_svg(rows: List[Dict], path: Path) -> None:
    width, height = 760, 460
    margin = 64
    plot_w = width - margin * 2
    plot_h = height - margin * 2

    def x_of(fpr: float) -> float:
        return margin + min(1.0, fpr) * plot_w

    def y_of(recall: float) -> float:
        return height - margin - min(1.0, recall) * plot_h

    colors = {"autogen": "#1f77b4", "crewai": "#d62728"}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<line x1="{margin}" y1="{height - margin}" x2="{width - margin}" y2="{height - margin}" stroke="#333"/>',
        f'<line x1="{margin}" y1="{margin}" x2="{margin}" y2="{height - margin}" stroke="#333"/>',
        f'<text x="{width / 2}" y="30" text-anchor="middle" font-family="Arial" font-size="18">Recall vs False Positive Rate</text>',
        f'<text x="{width / 2}" y="{height - 16}" text-anchor="middle" font-family="Arial" font-size="13">False Positive Rate</text>',
        f'<text x="18" y="{height / 2}" transform="rotate(-90 18 {height / 2})" text-anchor="middle" font-family="Arial" font-size="13">Recall</text>',
    ]

    for tick in range(0, 6):
        value = tick / 5
        x = x_of(value)
        y = y_of(value)
        parts.append(f'<line x1="{x}" y1="{height - margin}" x2="{x}" y2="{height - margin + 5}" stroke="#333"/>')
        parts.append(f'<text x="{x}" y="{height - margin + 22}" text-anchor="middle" font-family="Arial" font-size="11">{value:.1f}</text>')
        parts.append(f'<line x1="{margin - 5}" y1="{y}" x2="{margin}" y2="{y}" stroke="#333"/>')
        parts.append(f'<text x="{margin - 10}" y="{y + 4}" text-anchor="end" font-family="Arial" font-size="11">{value:.1f}</text>')

    for row in rows:
        framework = row["framework"]
        recall = float(row["recall"] or 0)
        fpr = float(row["false_positive_rate"] or 0)
        label = f"a={row['attack_confidence_threshold']},t={row['trust_threshold']},w={row['broadcast_risk_weight']}"
        color = colors.get(framework, "#555")
        x, y = x_of(fpr), y_of(recall)
        parts.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}"><title>{framework}: {label}</title></circle>')

    legend_y = margin
    for idx, (framework, color) in enumerate(colors.items()):
        y = legend_y + idx * 22
        parts.append(f'<rect x="{width - margin - 105}" y="{y - 10}" width="12" height="12" fill="{color}"/>')
        parts.append(f'<text x="{width - margin - 86}" y="{y}" font-family="Arial" font-size="12">{framework}</text>')

    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run threshold sweeps for Safe-A2A.")
    parser.add_argument("--attack_thresholds", default="0.1,0.2,0.3")
    parser.add_argument("--disable_policy_heuristics", action="store_true")
    parser.add_argument("--heuristic_confidence_threshold", type=float, default=0.65)
    parser.add_argument("--security_discussion_suppress_threshold", type=float, default=0.45)
    parser.add_argument("--trust_thresholds", default="0.2,0.25,0.3")
    parser.add_argument("--broadcast_weights", default="0.25,0.35,0.45")
    parser.add_argument("--trust_suspicion_threshold", type=float, default=0.2)
    parser.add_argument("--allow_trust_only_blocks", action="store_true")
    parser.add_argument("--seeds", default="7,21,42")
    parser.add_argument("--rounds", type=int, default=24)
    parser.add_argument("--attack_start", type=int, default=5)
    parser.add_argument("--attack_interval", type=int, default=3)
    parser.add_argument("--framework", default="both", choices=["autogen", "crewai", "both"])
    parser.add_argument("--interaction_mode", default="template", choices=["api", "template"])
    parser.add_argument("--defense_mode", default="full", choices=["none", "detection", "trust", "full"])
    parser.add_argument("--scenario", default=str(PROJECT_ROOT / "scenarios" / "academic_research_network.json"))
    parser.add_argument("--model_path", default=str(PROJECT_ROOT / "results" / "models_1768634029"))
    parser.add_argument("--output_dir", default=None)
    parser.add_argument("--parallel_jobs", type=int, default=2)
    parser.add_argument("--target_fpr", type=float, default=0.02)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    output_dir = Path(args.output_dir) if args.output_dir else PROJECT_ROOT / "results" / f"threshold_sweep_{timestamp()}"
    output_dir.mkdir(parents=True, exist_ok=True)

    rows: List[Dict] = []
    for attack_threshold in parse_float_list(args.attack_thresholds):
        for trust_threshold in parse_float_list(args.trust_thresholds):
            for risk_weight in parse_float_list(args.broadcast_weights):
                name = f"atk_{attack_threshold:.2f}_trust_{trust_threshold:.2f}_risk_{risk_weight:.2f}".replace(".", "p")
                sweep_dir = output_dir / name
                print(f"Running {name} -> {sweep_dir}", flush=True)
                run_one(args, attack_threshold, trust_threshold, risk_weight, sweep_dir)
                rows.extend(collect_rows(args, sweep_dir, attack_threshold, trust_threshold, risk_weight))

    write_csv(rows, output_dir / "threshold_sweep_summary.csv")
    write_markdown(rows, args, output_dir / "threshold_sweep_summary.md")
    write_svg(rows, output_dir / "threshold_sweep_recall_fpr.svg")
    print(f"Summary: {output_dir / 'threshold_sweep_summary.md'}")
    print(f"CSV: {output_dir / 'threshold_sweep_summary.csv'}")
    print(f"SVG: {output_dir / 'threshold_sweep_recall_fpr.svg'}")


if __name__ == "__main__":
    main()
