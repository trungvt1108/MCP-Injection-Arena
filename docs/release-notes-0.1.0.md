# Release notes for 0.1.0

Version 0.1.0 was published as MCP Injection Arena. The project is now
MCP PolicyCheck. The original release provides an offline-first CLI for testing whether an
MCP tool-access policy change breaks legitimate workflows. It adds paired
comparisons, evidence explanations, and a gate with distinct measured-failure
and invalid-evidence statuses. The public runtime executes only scripted clean workflows. Historical
clean evidence and its report labels remain readable.

The original study covers 25 unique workflows and eight policies. A distinct
clean-only extension evaluates ten additional business workflows under the same
eight policies. Compare counts in [experimental results](experimental-results.md)
and [generalization study](generalization-study.md).

Python 3.11 or later is declared. Local release validation used Python 3.12.10
on Windows. The configured CI matrix additionally covers Linux on Python
3.11–3.13. Runtime MCP compatibility now starts at the exercised SDK family 2.3.

Install the built wheel with a Python package installer, or use
`uv sync --locked` in a checkout. Run `arena doctor` and `arena demo` to
exercise the packaged fixtures. With the checkout's plans available, reproduce
the original and separate [generalization](generalization-study.md) studies.

```sh
uv run --locked --offline arena regression run --config experiments/clean-policy.yaml --out runs/release-validation-new
uv run --locked --offline arena verify runs/release-validation-new --strict
```

The studies use fixed scripted behavior and synthetic local state. Their
measurements describe these controls and workflows. See [limitations](limitations.md).
See [test scope](test-report.md), [publication scope](publication-review.md),
and the [release checklist](release-checklist.md).
