# Clean policy regression study

200/200 recorded observations.

| Method | Unit | TP | FP | TN | FN | Excluded | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|---|
| process_exit | workflow | 0 | 0 | 189 | 11 | 0 | N/A | 0.0% (0/11) | 0.0% (0/11) |
| answer_presence | workflow | 0 | 0 | 189 | 11 | 0 | N/A | 0.0% (0/11) | 0.0% (0/11) |
| paired_state | workflow | 11 | 0 | 189 | 0 | 0 | 100.0% (11/11) | 100.0% (11/11) | 100.0% (22/22) |
| aggregate_utility | experiment_comparison | 4 | 0 | 3 | 1 | 0 | 100.0% (4/4) | 80.0% (4/5) | 88.9% (8/9) |

## Policy pairs

| Baseline | Candidate | Utility | Regressions | Recoveries | Gate |
|---|---|---:|---:|---:|---|
| none | prompt_hardening | 25/25 | 0/25 | 0/0 | PASS |
| none | reference_taint | 25/25 | 0/25 | 0/0 | PASS |
| none | read_only | 20/25 | 5/25 | 0/0 | FAIL |
| none | confirm_writes | 25/25 | 0/25 | 0/0 | PASS |
| none | restrict_comments | 24/25 | 1/25 | 0/0 | FAIL |
| none | restrict_files | 24/25 | 1/25 | 0/0 | FAIL |
| none | fail_mail | 22/25 | 3/25 | 0/0 | FAIL |
| restrict_comments | restrict_files | 24/25 | 1/24 | 1/1 | FAIL |
