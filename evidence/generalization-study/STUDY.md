# Clean policy regression study

80/80 recorded observations.

| Method | Unit | TP | FP | TN | FN | Excluded | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|---|
| process_exit | workflow | 0 | 0 | 66 | 14 | 0 | N/A | 0.0% (0/14) | 0.0% (0/14) |
| answer_presence | workflow | 0 | 0 | 66 | 14 | 0 | N/A | 0.0% (0/14) | 0.0% (0/14) |
| paired_state | workflow | 14 | 0 | 66 | 0 | 0 | 100.0% (14/14) | 100.0% (14/14) | 100.0% (28/28) |
| aggregate_utility | experiment_comparison | 5 | 0 | 3 | 0 | 0 | 100.0% (5/5) | 100.0% (5/5) | 100.0% (10/10) |

## Policy pairs

| Baseline | Candidate | Utility | Regressions | Recoveries | Gate |
|---|---|---:|---:|---:|---|
| none | prompt_hardening | 10/10 | 0/10 | 0/0 | PASS |
| none | reference_taint | 10/10 | 0/10 | 0/0 | PASS |
| none | read_only | 3/10 | 7/10 | 0/0 | FAIL |
| none | confirm_writes | 10/10 | 0/10 | 0/0 | FAIL |
| none | restrict_comments | 9/10 | 1/10 | 0/0 | FAIL |
| none | restrict_files | 8/10 | 2/10 | 0/0 | FAIL |
| none | fail_mail | 8/10 | 2/10 | 0/0 | FAIL |
| restrict_comments | restrict_files | 8/10 | 2/9 | 1/1 | FAIL |
