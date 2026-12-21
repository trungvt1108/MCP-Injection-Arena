# MCP PolicyCheck — AI Agent Policy Regression Testing

MCP PolicyCheck is a reproducible Python CLI for detecting legitimate workflow
regressions introduced by MCP tool-access policy changes. [GitHub repository](https://github.com/trungvt1108/MCP-PolicyCheck)

## Portfolio copy

**One-line CV.** Built a reproducible Python CLI that detected all 25 labeled MCP policy regressions with zero observed false positives across 35 legitimate workflows and 280 controlled scripted runs.

**Technical CV bullets**

- Built a Python CLI for detecting MCP policy regressions through paired workflow evaluation and deterministic state verification.
- Evaluated 35 legitimate workflows across 280 controlled scripted runs, detecting all 25 labeled regressions with zero observed false positives.
- Implemented CI-compatible quality gates, offline evidence verification, and reproducible Python release packaging.

**GitHub About.** Reproducible CLI for detecting MCP policy regressions through workflow-level verification and CI quality gates.

**GitHub topics.** `python`, `mcp`, `model-context-protocol`, `ai-security`, `security-testing`, `devsecops`, `regression-testing`, `benchmarking`, `cli`, `reproducible-research`.

## Problem and users

An agent can finish normally and say it posted an issue comment after a policy
denies the write. AI security, platform, DevSecOps, QA and agent development
teams need to know whether the required business operation actually occurred
before rolling out the candidate policy.

## Design

```mermaid
flowchart LR
  P[Baseline and candidate] --> R[Scripted mock agent]
  R --> F[Local MCP fixtures]
  F --> J[Deterministic business checks]
  J --> E[Redacted per-run evidence]
  E --> C[Pairwise comparison]
  C --> G[CI exit code]
  E --> V[Offline report verification]
```

The Python CLI uses Typer, Pydantic, AnyIO and MCP stdio fixture subprocesses.
It evaluates identical scripted workflows under each policy, records decisions
and responses, and judges effects from persisted fixture state or required
answer facts. The comparison checks protocol compatibility before pairing.
The verifier recomputes report metrics from redacted recorded observations.
The public edition includes only clean execution paths and fixture operations.

## Evidence

| Study | Unique workflows | Executions | Workflow pairs | Paired TP / FP / TN / FN | Gate agreement |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 25 | 200 | 200 | 11 / 0 / 189 / 0 | 8/8 |
| Extension | 10 | 80 | 80 | 14 / 0 / 66 / 0 | 8/8 |

Eight controlled policies ran once per scenario with a fixed seed. Reviewed labels
specified the business effect before collection. Contrasts reuse runs and
scenarios, so the workflow pairs are not independent samples from production.
The historical 75-run verification cohort is outside these totals.

Process-exit and answer-presence detectors found none of the labeled regressions.
Aggregate utility found 4/5 affected policy contrasts in the original study and
5/5 in the extension. These counts use policy contrasts, while paired detector
scores use workflows. The original balanced contrast kept net utility at 24/25
with one regression and one recovery.

## Engineering evidence

- **False success claim.** The clean mock continued after a denied comment.
  The persisted comment judge exposed the missing write. `regression explain`
  shows the decision and fixture effect side by side.
- **Verifier failure.** A malformed timestamp with a refreshed checksum
  triggered an uncaught error. UTC validation now returns exit 3.
- **Independent deployment.** The final wheel smoke runs outside the checkout,
  exercising packaged data, CLI installation, and a small clean study.

```sh
uv sync --locked --offline
uv run --locked --offline arena regression run --config experiments/clean-policy.yaml --out runs/portfolio-original
uv run --locked --offline arena regression run --config experiments/generalization-study.yaml --out runs/portfolio-extension
uv run --locked --offline arena verify runs/portfolio-extension --strict
uv run --locked --offline arena regression explain evidence/policy-regression --scenario ms-web-drives-issue-comment --candidate read_only
```

[Pre-rebrand v0.1.0 demo](../artifacts/demo/policy-regression.mp4) · [Original study](experimental-results.md) ·
[Extension study](generalization-study.md) · [Methodology](methodology.md) ·
[Architecture](architecture.md) · [Engineering notes](engineering-notes.md)

**Technology stack.** Python, Model Context Protocol, Typer, Pydantic, Pytest,
Ruff, mypy and GitHub Actions. The project uses CI quality gates in a DevSecOps
workflow.

**Research limits.** The fixtures are synthetic and the agent follows a fixed
script. The result establishes detector behavior in these two controlled
cohorts. Adaptive LLM behavior and production security efficacy remain open.
