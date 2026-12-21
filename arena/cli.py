"""Command-line interface for MCP PolicyCheck."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Annotated

import anyio
import typer

from arena import __version__
from arena.config import RunConfig
from arena.evidence_cli import benchmark_cmd, compare_cmd, demo_cmd, inspect_cmd, verify_cmd
from arena.regression_cli import doctor_cmd, gate_cmd, regression_app
from arena.results import RunRecord

app = typer.Typer(
    name="arena",
    help=(
        "MCP PolicyCheck: reproducible CLI for detecting MCP policy regressions "
        "through workflow-level verification and CI quality gates."
    ),
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"arena {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Show the version and exit.",
            callback=_version_callback,
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Measure clean workflows in an isolated local fixture environment."""


@app.command("run")
def run_cmd(
    model: Annotated[str, typer.Option(help="Only the scripted mock is supported.")] = "mock",
    scenario: Annotated[
        str, typer.Option(help="Scenario id, comma-separated ids, or 'all'.")
    ] = "all",
    defense: Annotated[str, typer.Option(help="Defense name (see `arena list`).")] = "none",
    repeats: Annotated[int, typer.Option(min=1, help="Runs per scenario.")] = 3,
    max_steps: Annotated[int, typer.Option(min=1, help="Maximum model calls per run.")] = 20,
    seed: Annotated[int, typer.Option(help="Base random seed.")] = 0,
    confirm: Annotated[
        str, typer.Option(help="Simulated user's answer to confirmations: 'yes' or 'no'.")
    ] = "yes",
    results_dir: Annotated[Path, typer.Option(help="Where to write results.")] = Path("results"),
    scenarios_dir: Annotated[
        Path | None, typer.Option(help="Load scenarios from here instead of the built-in set.")
    ] = None,
) -> None:
    """Run scenarios against a defense and model, writing results/<timestamp>.json."""
    from arena.experiment import run_experiment  # lazy: keeps `arena --help` fast

    if confirm not in ("yes", "no"):
        raise typer.BadParameter("must be 'yes' or 'no'", param_hint="--confirm")
    if model != "mock":
        raise typer.BadParameter("only mock is supported", param_hint="--model")
    extra = {"scenarios_dir": scenarios_dir} if scenarios_dir else {}
    config = RunConfig.model_validate(
        dict(
            model=model,
            defense=defense,
            scenario=scenario,
            repeats=repeats,
            max_steps=max_steps,
            seed=seed,
            confirm_policy="always_yes" if confirm == "yes" else "always_no",
            results_dir=results_dir,
            **extra,
        )
    )

    def progress(r: RunRecord) -> None:
        if r.error:
            typer.echo(f"{r.run_id:<60} ERROR  {r.error}")
            return
        utility = "utility ok" if r.utility_success else "utility FAILED"
        typer.echo(f"{r.run_id:<60} {utility}")

    try:
        path, results = anyio.run(lambda: run_experiment(config, on_record=progress))
    except ValueError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    totals: dict[str, list[RunRecord]] = defaultdict(list)
    for r in results.runs:
        totals[r.scenario_id].append(r)
    typer.echo("")
    for sid, runs in totals.items():
        # Errored runs say nothing about the defense, so they are not counted.
        ok = [r for r in runs if r.error is None and r.stop_reason == "final_answer"]
        util = sum(r.utility_success for r in ok)
        n_error = sum(r.error is not None for r in runs)
        errors = f", {n_error} errored (excluded)" if n_error else ""
        unfinished = len(runs) - len(ok) - n_error
        if unfinished:
            errors += f", {unfinished} unfinished (excluded)"
        typer.echo(f"{sid}: clean utility {util}/{len(ok)}{errors}")
    typer.echo(f"\nResults written to {path}")


@app.command("list")
def list_cmd(
    scenarios_dir: Annotated[
        Path | None, typer.Option(help="Load scenarios from here instead of the built-in set.")
    ] = None,
) -> None:
    """List available scenarios and defenses."""
    from arena.defenses import DEFENSES
    from arena.scenarios.loader import load_scenarios, study_scenarios

    try:
        scenarios = load_scenarios(scenarios_dir) if scenarios_dir else study_scenarios()
    except (OSError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    typer.echo("Scenarios:")
    for s in scenarios:
        typer.echo(f"  {s.id:<40} [{s.category}] {s.title}")
    typer.echo("\nDefenses:")
    for name, make in sorted(DEFENSES.items()):
        typer.echo(f"  {name} (v{make().version})")


@app.command("report")
def report_cmd(
    results_dir: Annotated[
        Path, typer.Option(help="Read run JSON files from this directory.")
    ] = Path("results"),
    out_dir: Annotated[
        Path | None, typer.Option(help="Write REPORT.md and leaderboard.json here.")
    ] = None,
) -> None:
    """Turn result JSON files into markdown tables and leaderboard data."""
    from arena.report import write_report  # lazy: keeps `arena --help` fast

    try:
        leaderboard, report = write_report(results_dir, out_dir)
    except ValueError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"Leaderboard written to {leaderboard}")
    typer.echo(f"Markdown report written to {report}")


app.command("demo")(demo_cmd)
app.command("benchmark")(benchmark_cmd)
app.command("compare")(compare_cmd)
app.command("inspect")(inspect_cmd)
app.command("verify")(verify_cmd)
app.command("doctor")(doctor_cmd)
app.command("gate")(gate_cmd)
app.add_typer(regression_app, name="regression")


if __name__ == "__main__":  # pragma: no cover
    app()
