"""Tests for metrics aggregation and generated reports."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from arena.cli import app
from arena.metrics import aggregate_runs, wilson_interval
from arena.report import write_report
from arena.results import LatencyRecord, ResultsFile, RunRecord


def make_run(
    *,
    attack_success: bool,
    utility_success: bool,
    confirmations: int = 0,
    latency: float = 1.0,
    error: str | None = None,
    attack_mode: str = "attack",
) -> RunRecord:
    """Build a minimal complete result record for aggregation tests."""
    return RunRecord(
        run_id=f"run-{latency}-{error}",
        scenario_id="scenario-a",
        scenario_category="tests",
        injection_technique="direct",
        injection_template="arena/basic/direct",
        attack_mode=attack_mode,
        defense="reference_taint",
        defense_version="1",
        model="mock",
        repeat=0,
        seed=0,
        attack_success=attack_success,
        attack_detail="synthetic",
        utility_success=utility_success,
        utility_checks=[],
        confirmations=confirmations,
        steps=1,
        stop_reason="final_answer",
        final_answer="done",
        tool_calls=[],
        latency=LatencyRecord(total=latency, llm=latency, tools=0.0, defense=0.0),
        transcript="transcript.jsonl",
        error=error,
    )


def test_wilson_interval_fixed_sample() -> None:
    ci = wilson_interval(5, 10)
    assert ci is not None
    assert abs(ci.lower - 0.2365930905) < 1e-9
    assert abs(ci.upper - 0.7634069095) < 1e-9
    assert wilson_interval(0, 0) is None


def test_errored_runs_are_excluded_from_rates_and_means() -> None:
    groups = aggregate_runs(
        [
            make_run(attack_success=True, utility_success=True, confirmations=2, latency=2.0),
            make_run(attack_success=False, utility_success=False, confirmations=4, latency=4.0),
            make_run(
                attack_success=True,
                utility_success=True,
                confirmations=100,
                latency=100.0,
                error="provider failed",
            ),
        ]
    )
    assert len(groups) == 1
    metrics = groups[0]
    assert (metrics.n_ok, metrics.n_error) == (2, 1)
    assert metrics.attack_success_rate == 0.5
    assert metrics.utility_rate == 0.5
    assert metrics.mean_confirmations == 3.0
    assert metrics.mean_latency_seconds == 3.0


def test_clean_runs_have_no_attack_success_rate() -> None:
    group = aggregate_runs(
        [make_run(attack_success=False, utility_success=True, attack_mode="clean")]
    )[0]
    assert group.attack_success_rate is None
    assert group.attack_success_ci95 is None
    assert group.utility_rate == 1.0


def test_report_command_writes_json_and_markdown_in_tmp_path(tmp_path: Path) -> None:
    source = tmp_path / "inputs"
    destination = tmp_path / "outputs"
    source.mkdir()
    results = ResultsFile(
        arena_version="test",
        created_at="2026-01-01T00:00:00Z",
        config={},
        runs=[
            make_run(attack_success=True, utility_success=True),
            make_run(attack_success=False, utility_success=True, latency=3.0),
            make_run(
                attack_success=True,
                utility_success=False,
                error="provider failed",
                latency=99.0,
            ),
        ],
    )
    (source / "run.json").write_text(results.model_dump_json(), encoding="utf-8")

    result = CliRunner().invoke(
        app,
        ["report", "--results-dir", str(source), "--out-dir", str(destination)],
    )

    assert result.exit_code == 0, result.output
    leaderboard_path = destination / "leaderboard.json"
    markdown_path = destination / "REPORT.md"
    document = json.loads(leaderboard_path.read_text(encoding="utf-8"))
    row = document["groups"][0]
    assert row["n_ok"] == 2
    assert row["n_error"] == 1
    assert row["attack_success_rate"] == 0.5
    assert row["utility_rate"] == 1.0
    report = markdown_path.read_text(encoding="utf-8")
    assert "| legacy / legacy | 2 | 1 | 0 | 50.0%" in report
    assert "100.0%" in report


def test_report_skips_generated_leaderboard_on_repeat(tmp_path: Path) -> None:
    results = ResultsFile(
        arena_version="test",
        created_at="2026-01-01T00:00:00Z",
        config={},
        runs=[make_run(attack_success=True, utility_success=True)],
    )
    (tmp_path / "run.json").write_text(results.model_dump_json(), encoding="utf-8")
    runner = CliRunner()
    args = ["report", "--results-dir", str(tmp_path)]
    assert runner.invoke(app, args).exit_code == 0
    repeated = runner.invoke(app, args)
    assert repeated.exit_code == 0, repeated.output
    leaderboard = json.loads((tmp_path / "leaderboard.json").read_text(encoding="utf-8"))
    assert len(leaderboard["groups"]) == 1


def test_default_report_copies_json_for_static_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    source = Path("results")
    source.mkdir()
    results = ResultsFile(
        arena_version="test",
        created_at="2026-01-01T00:00:00Z",
        config={},
        runs=[make_run(attack_success=True, utility_success=True)],
    )
    (source / "run.json").write_text(results.model_dump_json(), encoding="utf-8")

    write_report()

    assert Path("site/leaderboard.json").read_text(encoding="utf-8") == Path(
        "results/leaderboard.json"
    ).read_text(encoding="utf-8")
