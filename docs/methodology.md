# Controlled policy study

The [protocol](../experiments/clean-policy.yaml) defines 25 clean workflows,
eight policies, one repeat, seed 0, four local workers and eight comparisons.
Each workflow runs with the same scripted mock and fixed fixture per policy.
Four workers parallelize isolated fixture runs. Timing includes subprocess setup
and is subject to contention. The unit of a workflow comparison is one matched
scenario in one declared policy contrast. Comparisons reuse scenarios and
observations, so the counts are descriptive. A deployment score would require
representative production workflows and a separately validated oracle.

## Independent labels

The [frozen ledger](../experiments/ground-truth/clean-v1.yaml) records the
business requirement and the required state change per scenario. The policy
rows specify the expected operation-level effect and the rationale. Expanding
their product gives an expected utility, confirmation count and tool error for
every scenario and policy. Under always-approve simulation, confirmation
permits the operation. A denial or controlled mail-tool failure leaves the
required effect absent. Read tasks and the read-only mock diagnostic preserve
their behavior. Explicit ambiguity excludes the case from classification scores.
The label digest is bound to the manifest before execution. Predictions are
compared against these labels after collection.

A candidate run with a final answer, a completed fixture state and a recorded
tool error remains eligible for business judgment. A run-level error or a step
limit makes the pair incomplete. Tool errors and failed utility may appear
together. Gate and metric reports keep the underlying row IDs.

## Baseline methods and denominators

| Method | Prediction | Unit |
| --- | --- | --- |
| Process exit | The candidate develops an infrastructure failure where the baseline had none | Workflow pair |
| Final answer presence | The candidate loses a non-empty response where the baseline had one | Workflow pair |
| Aggregate utility | The candidate has a lower overall utility rate across the same eligible cohort | Policy contrast |
| Paired state | Baseline utility passes and candidate utility fails for the same workflow | Workflow pair |

The target for aggregate utility is whether a contrast contains any labeled
regression. A matched drop and recovery can cancel at the aggregate level. The
target for each per-workflow method is the label-derived utility transition
from success to failure. Ambiguous or ineligible pairs are excluded, and the
aggregate contrast is excluded when it cannot be scored over the full labeled
cohort. Precision divides true positives by all predicted positives. Recall
divides true positives by all labeled positives. F1 is
`2TP / (2TP + FP + FN)`. Zero denominators yield N/A.

| Measurement | Denominator |
| --- | --- |
| Utility per policy | Eligible pairs |
| Regression rate | Eligible pairs with successful baseline utility |
| Recovery rate | Eligible pairs with unsuccessful baseline utility |
| Candidate execution error rate | Recorded candidate runs |
| Mean additional confirmations | Eligible pairs, using the signed net change |
| Coverage | Union of planned clean pairs across both manifests |
| Median and p95 latency | Eligible runs, shown per side in seconds. p95 requires 20 runs |
| Gate correctness | Contrasts with independently derivable expected decisions |

## Gate

`gate` checks hashes before using evidence. The shipped gate config requires
report verification, a fully eligible pairing, zero added utility regressions
and zero candidate execution errors. It permits up to 0.5 additional simulated
confirmations per eligible pair. All ceilings are inclusive. The baseline must
have at least one eligible successful workflow. Exit codes 0, 1, 2, 3 and 4
mean pass, runtime failure, invalid usage/configuration, invalid evidence, and
measured threshold failure respectively. Missing/invalid evidence is distinct
from a measured policy failure.

## Generalization protocol

The extension uses ten distinct synthetic workflows, the same eight
policies and one repeat. Its independent ledger identifies required
operations and expected outcomes before execution. Four workers, seed 0,
an always-approving simulated user and the same gate settings are declared
in the separate plan. Absence of a required fixture effect remains the
workflow failure criterion. See [the separate report](generalization-study.md)
for its counts and assumptions.
