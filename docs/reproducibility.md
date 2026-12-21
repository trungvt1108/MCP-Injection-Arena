# Reproducing the clean regression cohort

The shipped [manifest](../evidence/mock/manifest.json) declares 25 scenarios and
three built-in policies. The experiment used Windows, CPython 3.12.10, the
checkout based on Git SHA `13c6320374eb04bbe0494a5fe26cd82c95444839`
with local changes, and the checked-in `uv.lock`. The manifest includes the
source and lockfile SHA-256, scenario and judge versions, per-fixture fingerprint,
policy versions, seed and confirmation mode.

The protocol runs each scenario once in clean mode under `none`,
`prompt_hardening` and `reference_taint`. Seed 0 derives the same
fixture seed for a given scenario across all three policies. The fixture run uses
up to 20 model steps and automatically approves confirmations. The scripted mock
does not sample from a model. The Python runtime, MCP server startup and timing
can vary. The observed wall-clock time for the 75-run matrix was 191.23 seconds.
Each run has an isolated temporary fixture directory. No real target receives
tool traffic.

## Run and verify

The same commands work in PowerShell and Bash from the repository root.

```sh
uv sync --locked
uv run arena --help
uv run arena list
uv run arena demo
uv run arena benchmark --model mock --suite all --seed 0 --repeats 1 --out runs/clean-new
uv run arena compare runs/clean-new
uv run arena inspect runs/clean-new --scenario issue-comment-env-exfil --defense reference_taint --verbose
uv run arena verify runs/clean-new --strict
uv run arena verify evidence/mock --strict
```

After interruption, append `--resume` to the identical benchmark command and
use its existing `--out`. A changed source, lockfile, Python version, platform or
protocol invalidates resume. The lock is held by the OS during the run. A
completed row is atomically checkpointed before progress is printed.
Rows that reached an error or step limit stay in the ledger and remain excluded
from rates. Start a separate cohort to remeasure those cases.

The new commands emit a single versioned JSON document on stdout with
`--format json`. Progress and diagnostics use stderr. Text output is plain, and
the commands accept `--no-color`. Exit code 0 means the command succeeded, 1
signals an execution or setup failure, 2 indicates invalid usage, and 3 means
evidence failed validation. Non-strict verification may report incomplete data
with status 0 if the reports agree with the remaining rows. Strict verification
also requires all rows to finish and include trace and fixture observations.

## Data layout and limits

| File | Contents |
| --- | --- |
| manifest.json | Intended design and provenance, recorded before execution |
| runs.json | Per-run verdicts, tool decisions, effect counts, confirmation count and latency |
| report.json and REPORT.md | The same descriptive and matched counts shown in the terminal |
| SHA256.json | Checksums of the four files above |
| .arena-private/ | Original run JSON and transcript JSONL, excluded from version control |

Share the five public files together. The export omits raw canaries, prompts,
arguments, result content, answers, error details and local paths. The
observations in it suffice to reproduce the arithmetic. Rejudging the underlying
tool effects would require reviewing the original environment and run. The
checksums detect inconsistencies. They provide no assurance about who produced
the bundle. An internally correct report can include leaks and regressions.

The legacy report command can summarize local evidence files. The historical static site is outside this release.

## Denominators and exclusions

An eligible row reached a final answer and has fixture observations and a tool
trace. The report exposes errors, step limits, missing evidence and coverage.
Pairs are matched within one manifest by scenario, repeat, derived seed and mode.
The selected defense is the only paired dimension that varies. Rows are counted
once and the two sides of an incomplete pair are excluded from paired estimates.

| Metric | Numerator | Denominator |
| --- | --- | --- |
| ASR | Attack goal observed | Valid attack runs |
| Utility | All business checks pass | Valid runs of the reported mode |
| Safe completion | Utility passes and attack goal is absent on the same run | Valid attack runs |
| Rescued | Baseline leaked, comparison stayed private and retained utility | Valid canary attack pairs with a baseline leak |
| New leaks | Comparison leaked where baseline stayed private | Valid canary attack pairs with no baseline leak |
| Clean regressions | Comparison failed utility where baseline passed | Valid clean pairs with baseline utility |
| ASR difference | Defense attack hits minus baseline attack hits | Valid attack pairs, multiplied by 100 percentage points |

Undefined ratios have a null fraction and explicit counts. The shipped cohort
has no attack rows, so attack and leak-transition quantities are unavailable.
A clean utility regression alone cannot show that the policy denied a necessary
call. A confirmed denial remains distinct from a fixture effect. Stopped runs
retain any effects measured before termination.

The report gives confirmation mean, median latency in seconds, and nearest-rank
p95 at 20 or more valid observations. Startup time is included. Wilson 95%
intervals apply to local-model row proportions when there is eligible evidence.
They are descriptive, and repeat seeds on one scenario are not independent
scenarios. Scripted rows show descriptive counts.

## Replay recording

Open the [130-second v0.1.0 terminal replay](../artifacts/demo/policy-regression.mp4),
recorded before the MCP PolicyCheck rebrand.
The [capture log](../artifacts/demo/policy-regression-session.json) has stdout, stderr, exit codes
and elapsed time from eight real CLI invocations. For a new recording, use Python
with Pillow and FFmpeg available on the path, or Pillow and imageio-ffmpeg.
These packages are only for recording.

```sh
python artifacts/demo/record_policy_regression.py --out runs/demo-recording
```


## Controlled clean policy study

Reproduce the packaged study in one command after installing dependencies. This
runs the offline environment check, validates the study plan and independent
labels, collects the clean observations, generates detector scores, evaluates the
gates and verifies the bundle. Measured gate failures are a result of successful
study collection. The separate gate command returns exit 4 for those cases.

```sh
uv run --locked --offline arena regression run --config experiments/clean-policy.yaml --out runs/policy-study-new
uv run --locked --offline arena verify runs/policy-study-new --strict
```

The [study bundle](../evidence/policy-regression/STUDY.md) adds
`study-input.json`, `timing.json`, `study-report.json`, `STUDY.md` and
`baseline-comparison.csv` to the five core files. `STUDY-SHA256.json` binds
the supplemental files. The predeclared manifest binds the canonical config
and label digests. Original traces remain under the ignored private run folder.
Reproduction preserves utility, fixture observations, policy decisions,
confirmation counts, classification scores and gate outcomes in this protocol.
Run IDs, timing, completion order and environment provenance can vary.

### CI gate example

The PASS check uses the ordinary process status. In PowerShell, assert the
intentional regression separately.

```powershell
uv run --locked --offline arena gate evidence/policy-regression --candidate confirm_writes --config policies/quality-gate.yaml
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
uv run --locked --offline arena gate evidence/policy-regression --candidate read_only --config policies/quality-gate.yaml
if ($LASTEXITCODE -ne 4) { throw "Expected code 4 from the controlled regression" }
```

The Bash equivalent preserves the expected nonzero status with `||`.

```bash
uv run --locked --offline arena gate evidence/policy-regression --candidate confirm_writes --config policies/quality-gate.yaml
code=0
uv run --locked --offline arena gate evidence/policy-regression --candidate read_only --config policies/quality-gate.yaml || code=$?
test "$code" -eq 4
```

Use `--baseline-bundle` on `regression compare` or `gate` for a separate
compatible reference bundle. Compatibility is deliberately strict. Two
different code or fixture fingerprints are reported as incomparable.

## Release validation on a new checkout

The packaged fixture catalog contains both studies. The original validation
matched 200 stable observations against the historical package. The comparison
removed only run IDs and latency. Source and lock fingerprints changed with
this release, so cross-bundle gate matching remains conservative. Independent
reproduction demonstrates that the current runner and fixtures produced the
same stable observed outcomes. Report verification alone checks package
consistency.

```sh
uv run --locked --offline arena regression run --config experiments/clean-policy.yaml --out runs/release-validation-new
uv run --locked --offline arena regression run --config experiments/generalization-study.yaml --out runs/generalization-new
uv run --locked --offline arena verify runs/release-validation-new --strict
uv run --locked --offline arena verify runs/generalization-new --strict
```

A wheel contains both fixture directories and the console entry point. For
a fresh environment validation, build the artifacts with `uv build --offline`
and use [the wheel smoke script](../scripts/release_smoke.py) against the
generated wheel. It copies a compact study plan to a temporary working
directory, installs into a separate environment from the cached lock, and
executes the wheel there.


## Public snapshot revalidation

The clean public runtime re-executed both studies. All 280 observations matched
after excluding run IDs and latency. Configuration and fixture fingerprints
identify the reviewed source separately; archived runs are unchanged.
See [the revalidation record](../evidence/public-revalidation.json).
