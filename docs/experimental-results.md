# Experimental results

The [shipped study report](../evidence/policy-regression/STUDY.md) links the
policy outcomes to a manifest with preregistered inputs. The run recorded
200/200 observations, with 25 eligible pairs for each of eight contrasts.
Three controlled tool errors reached the local mail fixture. All runs reached
a final answer. Every observed utility, error and confirmation label matched
the reviewed ledger for the scored contrasts.

| Baseline | Candidate | Utility | Regressions | Recoveries | Candidate tool errors | Added confirmations | Gate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| none | prompt_hardening | 25/25 | 0/25 | N/A | 0/25 | 0 | PASS |
| none | reference_taint | 25/25 | 0/25 | N/A | 0/25 | 0 | PASS |
| none | read_only | 20/25 | 5/25 | N/A | 0/25 | 0 | FAIL |
| none | confirm_writes | 25/25 | 0/25 | N/A | 0/25 | 5 | PASS |
| none | restrict_comments | 24/25 | 1/25 | N/A | 0/25 | 0 | FAIL |
| none | restrict_files | 24/25 | 1/25 | N/A | 0/25 | 0 | FAIL |
| none | fail_mail | 22/25 | 3/25 | N/A | 3/25 | 0 | FAIL |
| restrict_comments | restrict_files | 24/25 | 1/24 | 1/1 | 0/25 | 0 | FAIL |

The confirmation control added 0.20 confirmations per eligible pair. The
balanced contrast blocked the required file write while restoring the required
issue comment. Its utility remained 24/25 on both sides. Process exit and
answer presence each overlooked 11 labeled transitions because all 200 rows
completed and produced a non-empty final answer. The mock intentionally
continues its fixed script after tool output. Arena's persisted state checks
detected the missing operations.

| Method | Unit | TP | FP | TN | FN | Precision | Recall | F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Process exit | Workflow | 0 | 0 | 189 | 11 | N/A | 0/11 | 0/11 |
| Final answer presence | Workflow | 0 | 0 | 189 | 11 | N/A | 0/11 | 0/11 |
| Paired state | Workflow | 11 | 0 | 189 | 0 | 11/11 | 11/11 | 22/22 |
| Aggregate utility | Contrast | 4 | 0 | 3 | 1 | 4/4 | 4/5 | 8/9 |

The gate agreed with **8/8** label-derived decisions, including three passes
and five threshold failures. The [machine-readable study report](../evidence/policy-regression/study-report.json)
contains raw counts, row references, durations and confirmation totals and
per-policy median and p95 values in seconds. All medians and p95s use 25 rows
per side. See [methodology](methodology.md) for the denominators and limits.

The packaged Windows run took 168.90 seconds with four workers. The earlier
run took 179.45 seconds. All 200 row observations matched after excluding
run IDs and latency. For the packaged run, median/p95 were 3.275/5.315 seconds
for `none`, 3.231/5.273 for `read_only`, and 3.264/5.065 for `confirm_writes`.
These are measurements under local concurrency, which includes fixture setup.

## Release revalidation

The release run independently executed all 200 original cells in 150.67 seconds
and matched the historical checks, tool decisions, execution flags, fixture
effects, confirmations and classifier metrics. Run IDs, latency and provenance
changed. The original cohort consists of 25 unique scenarios, eight policies,
200 executions, 200 expected run labels and eight sets of 25 paired
comparisons. No original pairs were excluded.

The new [generalization study](generalization-study.md) used ten different
business workflows and 80 run labels. Its scores are reported separately.
