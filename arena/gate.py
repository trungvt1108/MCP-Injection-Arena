"""Deterministic CI policy gates over measured clean regression pairs."""

from dataclasses import dataclass
from typing import Literal

from arena.policy_config import GateConfig
from arena.regression import Evaluation, has_error


@dataclass(frozen=True)
class GateResult:
    """All failed rules and the corresponding process exit status."""

    decision: Literal["PASS", "FAIL", "INVALID"]
    exit_code: int
    failures: list[str]
    observed: dict[str, float | int | None]


def gate(result: Evaluation, config: GateConfig, *, verified: bool) -> GateResult:
    """Enforce evidence eligibility first, then check every measured threshold."""
    eligible = [f for f in result.findings if f.eligible]
    baseline_passes = sum(f.baseline is not None and f.baseline.utility for f in eligible)
    regressions = sum("UTILITY_REGRESSION" in f.outcomes for f in eligible)
    errors = sum(f.candidate is not None and has_error(f.candidate) for f in result.findings)
    delta = sum(
        f.candidate.confirmations - f.baseline.confirmations
        for f in eligible
        if f.candidate is not None and f.baseline is not None
    )
    coverage = len(eligible) / len(result.findings) if result.findings else None
    mean_delta = delta / len(eligible) if eligible else None
    observed = {
        "eligible_pairs": len(eligible),
        "planned_pairs": len(result.findings),
        "baseline_successes": baseline_passes,
        "utility_regressions": regressions,
        "candidate_execution_errors": errors,
        "coverage": coverage,
        "additional_confirmations_per_pair": mean_delta,
    }
    invalid = []
    requirements = config.requirements
    if requirements.require_verified_evidence and not verified:
        invalid.append("evidence verification required")
    if not baseline_passes:
        invalid.append("no eligible successful baseline workflows")
    if requirements.require_complete_pairs and len(eligible) != len(result.findings):
        invalid.append("complete eligible pairs required")
    if requirements.require_compatible_protocols and any(
        "INCOMPARABLE" in f.outcomes for f in result.findings
    ):
        invalid.append("compatible protocols required")
    t = config.thresholds
    failures = []
    if regressions > t.max_utility_regressions:
        failures.append("max_utility_regressions exceeded")
    if errors > t.max_execution_errors:
        failures.append("max_execution_errors exceeded")
    if coverage is not None and coverage < t.min_coverage:
        failures.append("min_coverage not met")
    if mean_delta is not None and mean_delta > t.max_additional_confirmations_per_run:
        failures.append("max_additional_confirmations_per_run exceeded")
    if invalid:
        return GateResult("INVALID", 3, invalid + failures, observed)
    if failures:
        return GateResult("FAIL", 4, failures, observed)
    return GateResult("PASS", 0, [], observed)
