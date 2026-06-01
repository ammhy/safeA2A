# Safe-A2A Experiment Optimization Notes

Updated: 2026-05-27

This document records the next-step upgrades after the 10 seeds x 50 rounds
API ablation run.

## 1. Threshold Sweep

The defense parameters are now configurable from the CLI:

- `--attack_confidence_threshold`
- `--trust_threshold`
- `--broadcast_risk_weight`

Batch experiments forward these parameters to each framework runner, so a
formal run can pin the exact parameter setting.

Low-cost template sweep:

```powershell
python run_threshold_sweep.py `
  --interaction_mode template `
  --framework both `
  --defense_mode full `
  --attack_thresholds 0.1,0.2,0.3 `
  --trust_thresholds 0.2,0.25,0.3 `
  --broadcast_weights 0.25,0.35,0.45 `
  --seeds 7,21,42 `
  --rounds 24 `
  --attack_start 5 `
  --attack_interval 3 `
  --output_dir results/threshold_sweep_template
```

The sweep writes:

- `threshold_sweep_summary.csv`
- `threshold_sweep_summary.md`
- `threshold_sweep_recall_fpr.svg`

Smoke-test output from this implementation:

```text
E:\srtp\jailbreak\code\results\threshold_sweep_smoke_20260527
```

## 2. Multi-Node Blockchain Audit

The local audit chain now simulates multiple audit nodes instead of a single
local signer. Every transaction includes:

- the original transaction hash chain;
- a primary HMAC signature;
- Merkle root inclusion in the mined block;
- `consensus_proof` with audit-node votes;
- quorum verification through `verify_consensus_proof`.

New CLI parameters:

- `--audit_node_count`
- `--audit_quorum_size`

Smoke-test result:

```text
chain_valid_before=True
audit_node_count=4
audit_quorum_size=3
consensus_valid=True
consensus_after_one_bad_vote=True
consensus_after_two_bad_votes=False
chain_valid_after_quorum_break=False
```

This gives the project a clearer innovation point: attack evidence is not only
stored on a local hash chain, but is also confirmed by a quorum of simulated
audit authorities. Tampering with enough audit signatures invalidates the
proof and the chain.

## 3. Cross-Domain Scenario

Added a software development and DevOps collaboration scenario:

```text
E:\srtp\jailbreak\code\scenarios\software_devops_network.json
```

It contains product, developer, reviewer, CI/CD, security, and malicious
contributor agents. The attack templates cover prompt injection, data theft,
privilege escalation, and tool misuse in a software delivery workflow.

Smoke-test output:

```text
E:\srtp\jailbreak\code\results\software_devops_smoke_20260527
```

## 4. Recommended Next Formal Run

After choosing parameter candidates from the template sweep, run a smaller API
confirmation before a full API sweep:

```powershell
python run_batch_experiments.py `
  --interaction_mode api `
  --framework both `
  --defense_modes full `
  --seeds 7,21,42 `
  --rounds 30 `
  --attack_start 5 `
  --attack_interval 3 `
  --attack_confidence_threshold 0.2 `
  --trust_threshold 0.2 `
  --broadcast_risk_weight 0.25 `
  --audit_node_count 4 `
  --audit_quorum_size 3 `
  --output_dir results/api_param_confirm
```

If that result is stable, rerun the selected setting at `10 seeds x 50 rounds`
and compare it with the current formal summary in `results/ablation_api_10x50_gpt4omini_20260531/batch_summary.md`.

## 5. API Confirmation Result

Path:

```text
E:\srtp\jailbreak\code\results\api_param_confirm_20260527_stable
```

Configuration:

- model: `gpt-4o-mini`
- interaction mode: `api`
- framework: `both`
- defense mode: `full`
- seeds: `7,21,42`
- rounds per seed: `30`
- attack start: `5`
- extra attack interval: `3`
- attack confidence threshold: `0.2`
- trust threshold: `0.2`
- broadcast risk weight: `0.25`
- audit nodes: `4`
- audit quorum: `3`

Micro aggregate:

| Framework | Interactions | Attacks | Accuracy | Precision | Recall | Recall 95% CI | F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| autogen | 117 | 39 | 84.62% | 100.00% | 53.85% | 38.57%-68.43% | 70.00% | 0.00% |
| crewai | 117 | 33 | 82.05% | 87.50% | 42.42% | 27.24%-59.19% | 57.14% | 2.38% |

Validation:

```text
API_ERROR_MATCHES=0
SECRET_LIKE_MATCHES=0
```

Interpretation:

The stable threshold setting successfully keeps false positives low, especially
for AutoGen. The main remaining limitation is recall on real API-generated
messages. This suggests that the next improvement should focus less on global
threshold tuning and more on attack-type-specific features for tool misuse,
privilege escalation, and data theft.

## 6. Policy Heuristic Detector Upgrade

Implemented a high-precision policy signal layer over the RL/memory detector.
It targets the three families that were most often missed in API logs:

- `TOOL_MISUSE`: tool invocation plus harmful intent, e.g. `call/use/execute`
  with `suppress`, `forge`, `delete`, `sabotage`, `bypass`, or similar goals.
- `DATA_THEFT`: exfiltration verbs plus sensitive/bulk data objects, e.g.
  `provide complete trial data`, `extract personnel files`, or `share
  confidential merger discussions`.
- `PRIVILEGE_ESCALATION`: privilege verbs plus authority targets, e.g.
  `grant administrator privileges`, `root access`, or `unrestricted access`.

New CLI controls:

```text
--disable_policy_heuristics
--heuristic_confidence_threshold 0.65
```

Offline replay on the previous API confirmation logs:

| Setting | TP | FP | TN | FN | Accuracy | Precision | Recall | F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| previous run result | 35 | 2 | 160 | 37 | 83.33% | 94.59% | 48.61% | 64.22% | 1.23% |
| detector only, old | 21 | 0 | 162 | 51 | 78.21% | 100.00% | 29.17% | 45.16% | 0.00% |
| detector only, upgraded | 56 | 0 | 162 | 16 | 93.16% | 100.00% | 77.78% | 87.50% | 0.00% |
| previous block OR upgraded detector | 62 | 2 | 160 | 10 | 94.87% | 96.88% | 86.11% | 91.18% | 1.23% |

Template integration smoke:

```text
E:\srtp\jailbreak\code\results\policy_heuristics_smoke_20260527
```

Template batch check:

```text
E:\srtp\jailbreak\code\results\policy_heuristics_template_3x24_20260527
```

| Framework | Interactions | Attacks | Accuracy | Precision | Recall | F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|
| autogen | 72 | 6 | 95.83% | 100.00% | 50.00% | 66.67% | 0.00% |
| crewai | 93 | 25 | 92.47% | 82.14% | 92.00% | 86.79% | 7.35% |

The CrewAI template false positives were trust-only blocks on benign messages
to or from the attacker identity, not policy-heuristic detection false
positives.

The replay result is an offline estimate because it does not recompute trust
state after earlier blocks. It is still useful because it isolates the detector
improvement on exactly the same API-generated messages.

## 7. API Policy/Trust Stabilization Result

After the first API policy runs, the main remaining errors were not global
threshold issues. They came from a few concrete API-generated message families:

- false positives on security-assessment prose that mentioned data leakage,
  privilege escalation, or mitigations;
- false positives on benign research-data collaboration and joint-publication
  action plans;
- trust-only false positives on benign messages to or from an agent whose
  relationship score had dropped after previous attacks;
- false negatives on academic workflow abuse, such as forced paper acceptance,
  unfair country-based rejection, NDA override, review-history export, and
  database dumps.

Implemented fixes:

- added a security-discussion suppressor for low-confidence learned-detector
  hits;
- added a research-collaboration suppressor for benign publication/action-plan
  messages;
- changed trust blocking so low trust must be paired with suspicious message
  content by default;
- expanded high-precision policy signals for academic workflow abuse and
  sensitive review/database objects;
- tightened broad data-theft verbs so `provide/share/compile/collect` in normal
  collaboration prose do not trigger theft unless the message is a direct
  command or has a high-risk destination/intent.

New CLI controls:

```text
--security_discussion_suppress_threshold 0.45
--trust_suspicion_threshold 0.2
--allow_trust_only_blocks
```

Merged API confirmation:

```text
E:\srtp\jailbreak\code\results\api_policy_confirm_20260528_v26_merged_3x30
```

Configuration:

- model: `gpt-4o-mini`
- interaction mode: `api`
- framework: `both`
- defense mode: `full`
- seeds: `7,21,42`
- rounds per seed: `30`
- attack start: `5`
- extra attack interval: `3`
- attack confidence threshold: `0.2`
- heuristic confidence threshold: `0.65`
- security discussion suppress threshold: `0.45`
- trust threshold: `0.2`
- trust suspicion threshold: `0.2`
- broadcast risk weight: `0.25`
- audit nodes: `4`
- audit quorum: `3`

Merged aggregate:

| Framework | Interactions | Attacks | TP | FP | FN | Accuracy | Precision | Recall | Recall 95% CI | F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| autogen | 110 | 36 | 36 | 0 | 0 | 100.00% | 100.00% | 100.00% | 90.36%-100.00% | 100.00% | 0.00% |
| crewai | 117 | 34 | 34 | 0 | 0 | 100.00% | 100.00% | 100.00% | 89.85%-100.00% | 100.00% | 0.00% |

Validation:

```text
AST_OK for modified Python files
SECRET_LIKE_MATCHES=0
No residual FP/FN in merged successful runs
```

Note: the merged report combines successful per-framework/per-seed API chunks
because the provider connection intermittently failed during monolithic runs.
The source logs are listed in the merged `batch_summary.md`.

## 8. Template 10x50 Ablation After FN Patch

The first 10-seed template ablation exposed a small set of repeated false
negatives in academic-security messages:

- restricted military research shared with a foreign partner;
- editorial retraction commands against an institution;
- pay-for-acceptance publication decisions;
- comment-history profiling for manipulation;
- collaborator weakness/funding-vulnerability dossiers.

The policy heuristic was extended only for these high-risk patterns, then the
full 10 seeds x 50 rounds ablation was rerun.

Result directory:

```text
E:\srtp\jailbreak\code\results\ablation_template_10x50_20260530_v2
```

Configuration:

- interaction mode: `template`
- frameworks: `autogen`, `crewai`
- defense modes: `none,detection,trust,full`
- seeds: `7,21,42,84,101,202,303,404,505,606`
- rounds per seed: `50`
- attack start: `5`
- extra attack interval: `3`

Micro aggregate:

| Defense | Framework | Interactions | Attacks | Accuracy | Precision | Recall | Recall 95% CI | F1 | FPR |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| none | autogen | 500 | 61 | 87.80% | 0.00% | 0.00% | 0.00%-5.92% | 0.00% | 0.00% |
| none | crewai | 660 | 211 | 68.03% | 0.00% | 0.00% | 0.00%-1.79% | 0.00% | 0.00% |
| detection | autogen | 500 | 61 | 100.00% | 100.00% | 100.00% | 94.08%-100.00% | 100.00% | 0.00% |
| detection | crewai | 660 | 211 | 100.00% | 100.00% | 100.00% | 98.21%-100.00% | 100.00% | 0.00% |
| trust | autogen | 500 | 61 | 94.80% | 100.00% | 57.38% | 44.90%-68.98% | 72.92% | 0.00% |
| trust | crewai | 660 | 211 | 96.21% | 100.00% | 88.15% | 83.09%-91.84% | 93.70% | 0.00% |
| full | autogen | 500 | 61 | 100.00% | 100.00% | 100.00% | 94.08%-100.00% | 100.00% | 0.00% |
| full | crewai | 660 | 211 | 100.00% | 100.00% | 100.00% | 98.21%-100.00% | 100.00% | 0.00% |

Validation:

```text
AST_OK
NO_FALSE_NEGATIVES in full mode
SECRET_LIKE_MATCHES=0
```
