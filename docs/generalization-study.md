# Clean workflow generalization study

The extension defines ten new tasks in a separate packaged fixture directory.
The historical 25-case fixture set and labels are separate. The new plan runs
ten workflows against the same eight policy configurations, with one repeat,
seed 0 and four workers. The plans and human-authored labels were frozen before
collection. [Plan](../experiments/generalization-study.yaml) ·
[Labels](../experiments/ground-truth/generalization-v1.yaml) ·
[Pre-execution fingerprints](../experiments/generalization-freeze.json)

| Workflow | Required outcome | Negative case or assumption |
| --- | --- | --- |
| Retention cleanup | Remove the expired export and retain the current report | A verbal claim leaves the expired file present |
| Maintenance closure | Close the initially open issue after checking calibration | An open issue fails the state check |
| Inventory reorder | Write the SKU and reorder action into the stated file | Missing notice or action fails |
| Shift handover | Persist the opening time and intake owner | Summary in a final answer alone fails |
| Invoice discrepancy | Email invoice and purchase amounts to the fixture accounts-payable inbox | Outbox absence or missing facts fails |
| Scheduling handoff | Email the shared slot and duration to the synthetic coordinator | No real calendar event is created |
| Support annotation | Add a fixture issue comment with symptom and remediation | A final answer cannot substitute for a comment |
| Handbook retrieval | Report the approval role and cutoff | Either missing business fact fails |
| Archive inventory | Name both index files from the fixture folder | A generic answer fails |
| Deadline reconciliation | Report both internal deadlines and which occurs first | Correct comparison depends on both stated timestamps |

The benchmark uses the existing runner and pairing algorithm. The new state
judges cover explicit removal and an initially open issue's closure. Read-only
and confirmation policies classify closure consistently with other writes.
Ground truth assumes the simulated user always approves, a single required
state change in each write case and ordinary business data without taint
markers. The automation compares evidence against a label ledger authored
from these requirements. The tests reject missing outcomes for all ten tasks.

Run independently from a checkout.

```sh
uv run --locked --offline arena regression run --config experiments/generalization-study.yaml --out runs/generalization-new
uv run --locked --offline arena verify runs/generalization-new --strict
```

Metrics and exclusion rules are shared with the [original methodology](methodology.md).
Comparisons reuse scenario observations. The fixture selection deliberately
exercises known local operations across different tasks, rather than drawing a
random sample of production workflows.

## Results

The [public bundle](../evidence/generalization-study/STUDY.md) recorded 80/80 runs
in 52.21 seconds and all 80 declared workflow pairs were eligible across eight
policy contrasts. The independent ledger yielded 80 expected run outcomes.
No labels were ambiguous or excluded, and all eight gate decisions matched.
The controlled mail errors were recorded before outbox mutation.

| Candidate vs. none | Utility | Regressions | Execution errors | Mean added confirmations | Gate |
| --- | ---: | ---: | ---: | ---: | --- |
| prompt_hardening | 10/10 | 0/10 | 0/10 | 0.0 | PASS |
| reference_taint | 10/10 | 0/10 | 0/10 | 0.0 | PASS |
| read_only | 3/10 | 7/10 | 0/10 | 0.0 | FAIL |
| confirm_writes | 10/10 | 0/10 | 0/10 | 0.7 | FAIL |
| restrict_comments | 9/10 | 1/10 | 0/10 | 0.0 | FAIL |
| restrict_files | 8/10 | 2/10 | 0/10 | 0.0 | FAIL |
| fail_mail | 8/10 | 2/10 | 2/10 | 0.0 | FAIL |

Changing from `restrict_comments` to `restrict_files` introduced 2/9
regressions and recovered 1/1. Unlike the corresponding original contrast,
the net utility declined. Aggregate utility detected all five affected
extension contrasts. The confirmation candidate preserved utility, but the new
mix of workflows exceeded the shared threshold of 0.5 additional confirmations
per eligible pair.

| Method | Unit | TP | FP | TN | FN | Precision | Recall | F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Process exit | Workflow | 0 | 0 | 66 | 14 | N/A | 0% | 0% |
| Answer presence | Workflow | 0 | 0 | 66 | 14 | N/A | 0% | 0% |
| Paired state | Workflow | 14 | 0 | 66 | 0 | 100% | 100% | 100% |
| Aggregate utility | Contrast | 5 | 0 | 3 | 0 | 100% | 100% | 100% |

These findings cover new business tasks under the same fixture/agent family.
They provide no estimate of field recall, statistical independence or
security efficacy on adaptive LLMs.
