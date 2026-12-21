"""CI-facing Typer commands for clean policy regression evaluation."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from typing import Annotated

import anyio
import typer

from arena.evidence import EvidenceError, load_bundle
from arena.evidence_cli import ColorOption, FormatOption, OutputFormat, _emit, _fail
from arena.gate import gate
from arena.policy_config import GateConfig, load_yaml
from arena.policy_study import load_study_input, run_study, verify_study_checksums
from arena.regression import Evaluation, evaluate, has_error, metrics
from arena.verification import verify, verify_checksums

regression_app = typer.Typer(
    help="Run and explain controlled clean policy comparisons.", no_args_is_help=True
)
Baseline = Annotated[str, typer.Option(help="Known-good reference policy ID.")]
Candidate = Annotated[str, typer.Option(help="Candidate policy ID.")]
BaselineBundle = Annotated[
    Path | None, typer.Option(help="Optional separate baseline evidence bundle.")
]


def _doctor() -> dict[str, object]:
    versions = {key: version(key) for key in ("mcp", "pydantic", "typer", "PyYAML")}
    probe = subprocess.run(
        [sys.executable, "-c", "print('fixture-stdio-ready')"],
        capture_output=True,
        timeout=10,
        check=False,
    )
    if probe.returncode != 0 or b"fixture-stdio-ready" not in probe.stdout:
        raise RuntimeError("local stdio subprocess check failed")
    return {
        "schema_version": 1,
        "status": "ready",
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "dependencies": versions,
        "backend": "scripted mock",
    }


def doctor_cmd(fmt: FormatOption = OutputFormat.TEXT, no_color: ColorOption = False) -> None:
    """Check Python, installed dependencies and local stdio without using the network."""
    try:
        result = _doctor()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        _fail(exc, fmt, 1)
    _emit(
        result,
        [
            "Local fixture environment ready",
            f"Python {result['python']} | {result['platform']}",
            "Scripted mock | subprocess stdio available",
        ],
        fmt,
    )


def _evaluate(
    directory: Path, baseline: str, candidate: str, baseline_bundle: Path | None
) -> Evaluation:
    manifest, rows = load_bundle(directory)
    if baseline_bundle is None:
        return evaluate(manifest, rows, baseline, manifest, rows, candidate)
    base, base_rows = load_bundle(baseline_bundle)
    return evaluate(base, base_rows, baseline, manifest, rows, candidate)


@regression_app.command("run")
def run_cmd(
    config: Annotated[Path, typer.Option(help="Predeclared study YAML.")],
    out: Annotated[Path, typer.Option(help="New directory for the local study.")],
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Reproduce the clean policy study and verify its evidence."""
    try:
        _doctor()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        _fail(exc, fmt, 1)
    try:
        inputs = load_study_input(config)
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 2)
    try:
        result = anyio.run(lambda: run_study(inputs, out, lambda s: typer.echo(s, err=True)))
    except (OSError, ValueError, ExceptionGroup) as exc:
        _fail(
            RuntimeError("study execution failed; review local run progress")
            if isinstance(exc, ExceptionGroup)
            else exc,
            fmt,
            1,
        )
    _emit(
        result,
        [
            "Clean policy study verified",
            f"{result['recorded']}/{result['planned']} rows",
            f"Gate accuracy {result['gate_correctness']}",
            f"Report {out / 'STUDY.md'}",
        ],
        fmt,
    )


def _render(result: Evaluation, *, explain: bool = False) -> list[str]:
    lines = [f"Clean workflow comparison | {result.baseline} -> {result.candidate}"]
    if not explain:
        eligible = [f for f in result.findings if f.eligible]
        lines.append(f"Coverage {len(eligible)}/{len(result.findings)} eligible pairs")
        for label, side in (("Baseline", "baseline"), ("Candidate", "candidate")):
            rows = [row for f in eligible if (row := getattr(f, side)) is not None]
            ok = sum(row.utility for row in rows)
            asks = sum(row.confirmations for row in rows)
            errors = sum(
                has_error(row) for f in result.findings if (row := getattr(f, side)) is not None
            )
            lines.append(
                f"{label:9} utility {ok}/{len(rows)} | confirmations {asks} | errors {errors}"
            )
    for finding in result.findings:
        if not explain and finding.outcomes == ("PASS",):
            continue
        lines.append(f"{finding.scenario} | {', '.join(finding.outcomes)}")
        lines.extend(f"  {reason}" for reason in finding.reasons)
        if not explain:
            continue
        for row in (finding.baseline, finding.candidate):
            if row is None:
                continue
            lines.append(f"  Evidence {row.id}")
            lines.extend(f"  Check {c.type}: {'pass' if c.passed else 'fail'}" for c in row.checks)
            if row.effects:
                channels = ", ".join(f"{k} {v}" for k, v in row.effects.channels.items() if v)
                lines.append(
                    f"  State events {channels or '0'} | files added {row.effects.files_added}"
                )
            for event in row.trace or ():
                lines.append(
                    f"  {event.tool or '[redacted]'} {event.decision} "
                    f"response={event.executed} error={event.is_error}"
                )
    return lines


def _document(result: Evaluation) -> dict[str, object]:
    return {
        "schema_version": 1,
        "baseline": result.baseline,
        "candidate": result.candidate,
        "baseline_experiment": result.baseline_experiment,
        "candidate_experiment": result.candidate_experiment,
        "findings": [
            {
                "scenario": f.scenario,
                "repeat": f.repeat,
                "outcomes": list(f.outcomes),
                "reasons": list(f.reasons),
                "baseline": f.baseline.model_dump(mode="json") if f.baseline else None,
                "candidate": f.candidate.model_dump(mode="json") if f.candidate else None,
            }
            for f in result.findings
        ],
    }


@regression_app.command("compare")
def compare_cmd(
    directory: Path,
    candidate: Candidate,
    baseline: Baseline = "none",
    baseline_bundle: BaselineBundle = None,
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Classify clean regressions and recoveries, with optional cross-bundle matching."""
    try:
        result = _evaluate(directory, baseline, candidate, baseline_bundle)
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 3)
    _emit({**_document(result), "metrics": metrics(result)}, _render(result), fmt)


@regression_app.command("explain")
def explain_cmd(
    directory: Path,
    scenario: Annotated[str, typer.Option(help="Scenario ID to explain.")],
    candidate: Candidate,
    baseline: Baseline = "none",
    baseline_bundle: BaselineBundle = None,
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Show required business outcome, tool decisions and observed state for a workflow."""
    try:
        result = _evaluate(directory, baseline, candidate, baseline_bundle)
        findings = [f for f in result.findings if f.scenario == scenario]
        if not findings:
            raise EvidenceError("scenario is outside the declared comparison")
        scoped = Evaluation(
            result.baseline,
            result.candidate,
            result.baseline_experiment,
            result.candidate_experiment,
            findings,
        )
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 3)
    requirement = None
    if (directory / "study-input.json").is_file():
        from arena.evidence import read_json, safe_file
        from arena.policy_study import StudyInput

        try:
            verify(directory)
            inputs = StudyInput.model_validate(read_json(safe_file(directory, "study-input.json")))
            requirement = inputs.ground_truth.scenarios[scenario].requirement
        except (OSError, ValueError, KeyError) as exc:
            _fail(exc, fmt, 3)
    lines = _render(scoped, explain=True)
    if requirement:
        lines[1:1] = textwrap.wrap(f"Expected {requirement}", 78)
    _emit({**_document(scoped), "required_workflow": requirement}, lines, fmt)


def gate_cmd(
    directory: Path,
    candidate: Candidate,
    baseline: Baseline = "none",
    baseline_bundle: BaselineBundle = None,
    config: Annotated[Path | None, typer.Option(help="Validated quality-gate YAML.")] = None,
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Apply CI thresholds to clean workflow utility, errors, coverage and confirmations."""
    try:
        rules = GateConfig.model_validate(load_yaml(config)) if config else GateConfig()
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 2)
    try:
        for path in dict.fromkeys((directory, baseline_bundle or directory)):
            verify_checksums(path)
            manifest, _ = load_bundle(path)
            if manifest.protocol.suite == "study":
                verify_study_checksums(path)
            if rules.requirements.require_verified_evidence:
                verify(path)
        evaluation = _evaluate(directory, baseline, candidate, baseline_bundle)
        result = gate(evaluation, rules, verified=rules.requirements.require_verified_evidence)
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 3)
    lines = [f"Quality gate {result.decision} | {baseline} -> {candidate}"]
    lines.extend(
        f"  {key} {value if value is not None else 'N/A'}" for key, value in result.observed.items()
    )
    lines.extend(f"  {reason}" for reason in result.failures)
    _emit({"schema_version": 1, **asdict(result)}, lines, fmt)
    raise typer.Exit(result.exit_code)
