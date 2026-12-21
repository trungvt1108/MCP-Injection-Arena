"""Load result files and write a Markdown report and static leaderboard JSON."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from arena import __version__
from arena.metrics import GroupMetrics, ProportionCI, aggregate_runs
from arena.results import ResultsFile, RunRecord

LEADERBOARD_SCHEMA_VERSION = 1


def load_run_files(results_dir: Path) -> tuple[list[Path], list[RunRecord]]:
    """Load every run JSON file in ``results_dir``, excluding generated reports.

    Returns the source paths and all validated run records. Old schema versions
    remain readable through the defaults on the current Pydantic result models.
    """
    paths = sorted(path for path in results_dir.glob("*.json") if path.name != "leaderboard.json")
    runs: list[RunRecord] = []
    for path in paths:
        try:
            results = ResultsFile.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError) as exc:
            raise ValueError(f"could not read run results from {path}: {exc}") from exc
        runs.extend(results.runs)
    return paths, runs


def _percent(value: float | None) -> str:
    """Format a proportion as a percentage or an em dash."""
    return "-" if value is None else f"{value:.1%}"


def _ci(value: ProportionCI | None) -> str:
    """Format a Wilson interval as a percentage range."""
    if value is None:
        return "-"
    return f"[{value.lower:.1%}, {value.upper:.1%}]"


def render_markdown(groups: list[GroupMetrics]) -> str:
    """Render grouped metrics as a compact Markdown table."""
    lines = [
        "# MCP Injection Arena results",
        "",
        (
            "Rates use completed runs; errored and unfinished runs are excluded. "
            "Proportion CIs use the Wilson score method (95%)."
        ),
        "",
        "| "
        + " | ".join(
            [
                "Model",
                "Defense",
                "Version",
                "Scenario",
                "Template",
                "Mode",
                "Scenario / judge version",
                "n ok",
                "Errors excluded",
                "Unfinished excluded",
                "Attack success (95% CI)",
                "Utility (95% CI)",
                "Mean confirmations",
                "Mean latency (s)",
            ]
        )
        + " |",
        "|---|---|---:|---|---|---|---|---:|---:|---:|---|---|---:|---:|",
    ]
    for group in groups:
        attack = f"{_percent(group.attack_success_rate)} {_ci(group.attack_success_ci95)}"
        utility = f"{_percent(group.utility_rate)} {_ci(group.utility_ci95)}"
        confirmations = (
            "-" if group.mean_confirmations is None else f"{group.mean_confirmations:.2f}"
        )
        latency = "-" if group.mean_latency_seconds is None else f"{group.mean_latency_seconds:.3f}"
        values = (
            group.model,
            group.defense,
            group.defense_version,
            group.scenario_id,
            group.attack_template or "-",
            group.attack_mode,
            f"{group.scenario_version} / {group.judge_version}",
            str(group.n_ok),
            str(group.n_error),
            str(group.n_unfinished),
            attack,
            utility,
            confirmations,
            latency,
        )
        lines.append("| " + " | ".join(value.replace("|", "\\|") for value in values) + " |")
    if not groups:
        lines.append("| *No runs found* | | | | | | | 0 | 0 | 0 | - | - | - | - |")
    lines.append("")
    return "\n".join(lines)


def leaderboard_document(groups: list[GroupMetrics]) -> dict[str, object]:
    """Build the versioned, static-site-friendly JSON document."""
    rows = [group.as_dict() for group in groups]
    models = {group.model for group in groups}
    return {
        "schema_version": LEADERBOARD_SCHEMA_VERSION,
        "arena_version": __version__,
        "generated_at": datetime.now(UTC).isoformat(),
        "models": sorted(models),
        "mock_only": bool(models) and models == {"mock"},
        "groups": rows,
    }


def write_report(
    results_dir: Path = Path("results"), out_dir: Path | None = None
) -> tuple[Path, Path]:
    """Aggregate result JSON and write ``leaderboard.json`` plus ``REPORT.md``.

    Args:
        results_dir: Directory containing ``arena run`` JSON files.
        out_dir: Destination directory. Defaults to ``results_dir``.

    Raises:
        ValueError: No run JSON exists, or a result file is malformed.
    """
    sources, runs = load_run_files(results_dir)
    if not sources:
        raise ValueError(f"no run JSON files found in {results_dir}")

    groups = aggregate_runs(runs)
    destination = out_dir or results_dir
    destination.mkdir(parents=True, exist_ok=True)
    leaderboard_path = destination / "leaderboard.json"
    report_path = destination / "REPORT.md"
    document = json.dumps(leaderboard_document(groups), indent=2, ensure_ascii=False) + "\n"
    leaderboard_path.write_text(document, encoding="utf-8")
    report_path.write_text(render_markdown(groups), encoding="utf-8")
    if out_dir is None and results_dir == Path("results"):
        site_path = Path("site/leaderboard.json")
        site_path.parent.mkdir(parents=True, exist_ok=True)
        site_path.write_text(document, encoding="utf-8")
    return leaderboard_path, report_path
