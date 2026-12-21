# Release performance

Measured during the earlier clean release validation on Windows 11, CPython 3.12.10, Intel Core i7-12650H
(10 cores, 16 logical processors), with about 16 GiB RAM. Each workload
uses the same subset of the extension fixtures under `none` and
`confirm_writes`, with one run per scenario and policy. Sequential and
four-worker runs produced matching stable observations within each size.

| Workflows / executions | Workers | Wall time (s) | Wall time per execution (s) | Pooled median (s) | Pooled p95 (s) | Evidence finalization (s) | Verification (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 / 8 | 1 | 12.748 | 1.593 | 1.548 | N/A | 0.108 | 0.018 |
| 4 / 8 | 4 | 4.636 | 0.579 | 2.163 | N/A | 0.056 | 0.021 |
| 10 / 20 | 1 | 33.371 | 1.669 | 2.010 | 2.103 | 0.071 | 0.018 |
| 10 / 20 | 4 | 12.824 | 0.641 | 2.653 | 2.883 | 0.063 | 0.020 |

The process timer includes fixture preparation and subprocess startup.
Per-run latency includes tool execution and local MCP stdio startup.
Finalization starts after the last durable row checkpoint and excludes the
separately timed verification call. Pooled p95 uses nearest rank with
at least 20 measured operations across both policies. These are one
measurement per configuration, without an isolated estimate of setup
cost or process-tree peak memory. Timing can vary with scheduling, caches
and CPU contention. Four workers reduced wall time here even though
pooled median per-run latency increased. The timing runs add no independent
workflow observations to the correctness study.

[Machine-readable measurements](../evidence/performance-release/measurements.json)
and [checksum](../evidence/performance-release/SHA256.json).

```sh
uv run --locked --offline python scripts/measure_performance.py --out runs/performance-new.json
```
