# CI integration

The checked-in workflow installs the locked dependencies, runs Ruff, strict
mypy and pytest, and checks the CLI. It verifies the historical, original and
generalization bundles. It runs the wheel smoke on the selected Python 3.12
Windows and Ubuntu jobs. Checkout has read-only repository permission and
does not persist credentials. Build-time package downloads may be required
to seed a new runner. The fixture commands run offline after installation.

## Reject a candidate

Run the gate as an ordinary command so the CI job fails for exit 4.

```bash
uv run --locked --offline arena gate evidence/policy-regression \
  --candidate read_only --config policies/quality-gate.yaml
```

A controlled validation job should assert exit 4. An unexpected configuration
or evidence error must fail that validation.

```bash
status=0
uv run --locked --offline arena gate evidence/policy-regression \
  --candidate read_only --config policies/quality-gate.yaml || status=$?
test "$status" -eq 4
```

The equivalent PowerShell guard is `if ($LASTEXITCODE -ne 4) { exit 1 }`.
Exit codes 0, 1, 2, 3 and 4 mean passed, setup failure, invalid usage,
invalid evidence and failed measured thresholds. A positive CI smoke uses
`--candidate confirm_writes`. The gate validates evidence structure, report
consistency and pair eligibility before applying thresholds.

The gate assertions, lint, types, evidence verification and wheel smoke were
exercised locally. See [test report](test-report.md) for the executed test scope.
The Actions configuration was reviewed locally. No new remote CI run was observed.
