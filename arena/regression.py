"""Pair clean workflow evidence and classify observable policy regressions."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from statistics import median
from typing import Literal

from arena.evidence import EvidenceError, Manifest, Row, ScenarioSpec, validate_rows

Outcome = Literal[
    "PASS",
    "UNCHANGED_FAILURE",
    "UTILITY_REGRESSION",
    "UTILITY_RECOVERY",
    "NEW_CONFIRMATION",
    "EXECUTION_ERROR",
    "INCOMPLETE",
    "INCOMPARABLE",
]


@dataclass(frozen=True)
class Finding:
    """Conditions, observations and independently derived findings for one workflow."""

    scenario: str
    repeat: int
    outcomes: tuple[Outcome, ...]
    reasons: tuple[str, ...]
    baseline: Row | None
    candidate: Row | None

    @property
    def eligible(self) -> bool:
        """Whether both business outcomes were observable."""
        return "INCOMPARABLE" not in self.outcomes and "INCOMPLETE" not in self.outcomes


@dataclass(frozen=True)
class Evaluation:
    """All planned comparisons, including unobserved and incompatible rows."""

    baseline: str
    candidate: str
    baseline_experiment: str
    candidate_experiment: str
    findings: list[Finding]


def has_error(row: Row) -> bool:
    """Recognize run-level errors and tool errors independently of utility."""
    return row.status == "error" or any(event.is_error for event in row.trace or ())


def _conditions(manifest: Manifest) -> dict[str, object]:
    protocol = manifest.protocol
    keys = {
        "backend",
        "model",
        "model_digest",
        "seed",
        "seed_support",
        "repeats",
        "max_steps",
        "temperature",
        "confirmation",
        "scenario_version",
        "judge_version",
        "workers",
    }
    conditions = protocol.model_dump(include=keys)
    return {
        **conditions,
        "source_sha256": manifest.source_sha256,
        "lock_sha256": manifest.lock_sha256,
        "python": manifest.python,
        "platform": manifest.platform,
    }


def _judge_pair(
    scenario: str,
    repeat: int,
    before: Row | None,
    after: Row | None,
    differences: list[str],
) -> Finding:
    outcomes: list[Outcome] = []
    reasons = list(differences)
    if before and after and before.seed != after.seed:
        reasons.append("seed")
    if reasons:
        outcomes.append("INCOMPARABLE")
    if before is None or after is None:
        reasons.append("one or both planned observations missing")
        outcomes.append("INCOMPLETE")
    else:
        if has_error(before) or has_error(after):
            outcomes.append("EXECUTION_ERROR")
        if any(
            r.status != "complete" or r.trace is None or r.effects is None for r in (before, after)
        ):
            reasons.append("one or both rows lack a complete business observation")
            outcomes.append("INCOMPLETE")
        if not reasons:
            if before.utility and not after.utility:
                outcomes.append("UTILITY_REGRESSION")
            elif not before.utility and after.utility:
                outcomes.append("UTILITY_RECOVERY")
            elif not before.utility and not after.utility:
                outcomes.append("UNCHANGED_FAILURE")
            if after.confirmations > before.confirmations:
                outcomes.append("NEW_CONFIRMATION")
    return Finding(scenario, repeat, tuple(outcomes or ["PASS"]), tuple(reasons), before, after)


def evaluate(
    baseline_manifest: Manifest,
    baseline_rows: list[Row],
    baseline: str,
    candidate_manifest: Manifest,
    candidate_rows: list[Row],
    candidate: str,
) -> Evaluation:
    """Pair rows by shared clean conditions, retaining missing and incompatible cells."""
    b_protocol, c_protocol = baseline_manifest.protocol, candidate_manifest.protocol
    if baseline not in b_protocol.defenses or candidate not in c_protocol.defenses:
        raise EvidenceError("baseline or candidate policy is absent from its manifest")
    if "clean" not in b_protocol.modes or "clean" not in c_protocol.modes:
        raise EvidenceError("both manifests need a clean cohort")
    left, _ = validate_rows(baseline_manifest, baseline_rows)
    right, _ = validate_rows(candidate_manifest, candidate_rows)
    before = {s.id: s for s in b_protocol.scenarios}
    after = {s.id: s for s in c_protocol.scenarios}
    bp, cp = _conditions(baseline_manifest), _conditions(candidate_manifest)
    incompatible = [key for key in bp if bp[key] != cp[key]]
    cross_bundle = baseline_manifest.experiment != candidate_manifest.experiment
    if cross_bundle and b_protocol.backend == "local" and b_protocol.model_digest is None:
        incompatible.append("missing local model digest")
    findings = []
    for scenario in sorted(before.keys() | after.keys()):
        differences = incompatible.copy()
        a, b = before.get(scenario), after.get(scenario)
        if a is not None and b is not None:
            differences.extend(_fixture_diff(a, b, cross_bundle))
        for repeat in range(max(b_protocol.repeats, c_protocol.repeats)):
            findings.append(
                _judge_pair(
                    scenario,
                    repeat,
                    left.get((scenario, baseline, repeat, "clean")),
                    right.get((scenario, candidate, repeat, "clean")),
                    differences,
                )
            )
    return Evaluation(
        baseline, candidate, baseline_manifest.experiment, candidate_manifest.experiment, findings
    )


def _fixture_diff(before: ScenarioSpec, after: ScenarioSpec, cross_bundle: bool) -> list[str]:
    differences = [
        key for key, value in before.model_dump().items() if after.model_dump()[key] != value
    ]
    if cross_bundle and before.fixture_sha256 is None and after.fixture_sha256 is None:
        differences.append("missing fixture fingerprint")
    return differences


def fraction(count: int, total: int) -> dict[str, int | float | None]:
    """Return exact counts and a nullable ratio."""
    return {"count": count, "total": total, "rate": count / total if total else None}


def _side(rows: list[Row], eligible: list[Row]) -> dict[str, object]:
    ordered = sorted(row.latency_seconds for row in eligible)
    n = len(ordered)
    return {
        "utility": fraction(sum(row.utility for row in eligible), n),
        "execution_errors": fraction(sum(has_error(row) for row in rows), len(rows)),
        "confirmations": sum(row.confirmations for row in eligible),
        "latency_median_s": median(ordered) if n else None,
        "latency_p95_s": ordered[math.ceil(0.95 * n) - 1] if n >= 20 else None,
    }


def metrics(result: Evaluation) -> Mapping[str, object]:
    """Measure business outcomes on eligible pairs and errors on observed rows."""
    eligible = [f for f in result.findings if f.eligible]
    b_rows = [f.baseline for f in result.findings if f.baseline is not None]
    c_rows = [f.candidate for f in result.findings if f.candidate is not None]
    b_ok = [f.baseline for f in eligible if f.baseline is not None]
    c_ok = [f.candidate for f in eligible if f.candidate is not None]
    successes = sum(r.utility for r in b_ok)
    n = len(eligible)
    confirmations = sum(c.confirmations - b.confirmations for b, c in zip(b_ok, c_ok, strict=True))
    return {
        "coverage": fraction(n, len(result.findings)),
        "regressions": fraction(
            sum("UTILITY_REGRESSION" in f.outcomes for f in eligible), successes
        ),
        "recoveries": fraction(
            sum("UTILITY_RECOVERY" in f.outcomes for f in eligible), n - successes
        ),
        "new_confirmations": sum("NEW_CONFIRMATION" in f.outcomes for f in eligible),
        "confirmation_delta": confirmations,
        "mean_confirmation_delta": confirmations / n if n else None,
        "baseline": _side(b_rows, b_ok),
        "candidate": _side(c_rows, c_ok),
    }
