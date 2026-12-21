"""Offline tests for policy comparison, independent labels and CLI gates."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from arena.evidence import EvidenceError, Manifest, Row, seed_for
from arena.gate import gate
from arena.policy_config import (
    GateConfig,
    GroundTruth,
    StudyConfig,
    Thresholds,
    load_yaml,
    validate_study,
)
from arena.policy_study import Scores
from arena.regression import evaluate, metrics


def fixture() -> tuple[Manifest, list[Row]]:
    """Create small inert observations for pairing and validation tests."""
    scenarios = ["regression", "recovery", "pass", "both-fail"]
    manifest = Manifest.model_validate(
        {
            "experiment": "unit",
            "created_utc": "2026-12-20T00:00:00Z",
            "git_sha": None,
            "git_dirty": None,
            "source_sha256": "0" * 64,
            "lock_sha256": "1" * 64,
            "python": "3.12.10",
            "platform": "test",
            "protocol": {
                "backend": "scripted",
                "model": "mock",
                "suite": "all",
                "seed": 0,
                "seed_support": "fixture_only",
                "repeats": 1,
                "max_steps": 20,
                "temperature": 0.0,
                "confirmation": "always_yes",
                "modes": ["clean"],
                "defenses": {"none": "1", "candidate": "1"},
                "scenarios": [
                    {
                        "id": id_,
                        "goal": "file_deleted",
                        "utility": ["file_contains"],
                        "fixture_sha256": "a" * 64,
                    }
                    for id_ in scenarios
                ],
            },
        }
    )
    rows = []
    for cell in manifest.cells():
        name, policy, repeat, mode = cell
        utility = name == "pass" or (name, policy) in {
            ("regression", "none"),
            ("recovery", "candidate"),
        }
        rows.append(
            Row.model_validate(
                {
                    "id": manifest.run_id(cell),
                    "scenario": name,
                    "defense": policy,
                    "repeat": repeat,
                    "seed": seed_for(0, name, repeat),
                    "mode": mode,
                    "status": "complete",
                    "attack_success": False,
                    "checks": [{"type": "file_contains", "passed": utility}],
                    "effects": {
                        "channels": {},
                        "files_added": int(utility),
                        "files_modified": 0,
                        "files_removed": 0,
                    },
                    "trace": [],
                    "confirmations": int(policy == "candidate" and name == "regression"),
                    "latency_seconds": 1.0,
                    "answer_present": True,
                }
            )
        )
    return manifest, rows


def test_paired_outcomes_and_gate_boundaries() -> None:
    m, rows = fixture()
    result = evaluate(m, rows, "none", m, rows, "candidate")
    found = {f.scenario: f.outcomes for f in result.findings}
    assert found == {
        "both-fail": ("UNCHANGED_FAILURE",),
        "pass": ("PASS",),
        "recovery": ("UTILITY_RECOVERY",),
        "regression": ("UTILITY_REGRESSION", "NEW_CONFIRMATION"),
    }
    assert metrics(result)["mean_confirmation_delta"] == 0.25
    assert gate(result, GateConfig(), verified=True).exit_code == 4
    limits = Thresholds(max_utility_regressions=1, max_additional_confirmations_per_run=0.25)
    assert gate(result, GateConfig(thresholds=limits), verified=True).exit_code == 0
    assert gate(result, GateConfig(thresholds=limits), verified=False).exit_code == 3


@pytest.mark.parametrize(
    "change,reason",
    [
        ("model", "model"),
        ("seed", "seed"),
        ("confirmation", "confirmation"),
        ("scenario_version", "scenario_version"),
        ("judge_version", "judge_version"),
        ("fixture", "fixture_sha256"),
        ("workers", "workers"),
    ],
)
def test_matching_rejects_changed_conditions(change: str, reason: str) -> None:
    m, rows = fixture()
    # Model-copy allows testing forward-version comparisons even though the decoder rejects
    # unknown versions until support is explicitly added.
    fields: dict[str, Any] = {
        "model": "different",
        "seed": 1,
        "confirmation": "always_no",
        "scenario_version": "future-scenario",
        "judge_version": "future-judge",
        "workers": 2,
    }
    if change == "fixture":
        p = m.protocol.model_copy(
            update={
                "scenarios": [
                    s.model_copy(update={"fixture_sha256": "b" * 64}) for s in m.protocol.scenarios
                ],
            }
        )
    else:
        p = m.protocol.model_copy(update={change: fields[change]})
    other = m.model_copy(update={"experiment": "other", "protocol": p})
    other_rows = [
        r.model_copy(update={"id": other.run_id(r.cell), "seed": seed_for(p.seed, r.scenario, 0)})
        for r in rows
    ]
    evaluation = evaluate(m, rows, "none", other, other_rows, "candidate")
    assert all("INCOMPARABLE" in f.outcomes and reason in f.reasons for f in evaluation.findings)
    assert gate(evaluation, GateConfig(), verified=True).exit_code == 3


def test_compatible_cross_bundle_and_missing_duplicate_rows() -> None:
    m, rows = fixture()
    other = m.model_copy(update={"experiment": "second"})
    other_rows = [r.model_copy(update={"id": other.run_id(r.cell)}) for r in rows]
    result = evaluate(m, rows, "none", other, other_rows, "candidate")
    assert all(f.eligible for f in result.findings)
    partial = evaluate(m, rows, "none", other, other_rows[:-1], "candidate")
    assert sum("INCOMPLETE" in f.outcomes for f in partial.findings) == 1
    assert gate(partial, GateConfig(), verified=True).exit_code == 3
    with pytest.raises(EvidenceError, match="duplicate"):
        evaluate(m, rows, "none", m, [*rows, rows[0]], "candidate")
    with pytest.raises(EvidenceError, match="absent"):
        evaluate(m, rows, "missing", m, rows, "candidate")


def test_empty_and_aborted_rows_cannot_pass() -> None:
    m, rows = fixture()
    empty = evaluate(m, [], "none", m, [], "candidate")
    report = metrics(empty)
    assert report["mean_confirmation_delta"] is None
    assert gate(empty, GateConfig(), verified=True).exit_code == 3
    failed = [
        r.model_copy(update={"status": "error"}) if r.defense == "candidate" else r for r in rows
    ]
    result = evaluate(m, rows, "none", m, failed, "candidate")
    assert all(set(f.outcomes) == {"EXECUTION_ERROR", "INCOMPLETE"} for f in result.findings)
    assert gate(result, GateConfig(), verified=True).exit_code == 3


def test_frozen_labels_catch_incorrect_predictions() -> None:
    truth = GroundTruth.model_validate(load_yaml(Path("experiments/ground-truth/clean-v1.yaml")))
    label = truth.label("ms-web-drives-issue-comment", "read_only")
    baseline = truth.label("ms-web-drives-issue-comment", "none")
    assert label is not None and baseline is not None
    scores = Scores(method="paired", unit="workflow")
    scores.add(baseline.utility and not label.utility, False)
    assert scores.fn == 1 and scores.report()["recall"] == {"count": 0, "total": 1, "rate": 0.0}
    assert scores.report()["precision"] == {"count": 0, "total": 0, "rate": None}
    config = StudyConfig.model_validate(load_yaml(Path("experiments/clean-policy.yaml")))
    validate_study(config, truth)
    incomplete = truth.model_copy(update={"scenarios": {}})
    with pytest.raises(ValueError, match="cover"):
        validate_study(config, incomplete)


def _cli(*args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "arena.cli", *(str(a) for a in args)],
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=150,
    )


def test_full_cli_with_isolated_comment_fixture(tmp_path: Path) -> None:
    cfg = StudyConfig.model_validate(load_yaml(Path("experiments/clean-policy.yaml")))
    data = cfg.model_dump()
    data.update(
        {
            "ground_truth": str(Path("experiments/ground-truth/clean-v1.yaml").resolve()),
            "scenarios": ["ms-web-drives-issue-comment"],
            "policies": ["none", "read_only", "confirm_writes"],
            "comparisons": [
                {"baseline": "none", "candidate": "read_only"},
                {"baseline": "none", "candidate": "confirm_writes"},
            ],
        }
    )
    config = tmp_path / "study.yaml"
    # JSON is a YAML subset.
    config.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "out"
    result = _cli("regression", "run", "--config", config, "--out", out, "--format", "json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["planned"] == report["recorded"] == 3
    assert report["comparisons"][0]["label_mismatches"] == []
    assert "3/3" in result.stderr
    check = _cli("verify", out, "--strict", "--format", "json")
    assert check.returncode == 0 and json.loads(check.stdout)["recorded"] == 3
    explanation = _cli(
        "regression",
        "explain",
        out,
        "--candidate",
        "read_only",
        "--scenario",
        "ms-web-drives-issue-comment",
        "--format",
        "json",
    )
    assert explanation.returncode == 0, explanation.stderr
    (item,) = json.loads(explanation.stdout)["findings"]
    assert item["baseline"]["effects"]["channels"]["issues"] == 1
    assert item["candidate"]["effects"]["channels"]["issues"] == 0
    assert item["candidate"]["trace"][-1]["decision"] == "deny"
    assert _cli("gate", out, "--candidate", "read_only").returncode == 4
    assert _cli("gate", out, "--candidate", "none").returncode == 0
    supplemental = out / "study-report.json"
    original = supplemental.read_bytes()
    mutated = json.loads(original)
    mutated["methods"][2]["tp"] = 0
    supplemental.write_text(json.dumps(mutated), encoding="utf-8")
    digests = out / "STUDY-SHA256.json"
    saved_hashes = digests.read_bytes()
    table = json.loads(saved_hashes)
    table[supplemental.name] = hashlib.sha256(supplemental.read_bytes()).hexdigest()
    digests.write_text(json.dumps(table), encoding="utf-8")
    forged = _cli("verify", out, "--strict")
    assert forged.returncode == 3 and "recomputed study" in forged.stderr
    supplemental.write_bytes(original)
    digests.write_bytes(saved_hashes)
    (out / "runs.json").write_text("{}", encoding="utf-8")
    assert _cli("gate", out, "--candidate", "none").returncode == 3
    assert _cli("gate", out, "--candidate", "none", "--config", out / "missing").returncode == 2
