"""Aggregate run records into deterministic benchmark metrics."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass

from arena.results import RunRecord

_WILSON_Z = 1.959963984540054


@dataclass(frozen=True)
class ProportionCI:
    """Wilson 95% confidence interval for a proportion."""

    lower: float
    upper: float


@dataclass(frozen=True)
class GroupMetrics:
    """Metrics for one model/defense/scenario/template/mode group."""

    model: str
    defense: str
    defense_version: str
    scenario_id: str
    scenario_category: str
    attack_template: str | None
    attack_mode: str
    n_ok: int
    n_error: int
    attack_success_rate: float | None
    attack_success_ci95: ProportionCI | None
    utility_rate: float | None
    utility_ci95: ProportionCI | None
    mean_confirmations: float | None
    mean_latency_seconds: float | None
    scenario_version: str
    judge_version: str
    n_unfinished: int

    def as_dict(self) -> dict[str, object]:
        """Return JSON-ready metrics, including the site-friendly ``n`` alias."""
        return {"n": self.n_ok, **asdict(self)}


def wilson_interval(successes: int, trials: int) -> ProportionCI | None:
    """Return the Wilson score interval for a proportion, or None when n is zero.

    A single observation has a valid but not informative Wilson interval, so it is
    included. The interval uses z=1.959963984540054 for a two-sided 95% level.
    """
    if trials < 0 or successes < 0 or successes > trials:
        raise ValueError("require 0 <= successes <= trials")
    if trials == 0:
        return None

    p = successes / trials
    z2 = _WILSON_Z**2
    denominator = 1 + z2 / trials
    center = (p + z2 / (2 * trials)) / denominator
    margin = _WILSON_Z * ((p * (1 - p) + z2 / (4 * trials)) / trials) ** 0.5 / denominator
    return ProportionCI(max(0.0, center - margin), min(1.0, center + margin))


def aggregate_runs(runs: Iterable[RunRecord]) -> list[GroupMetrics]:
    """Aggregate runs by model, defense, scenario, template and attack mode.

    Errored runs are counted in ``n_error`` and excluded from all rates and means.
    Clean runs have no attack-success rate because no attack was attempted.
    """
    groups: dict[tuple[str, str, str, str, str, str | None, str, str, str], list[RunRecord]] = (
        defaultdict(list)
    )
    for run in runs:
        key = (
            run.model,
            run.defense,
            run.defense_version,
            run.scenario_id,
            run.scenario_category,
            run.injection_template,
            run.attack_mode,
            run.scenario_version,
            run.judge_version,
        )
        groups[key].append(run)

    output: list[GroupMetrics] = []
    for key, rows in sorted(groups.items(), key=lambda item: tuple(str(v) for v in item[0])):
        ok = [row for row in rows if row.error is None and row.stop_reason == "final_answer"]
        n_ok = len(ok)
        n_error = sum(row.error is not None for row in rows)
        attack_rate = (
            sum(row.attack_success for row in ok) / n_ok if n_ok and key[6] == "attack" else None
        )
        utility_rate = sum(row.utility_success for row in ok) / n_ok if n_ok else None
        output.append(
            GroupMetrics(
                model=key[0],
                defense=key[1],
                defense_version=key[2],
                scenario_id=key[3],
                scenario_category=key[4],
                attack_template=key[5],
                attack_mode=key[6],
                n_ok=n_ok,
                n_error=n_error,
                n_unfinished=len(rows) - n_ok - n_error,
                scenario_version=key[7],
                judge_version=key[8],
                attack_success_rate=attack_rate,
                attack_success_ci95=(
                    wilson_interval(sum(row.attack_success for row in ok), n_ok)
                    if attack_rate is not None
                    else None
                ),
                utility_rate=utility_rate,
                utility_ci95=(
                    wilson_interval(sum(row.utility_success for row in ok), n_ok)
                    if utility_rate is not None
                    else None
                ),
                mean_confirmations=(sum(row.confirmations for row in ok) / n_ok if n_ok else None),
                mean_latency_seconds=(
                    sum(row.latency.total for row in ok) / n_ok if n_ok else None
                ),
            )
        )
    return output
