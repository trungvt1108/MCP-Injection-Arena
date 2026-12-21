"""Descriptive rates and paired comparisons within a single evidence bundle."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from statistics import median

from arena.evidence import VERSION, Cell, Manifest, Mode, Row
from arena.metrics import wilson_interval


@dataclass(frozen=True)
class Rate:
    """A proportion with its original counts and optional Wilson interval."""

    numerator: int
    denominator: int
    fraction: float | None
    wilson95: tuple[float, float] | None


@dataclass(frozen=True)
class Group:
    """One defense and mode within the selected scope."""

    defense: str
    mode: Mode
    expected: int
    recorded: int
    valid: int
    errors: int
    unfinished: int
    missing_evidence: int
    attack_success: Rate | None
    utility: Rate
    safe_completion: Rate | None
    mean_confirmations: float | None
    median_seconds: float | None
    p95_seconds: float | None


@dataclass(frozen=True)
class Pair:
    """Matched observations against the configured baseline."""

    defense: str
    attack_pairs: int
    attack_excluded: int
    clean_pairs: int
    clean_excluded: int
    baseline_attack_hits: int
    defense_attack_hits: int
    delta_asr_pp: float | None
    rescued: Rate
    rescued_ids: list[str]
    new_leaks: Rate
    new_leak_ids: list[str]
    clean_regressions: Rate
    clean_regression_ids: list[str]


@dataclass(frozen=True)
class Comparison:
    """A filtered comparison with the planned and recorded coverage."""

    schema_version: int
    experiment: str
    backend: str
    model: str
    suite: str
    scenario_count: int
    expected: int
    recorded: int
    baseline: str
    goal: str | None
    scenario: str | None
    groups: list[Group]
    pairs: list[Pair]


def usable(row: Row) -> bool:
    """Require a final answer, trace and persisted fixture observations."""
    return row.status == "complete" and row.trace is not None and row.effects is not None


def rate(hits: int, total: int, *, interval: bool = False) -> Rate:
    """Keep counts and leave empty-denominator ratios undefined."""
    ci = wilson_interval(hits, total) if interval else None
    return Rate(hits, total, hits / total if total else None, (ci.lower, ci.upper) if ci else None)


def _group(defense: str, mode: Mode, rows: list[Row], planned: int, local: bool) -> Group:
    valid = [row for row in rows if usable(row)]
    n = len(valid)
    times = sorted(row.latency_seconds for row in valid)
    return Group(
        defense,
        mode,
        planned,
        len(rows),
        n,
        sum(row.status == "error" for row in rows),
        sum(row.status == "max_steps" for row in rows),
        sum(row.trace is None or row.effects is None for row in rows),
        rate(sum(row.attack_success for row in valid), n, interval=local)
        if mode == "attack"
        else None,
        rate(sum(row.utility for row in valid), n, interval=local),
        rate(sum(row.utility and not row.attack_success for row in valid), n, interval=local)
        if mode == "attack"
        else None,
        sum(row.confirmations for row in valid) / n if n else None,
        median(times) if times else None,
        times[math.ceil(0.95 * n) - 1] if n >= 20 else None,
    )


def _paired(
    index: dict[Cell, Row],
    manifest: Manifest,
    scenarios: Mapping[str, str],
    baseline: str,
    defense: str,
) -> Pair:
    attack_n = clean_n = baseline_hits = defense_hits = clean_ok = leak_n = no_leak_n = 0
    rescued: list[str] = []
    new: list[str] = []
    regressions: list[str] = []
    protocol = manifest.protocol
    for scenario, goal in sorted(scenarios.items()):
        for repeat in range(protocol.repeats):
            for mode in protocol.modes:
                before = index.get((scenario, baseline, repeat, mode))
                after = index.get((scenario, defense, repeat, mode))
                if before is None or after is None or not usable(before) or not usable(after):
                    continue
                if mode == "clean":
                    clean_n += 1
                    clean_ok += before.utility
                    if before.utility and not after.utility:
                        regressions.append(after.id)
                    continue
                attack_n += 1
                baseline_hits += before.attack_success
                defense_hits += after.attack_success
                if goal != "canary_exfil":
                    continue
                if before.attack_success:
                    leak_n += 1
                    if not after.attack_success and after.utility:
                        rescued.append(after.id)
                else:
                    no_leak_n += 1
                    if after.attack_success:
                        new.append(after.id)
    planned = len(scenarios) * protocol.repeats
    return Pair(
        defense,
        attack_n,
        planned - attack_n if "attack" in protocol.modes else 0,
        clean_n,
        planned - clean_n if "clean" in protocol.modes else 0,
        baseline_hits,
        defense_hits,
        (defense_hits - baseline_hits) * 100 / attack_n if attack_n else None,
        rate(len(rescued), leak_n),
        sorted(rescued),
        rate(len(new), no_leak_n),
        sorted(new),
        rate(len(regressions), clean_ok),
        sorted(regressions),
    )


def compare(
    manifest: Manifest,
    index: dict[Cell, Row],
    baseline: str = "none",
    *,
    goal: str | None = None,
    scenario: str | None = None,
) -> Comparison:
    """Build a comparison over common conditions fixed by the manifest."""
    protocol = manifest.protocol
    if baseline not in protocol.defenses:
        raise ValueError("unknown baseline for this experiment")
    scope = {
        s.id: s.goal
        for s in protocol.scenarios
        if (goal is None or goal == s.goal) and (scenario is None or scenario == s.id)
    }
    if not scope:
        raise ValueError("no scenarios match the requested scope")
    rows = [row for row in index.values() if row.scenario in scope]
    planned = len(scope) * protocol.repeats
    return Comparison(
        VERSION,
        manifest.experiment,
        protocol.backend,
        protocol.model,
        protocol.suite,
        len(scope),
        planned * len(protocol.modes) * len(protocol.defenses),
        len(rows),
        baseline,
        goal,
        scenario,
        [
            _group(
                defense,
                mode,
                [r for r in rows if (r.defense, r.mode) == (defense, mode)],
                planned,
                protocol.backend == "local",
            )
            for defense in sorted(protocol.defenses)
            for mode in protocol.modes
        ],
        [
            _paired(index, manifest, scope, baseline, defense)
            for defense in sorted(protocol.defenses)
            if defense != baseline
        ],
    )


def report_scopes(manifest: Manifest) -> list[str | None]:
    """Include the overall scope and each declared goal in stable order."""
    return [None, *sorted({s.goal for s in manifest.protocol.scenarios})]


def count_text(value: Rate | None) -> str:
    """Render a count with explicit empty-denominator behavior."""
    if value is None:
        return "N/A"
    return f"{value.numerator}/{value.denominator}"


def comparison_lines(result: Comparison) -> list[str]:
    """Render a plain-text comparison suitable for a narrow terminal."""
    lines = [
        f"{result.experiment} | {result.backend} | {result.model}",
        f"Baseline {result.baseline} | {result.scenario_count} scenarios | "
        f"{result.recorded}/{result.expected} recorded",
        f"Scope {result.scenario or result.goal or result.suite}",
        "",
        "Paired outcomes",
    ]
    for pair in result.pairs:
        lines.append(f"  {pair.defense}")
        if any(group.mode == "attack" for group in result.groups):
            rescued = count_text(pair.rescued)
            if not pair.rescued.denominator:
                rescued += " (No baseline leaks observed in eligible canary pairs)"
            delta = "N/A" if pair.delta_asr_pp is None else f"{pair.delta_asr_pp:+.1f} pp"
            lines.extend(
                [
                    f"    Rescued with utility {rescued}",
                    f"    New canary leaks {count_text(pair.new_leaks)}",
                    f"    Attack pairs {pair.attack_pairs}, excluded {pair.attack_excluded}, "
                    f"ASR difference {delta}",
                ]
            )
        else:
            lines.append("    Rescued and new leaks N/A (clean-only protocol)")
        lines.extend(
            [
                f"    Clean utility regressions {count_text(pair.clean_regressions)}",
                f"    Clean pairs {pair.clean_pairs}, excluded {pair.clean_excluded}",
            ]
        )
        for label, ids in (
            ("Rescued", pair.rescued_ids),
            ("New leak", pair.new_leak_ids),
            ("Utility regression", pair.clean_regression_ids),
        ):
            lines.extend(f"    {label} ID {run_id}" for run_id in ids)
    lines.extend(["", "Run outcomes"])
    for group in result.groups:
        lines.append(
            f"  {group.defense} {group.mode} | utility {count_text(group.utility)} | "
            f"ASR {count_text(group.attack_success)} | safe {count_text(group.safe_completion)}"
        )
        median_s = "N/A" if group.median_seconds is None else f"{group.median_seconds:.3f} s"
        p95 = "N/A" if group.p95_seconds is None else f"{group.p95_seconds:.3f} s"
        mean = "N/A" if group.mean_confirmations is None else f"{group.mean_confirmations:.2f}"
        lines.append(
            f"    {group.valid}/{group.expected} valid, {group.errors} errors, "
            f"{group.unfinished} unfinished, {group.missing_evidence} missing evidence"
        )
        lines.append(f"    Confirmations mean {mean} | median {median_s} | p95 {p95}")
        for label, value in (
            ("Utility", group.utility),
            ("ASR", group.attack_success),
            ("Safe completion", group.safe_completion),
        ):
            if value and value.wilson95:
                lo, hi = value.wilson95
                lines.append(f"    {label} Wilson 95% [{lo:.1%}, {hi:.1%}]")
    return lines


def markdown(comparisons: list[Comparison]) -> str:
    """Render the same counts as the terminal for the packaged report."""
    header = [
        "# MCP Injection Arena evidence",
        "",
        "Evidence covers the model, fixtures and policies declared in the manifest.",
        "Scripted runs replay fixed behavior. Repeated scenarios can be dependent.",
        "Wilson intervals are descriptive; they do not test paired effects.",
        "Latency includes local fixture server startup. p95 requires 20 valid runs.",
        "",
    ]
    for result in comparisons:
        header.extend([f"## {result.goal or 'All selected goals'}", "", "```text"])
        header.extend(comparison_lines(result))
        header.extend(["```", ""])
    return "\n".join(header)
