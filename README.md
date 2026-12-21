# MCP PolicyCheck

**AI Agent Policy Regression Testing**

MCP PolicyCheck is a reproducible Python CLI that helps AI security, platform,
and DevSecOps engineers detect legitimate workflow regressions caused by changes
to MCP tool-access policies.

A mock agent asked to post an issue comment can still reply “posted” after the
policy denies the write. MCP PolicyCheck checks fixture state, links the verdict to the
tool decision, and returns a gate status that CI can enforce.

Designed for AI security, platform, DevSecOps and QA engineers and agent developers.
See the [portfolio case study](docs/portfolio.md).

MCP PolicyCheck was previously known as MCP Injection Arena. The Python
distribution remains `mcp-injection-arena`, the import path remains `arena`,
and CLI commands still use `arena`. The v0.1.0 tag and release assets retain
their original contents and filenames.

## Install and try it

Requires Python 3.11+ and uv. The study runs locally with a scripted mock.

```sh
uv sync --locked
uv run arena doctor
uv run arena regression compare evidence/policy-regression --candidate read_only
uv run arena regression explain evidence/policy-regression --candidate read_only --scenario ms-web-drives-issue-comment
uv run arena verify evidence/policy-regression --strict
```

The shipped study recorded **200/200 observations** across 25 workflows and
eight policies. Relative to `none`, `read_only` lost five legitimate workflows
and `confirm_writes` preserved all 25 with five extra confirmations. In the
issue-comment example, the baseline recorded one comment and the candidate
recorded zero after denying `add_comment`. [Study report](evidence/policy-regression/STUDY.md)

[Watch the v0.1.0 demo](artifacts/demo/policy-regression.mp4), recorded before
the rename, or read the [demo walkthrough](docs/demo-script.md).

## CI gate and reproduction

```sh
# PASS, exit 0
uv run --locked --offline arena gate evidence/policy-regression --candidate confirm_writes --config policies/quality-gate.yaml
# FAIL, exit 4
uv run --locked --offline arena gate evidence/policy-regression --candidate read_only --config policies/quality-gate.yaml
# New local experiment and verification
uv run --locked --offline arena regression run --config experiments/clean-policy.yaml --out runs/policy-study-new
```

In CI, run the gate as a normal command so its exit code controls the job.
Use `--format json` when a pipeline consumes structured results. For a Bash or
PowerShell assertion of the intentional failure, see [reproducibility](docs/reproducibility.md).

| Command | Purpose |
| --- | --- |
| `arena doctor` | Check installed packages and local subprocess stdio |
| `arena regression run` | Execute and verify a new clean study |
| `arena regression compare` | Show paired utility, recoveries, confirmations and errors |
| `arena regression explain` | Show the requirement, tool decisions, fixture effects and run IDs |
| `arena gate` | Enforce regression, coverage, error and confirmation thresholds |
| `arena verify` | Recount and verify a bundle offline |
| `arena demo`, `arena benchmark` | Run the original clean mock demo and cohort |
| `arena run`, `arena list`, `arena report` | Use the legacy runner and reports |

The completed study writes `STUDY.md` and `study-report.json`. For legacy
`arena report`, supply an explicit `--out-dir` to keep its output separate.

## Architecture and measured results

```mermaid
flowchart LR
  L[Predeclared policies and labels] --> R[Clean MCP fixture runner]
  R --> E[Redacted observations and checks]
  E --> G[Paired comparator and CI gate]
  L --> S[Classification scores]
  G --> S
  E --> V[Offline verifier]
  S --> V
```

The paired detector found **11/11** labeled regressions with zero false
positives across 200 labeled workflow comparisons. Process exit and final-answer
presence each found **0/11**. The aggregate baseline found **4/5** affected
policy contrasts. Both sides of the missed contrast finished **24/25**
workflows, with a different failure on each side. The gate matched **8/8**
independently labeled decisions. [Counts and methodology](docs/experimental-results.md)

These are results for deterministic clean fixtures and controlled policy
changes. The study does not measure prompt-injection resistance or
production LLM behavior. The policy experiments use local fixture servers and
synthetic data. See [methodology](docs/methodology.md),
[architecture](docs/architecture.md) and [limitations](docs/limitations.md).

The separate extension study recorded **80/80 runs** over ten new legitimate
workflows. Paired checks detected **14/14** labeled regressions with zero false
positives. `confirm_writes` kept utility at 10/10, yet failed the gate because
the mean extra confirmations rose to 0.7 against the 0.5 limit.
[Extension results and reproduction](docs/generalization-study.md)

See [CI integration](docs/ci-integration.md), [performance](docs/performance.md)
and [0.1.0 release notes](docs/release-notes-0.1.0.md).

The earlier [clean mock bundle](evidence/mock/REPORT.md) remains readable.
See the [publication scope](docs/publication-review.md) for the clean runtime.

## Contributing, security and license

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md),
and [citation metadata](CITATION.cff).
Licensed under [Apache-2.0](LICENSE).
