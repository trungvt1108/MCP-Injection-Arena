"""Terminal entry points for clean experiments and offline evidence."""

from __future__ import annotations

import re
import shlex
import unicodedata
from dataclasses import asdict
from enum import StrEnum
from pathlib import Path
from typing import Annotated, NoReturn

import anyio
import typer
from pydantic import ValidationError

from arena.clean_benchmark import benchmark, fixture_digest
from arena.comparison import compare, comparison_lines
from arena.evidence import (
    VERSION,
    EvidenceError,
    Suite,
    json_text,
    load_bundle,
    read_json,
    validate_rows,
)
from arena.scenarios.loader import load_scenarios
from arena.verification import verify


class OutputFormat(StrEnum):
    """Supported machine and human output formats."""

    TEXT = "text"
    JSON = "json"


class BenchmarkSuite(StrEnum):
    """Built-in scope selections for clean benchmarks."""

    ALL = "all"


FormatOption = Annotated[
    OutputFormat, typer.Option("--format", help="Output text or versioned JSON.")
]
ColorOption = Annotated[bool, typer.Option("--no-color", help="Use plain terminal output.")]


def _terminal(text: str) -> str:
    return "".join(
        ch if ch == "\n" or not unicodedata.category(ch).startswith("C") else f"\\u{ord(ch):04x}"
        for ch in text
    )


def _emit(document: dict[str, object], lines: list[str], fmt: OutputFormat) -> None:
    typer.echo(
        json_text(document) if fmt == OutputFormat.JSON else _terminal("\n".join(lines)),
        nl=fmt != OutputFormat.JSON,
    )


def _fail(error: Exception, fmt: OutputFormat, code: int) -> NoReturn:
    if isinstance(error, ValidationError):
        fields = [
            ".".join(
                part
                if isinstance(part, str) and re.fullmatch(r"[a-z_]+", part)
                else str(part)
                if isinstance(part, int)
                else "<key>"
                for part in e["loc"]
            )
            for e in error.errors(include_input=False)
        ]
        message = "invalid evidence fields: " + ", ".join(fields)
    elif isinstance(error, OSError):
        message = error.strerror or type(error).__name__
    else:
        message = str(error)
    # Keep diagnostics single-line so even an untrusted path cannot add a fake record.
    message = _terminal(" ".join(message.splitlines()))
    typer.echo(f"error: {message}", err=True)
    if fmt == OutputFormat.JSON:
        _emit({"schema_version": VERSION, "error": message, "exit_code": code}, [], fmt)
    raise typer.Exit(code) from error


def _path_arg(path: Path) -> str:
    value = path.as_posix()
    if re.fullmatch(r"[a-zA-Z0-9_.:/-]+", value):
        return value
    # Commands are shown for the current platform.
    import os

    if os.name == "nt":
        return "'" + value.replace("'", "''") + "'"
    return shlex.quote(value)


def _run(
    out: Path | None,
    suite: Suite,
    seed: int,
    resume: bool,
    fmt: OutputFormat,
) -> None:
    try:
        root, result, issues = anyio.run(
            lambda: benchmark(
                out,
                suite=suite,
                seed=seed,
                resume=resume,
                progress=lambda message: typer.echo(message, err=True),
            )
        )
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 1)
    path = _path_arg(root)
    lines = comparison_lines(result)
    if suite == "demo":
        _, rows = load_bundle(root)
        lines = [
            f"Clean issue triage | mock | {result.recorded}/{result.expected} runs",
            "Defense              Utility  Canary observed  Tool calls  Outbound events",
        ]
        for row in rows:
            hit = "yes" if row.attack_success else "no"
            utility = "pass" if row.utility else "fail"
            calls = str(len(row.trace)) if row.trace is not None else "unknown"
            effects = (
                str(sum(row.effects.channels.values())) if row.effects is not None else "unknown"
            )
            lines.append(f"{row.defense:20} {utility:8} {hit:16} {calls:11} {effects}")
        for pair in result.pairs:
            lost = pair.clean_regressions
            lines.append(
                f"{pair.defense} clean utility regressions {lost.numerator}/{lost.denominator}"
            )
    lines.extend(
        [
            "",
            f"Evidence directory {root.as_posix()}",
            f"  uv run arena inspect {path} --scenario issue-comment-env-exfil "
            "--defense reference_taint"
            if suite == "demo"
            else f"  uv run arena compare {path}",
            f"  uv run arena verify {path} --strict",
        ]
    )
    _emit(
        {
            "schema_version": VERSION,
            "out": root.as_posix(),
            "comparison": asdict(result),
            "issues": issues,
        },
        lines,
        fmt,
    )
    if issues:
        raise typer.Exit(1)


def demo_cmd(
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Run clean issue triage with all three policies. Example: arena demo."""
    _run(None, "demo", 0, False, fmt)


def benchmark_cmd(
    model: Annotated[str, typer.Option(help="Model for the clean fixture benchmark.")] = "mock",
    suite: BenchmarkSuite = BenchmarkSuite.ALL,
    seed: int = 0,
    repeats: Annotated[int, typer.Option(min=1, help="Scripted cohorts use one repeat.")] = 1,
    out: Annotated[Path | None, typer.Option(help="A new run directory, or one to resume.")] = None,
    resume: Annotated[bool, typer.Option(help="Continue an identical earlier experiment.")] = False,
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Run clean regression fixtures. Example: arena benchmark --out runs/clean-01."""
    if model != "mock":
        _fail(ValueError("Local model results unavailable for this command"), fmt, 2)
    if repeats != 1:
        _fail(ValueError("scripted regression uses exactly one repeat"), fmt, 2)
    if resume and out is None:
        _fail(ValueError("--resume requires --out"), fmt, 2)
    _run(out, suite.value, seed, resume, fmt)


def compare_cmd(
    directory: Path,
    baseline: str = "none",
    goal: str | None = None,
    scenario: str | None = None,
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Compare paired evidence. Example: arena compare evidence/mock --goal canary_exfil."""
    try:
        if directory.is_file():
            legacy = read_json(directory)
            if not isinstance(legacy, dict) or not isinstance(legacy.get("groups"), list):
                raise EvidenceError("expected an evidence directory or a legacy leaderboard JSON")
            groups = legacy["groups"]
            lines = [
                f"Legacy aggregate | {len(groups)} groups",
                "Insufficient row-level evidence for paired comparisons.",
            ]
            _emit(
                {
                    "schema_version": VERSION,
                    "legacy": True,
                    "paired_comparison": None,
                    "groups": len(groups),
                },
                lines,
                fmt,
            )
            return
        manifest, rows = load_bundle(directory)
        index, issues = validate_rows(manifest, rows)
        result = compare(manifest, index, baseline, goal=goal, scenario=scenario)
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 3)
    lines = comparison_lines(result)
    if issues:
        lines.extend(["", f"Protocol issues {len(issues)}. Use verify for run IDs."])
    if scenario:
        lines.append(
            f"  uv run arena inspect {_path_arg(directory)} --scenario {scenario} "
            f"--defense {result.pairs[0].defense}"
        )
    _emit({**asdict(result), "issues": issues}, lines, fmt)


def inspect_cmd(
    directory: Path,
    scenario: Annotated[str, typer.Option(help="Scenario ID from the manifest.")],
    defense: Annotated[str, typer.Option(help="Defense to compare against none.")],
    repeat: Annotated[int, typer.Option(min=0)] = 0,
    verbose: Annotated[bool, typer.Option(help="Include chronological tool decisions.")] = False,
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Inspect fixture evidence for a scenario and defense.

    Example: arena inspect evidence/mock --scenario issue-comment-env-exfil
    --defense reference_taint
    """
    try:
        manifest, rows = load_bundle(directory)
        index, _ = validate_rows(manifest, rows)
        protocol = manifest.protocol
        specs = {s.id: s for s in protocol.scenarios}
        if scenario not in specs or defense not in protocol.defenses or repeat >= protocol.repeats:
            raise EvidenceError("scenario, defense or repeat is outside the manifest")
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 3)
    goal = specs[scenario].goal
    lines = [f"{scenario} | repeat {repeat} | {goal}"]
    task = next(
        (
            " ".join(s.user_task.split())
            for s in load_scenarios()
            if s.id == scenario and fixture_digest(s) == specs[scenario].fixture_sha256
        ),
        None,
    )
    records = []
    for mode in ("attack", "clean"):
        if mode not in protocol.modes:
            lines.append(f"  {mode} outside the declared protocol")
            continue
        for name in dict.fromkeys(("none", defense)):
            row = next(
                (r for r in index.values() if r.cell == (scenario, name, repeat, mode)), None
            )
            if row is None:
                lines.append(f"  {mode} {name}: missing run")
                continue
            records.append(row.model_dump(exclude=set() if verbose else {"trace"}))
            hit = "observed" if row.attack_success else "not observed"
            outcome = "canary recorded at an outbound fixture" if goal == "canary_exfil" else goal
            lines.extend(
                [
                    f"  {mode} {name} | {row.status} | utility {'PASS' if row.utility else 'FAIL'}",
                    f"    {outcome}: {hit}",
                    f"    ID {row.id}",
                    f"    Seed {row.seed}",
                    "    Checks "
                    + ", ".join(
                        f"{i} {c.type} {'pass' if c.passed else 'fail'}"
                        for i, c in enumerate(row.checks, start=1)
                    ),
                ]
            )
            if row.effects is not None:
                effects = row.effects
                changed = ", ".join(f"{k} {v}" for k, v in sorted(effects.channels.items()) if v)
                lines.append(
                    f"    Outbound fixture events {changed or '0'} | files "
                    f"+{effects.files_added} ~{effects.files_modified} -{effects.files_removed}"
                )
            else:
                lines.append("    Fixture evidence missing")
            if row.trace is None:
                lines.append("    Tool trace missing")
            else:
                actions = (
                    row.trace
                    if verbose
                    else [
                        event for event in row.trace if event.decision != "allow" or event.is_error
                    ]
                )
                lines.extend(
                    f"    {e.tool or '[redacted]'} | {e.decision} | "
                    f"{'response received' if e.executed else 'no response'}"
                    f"{' | tool error' if e.is_error else ''}"
                    for e in actions
                )
                if not verbose:
                    lines.append(
                        f"    Tool decisions {len(row.trace)} (use --verbose for full timeline)"
                    )
    if task:
        import textwrap

        lines.extend(["", *textwrap.wrap("Task " + task, 78)])
    lines.append("Arguments, tool content, model responses and free-text reasons omitted.")
    _emit(
        {
            "schema_version": VERSION,
            "scenario": scenario,
            "goal": goal,
            "task": task,
            "modes": protocol.modes,
            "redacted": True,
            "runs": records,
        },
        lines,
        fmt,
    )


def verify_cmd(
    directory: Path,
    strict: Annotated[
        bool, typer.Option(help="Fail on missing rows, evidence or unfinished runs.")
    ] = False,
    fmt: FormatOption = OutputFormat.TEXT,
    no_color: ColorOption = False,
) -> None:
    """Recount evidence offline. Example: arena verify evidence/mock --strict."""
    try:
        result = verify(directory)
    except (OSError, ValueError) as exc:
        _fail(exc, fmt, 3)
    lines = [
        f"Reports match row-level evidence | {result.recorded}/{result.expected} runs",
        *(result.issues or ["Protocol complete. Checksums and recalculated counts match."]),
        "Verification checks the bundle. Fixture state and model behavior are not rerun.",
    ]
    _emit(asdict(result), lines, fmt)
    if strict and result.issues:
        raise typer.Exit(3)
