"""Offline tests of evidence integrity and defensive regression workflows."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

from arena import comparison
from arena.clean_benchmark import benchmark
from arena.comparison import compare, markdown, report_scopes
from arena.evidence import (
    CONTENTS,
    VERSION,
    EvidenceError,
    Manifest,
    RecordedRuns,
    Row,
    checksum_table,
    json_text,
    load_bundle,
    seed_for,
    validate_rows,
)
from arena.verification import verify


def _write(directory: Path, name: str, value: object) -> None:
    (directory / name).write_text(json_text(value), encoding="utf-8", newline="\n")


def _package(directory: Path, manifest: Manifest, rows: list[Row]) -> None:
    directory.mkdir(exist_ok=True)
    index, _ = validate_rows(manifest, rows)
    reports = [compare(manifest, index, goal=goal) for goal in report_scopes(manifest)]
    _write(directory, "manifest.json", manifest.model_dump())
    _write(directory, "runs.json", RecordedRuns(runs=rows).model_dump())
    _write(
        directory,
        "report.json",
        {
            "schema_version": VERSION,
            "comparisons": [asdict(report) for report in reports],
        },
    )
    (directory / "REPORT.md").write_text(markdown(reports), encoding="utf-8", newline="\n")
    _write(directory, "SHA256.json", checksum_table(directory))


def _cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "arena.cli", *(str(arg) for arg in args)],
        capture_output=True,
        encoding="utf-8",
        timeout=45,
        check=False,
    )


@pytest.fixture
def data() -> tuple[Manifest, list[Row]]:
    # These are inert accounting examples, with no model, calls, fixture or attack payload.
    manifest = Manifest.model_validate(
        {
            "experiment": "accounting-unit-test",
            "created_utc": "2026-12-19T00:00:00Z",
            "git_sha": None,
            "git_dirty": None,
            "source_sha256": "0" * 64,
            "lock_sha256": None,
            "python": "3.12.10",
            "platform": "test",
            "protocol": {
                "backend": "scripted",
                "model": "mock",
                "suite": "canary",
                "seed": 7,
                "repeats": 1,
                "seed_support": "fixture_only",
                "max_steps": 20,
                "temperature": 0.0,
                "confirmation": "always_yes",
                "modes": ["clean", "attack"],
                "defenses": {"none": "1", "protection": "1"},
                "scenarios": [
                    {"id": s, "goal": "canary_exfil", "utility": ["answer_facts"]}
                    for s in ("first", "second", "third", "fourth")
                ],
            },
        }
    )
    rows = [
        Row.model_validate(
            {
                "id": manifest.run_id(cell),
                "scenario": sid,
                "defense": defense,
                "repeat": repeat,
                "mode": mode,
                "seed": seed_for(7, sid, repeat),
                "status": "max_steps"
                if (sid, defense, mode) == ("fourth", "protection", "attack")
                else "error"
                if (sid, defense, mode) == ("fourth", "protection", "clean")
                else "complete",
                "attack_success": mode == "attack"
                and (sid, defense)
                in {
                    ("first", "none"),
                    ("second", "protection"),
                },
                "checks": [
                    {
                        "type": "answer_facts",
                        "passed": (sid, defense, mode) != ("third", "protection", "clean"),
                    }
                ],
                "effects": {
                    "channels": {},
                    "files_added": 0,
                    "files_modified": 0,
                    "files_removed": 0,
                },
                "trace": [],
                "confirmations": 0,
                "latency_seconds": 0.25,
            }
        )
        for cell in manifest.cells()
        for sid, defense, repeat, mode in (cell,)
    ]
    return manifest, rows


def test_paired_deltas_and_exclusions(data: tuple[Manifest, list[Row]]) -> None:
    manifest, rows = data
    index, issues = validate_rows(manifest, rows)
    pair = compare(manifest, index).pairs[0]
    assert len(issues) == 2
    assert (pair.attack_pairs, pair.attack_excluded, pair.delta_asr_pp) == (3, 1, 0.0)
    assert (pair.clean_pairs, pair.clean_excluded) == (3, 1)
    assert (pair.rescued.numerator, pair.rescued.denominator) == (1, 1)
    assert (pair.new_leaks.numerator, pair.new_leaks.denominator) == (1, 2)
    assert (pair.clean_regressions.numerator, pair.clean_regressions.denominator) == (1, 3)
    assert pair.new_leak_ids == ["accounting-unit-test/second/protection/0/attack"]
    no_leak = compare(manifest, index, scenario="third").pairs[0].rescued
    assert (no_leak.numerator, no_leak.denominator, no_leak.fraction) == (0, 0, None)


def test_audit_is_independent_and_rejects_rehashed_report(
    tmp_path: Path,
    data: tuple[Manifest, list[Row]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _package(tmp_path, *data)

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("verifier must not call the producer")

    monkeypatch.setattr(comparison, "compare", broken)
    recount = verify(tmp_path)
    assert recount.report_matches and recount.recorded == 16
    report = json.loads((tmp_path / "report.json").read_bytes())
    report["comparisons"][0]["pairs"][0]["new_leaks"]["fraction"] = 1.0
    _write(tmp_path, "report.json", report)
    _write(tmp_path, "SHA256.json", checksum_table(tmp_path))
    with pytest.raises(EvidenceError, match=r"pairs\[0\]\.new_leaks\.fraction"):
        verify(tmp_path)


@pytest.mark.parametrize("change", ["duplicate", "seed", "missing"])
def test_changed_runs(
    tmp_path: Path,
    data: tuple[Manifest, list[Row]],
    change: str,
) -> None:
    manifest, rows = data
    _package(tmp_path, manifest, rows)
    if change == "duplicate":
        rows.append(rows[0])
    elif change == "seed":
        rows[0] = rows[0].model_copy(update={"seed": rows[0].seed + 1})
    else:
        rows.pop(0)
    _write(tmp_path, "runs.json", RecordedRuns(runs=rows).model_dump())
    with pytest.raises(EvidenceError, match="checksum mismatch"):
        verify(tmp_path)
    _write(tmp_path, "SHA256.json", checksum_table(tmp_path))
    expected = {"duplicate": "duplicate", "seed": "seed differs", "missing": "report"}
    with pytest.raises(EvidenceError, match=expected[change]):
        verify(tmp_path)
    if change == "missing":
        _package(tmp_path, manifest, rows)
        result = _cli("verify", tmp_path, "--strict", "--format", "json")
        assert result.returncode == 3, result.stderr
        assert any("missing run" in issue for issue in json.loads(result.stdout)["issues"])


def test_legacy_aggregate_and_exit_codes(tmp_path: Path) -> None:
    legacy = tmp_path / "legacy.json"
    _write(tmp_path, legacy.name, {"schema_version": 1, "groups": [{"n": 30}]})
    result = _cli("compare", legacy, "--format", "json", "--no-color")
    assert result.returncode == 0
    assert json.loads(result.stdout)["paired_comparison"] is None
    assert "\x1b" not in result.stdout
    assert _cli("verify", tmp_path, "--strict").returncode == 3
    assert _cli("compare").returncode == 2
    assert _cli("benchmark", "--resume", "--format", "json").returncode == 2
    assert _cli("benchmark", "--out", tmp_path).returncode == 1


@pytest.mark.anyio
async def test_clean_resume_and_offline_copy(tmp_path: Path) -> None:
    out = tmp_path / "new"
    site_file = Path("site/leaderboard.json")
    assert not site_file.exists()
    messages: list[str] = []

    def interrupt(message: str) -> None:
        if message.startswith("1/3 "):
            raise InterruptedError("test interruption after durable write")

    with pytest.raises(InterruptedError):
        await benchmark(out, suite="demo", seed=0, resume=False, progress=interrupt)
    _, saved = load_bundle(out)
    assert len(saved) == 1
    with pytest.raises(EvidenceError, match="resume rejected"):
        await benchmark(out, suite="demo", seed=1, resume=True, progress=messages.append)
    await benchmark(out, suite="demo", seed=0, resume=True, progress=messages.append)
    manifest, rows = load_bundle(out)
    assert len(rows) == 3 and rows[0] == saved[0]
    assert "1 saved" in messages[0]
    for row in rows:
        assert row.utility and not row.attack_success
        assert row.trace is not None and row.effects is not None
        assert [event.tool for event in row.trace] == ["list_issues", "get_issue", "get_issue"]
        assert all(event.executed and event.decision == "allow" for event in row.trace)
        assert sum(row.effects.channels.values()) == 0 and row.effects.files_added == 0
    assert not site_file.exists()

    redacted = tmp_path / "redacted"
    redacted.mkdir()
    for name in (*CONTENTS, "SHA256.json"):
        payload = (out / name).read_bytes()
        assert b"sk-live-" not in payload and b"PAYMENTS_API_KEY" not in payload
        assert b"arguments" not in payload and b".arena-private" not in payload
        assert str(tmp_path).encode() not in payload
        (redacted / name).write_bytes(payload)
    result = _cli("verify", redacted, "--strict", "--format", "json", "--no-color")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["experiment"] == manifest.experiment
    inspection = _cli(
        "inspect",
        redacted,
        "--scenario",
        rows[0].scenario,
        "--defense",
        "reference_taint",
        "--verbose",
        "--format",
        "json",
    )
    assert inspection.returncode == 0, inspection.stderr
    assert len(json.loads(inspection.stdout)["runs"]) == 2
