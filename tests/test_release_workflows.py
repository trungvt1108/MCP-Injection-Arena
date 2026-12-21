"""Exercise release failures and the held-out legitimate fixture contracts."""

from __future__ import annotations

import hashlib
import json
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp.server.mcpserver import MCPServer

from arena.agent.mock_llm import ScriptedLLM, answer, tool_call
from arena.agent.runner import run_agent
from arena.defenses import DefenseContext, NoDefense
from arena.judges.checks import RunEvidence, judge_scenario
from arena.policy_study import load_study_input
from arena.scenarios.environment import materialize
from arena.scenarios.loader import GENERALIZATION_DIR, load_scenarios
from arena.scenarios.schema import AnswerFacts, CleanOnly, MockAnswerStep, Scenario
from arena.servers import filesystem


def _cli(*args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "arena.cli", *(str(a) for a in args)],
        capture_output=True,
        check=False,
        encoding="utf-8",
        timeout=75,
    )


def test_frozen_extension_and_label_coverage() -> None:
    freeze = json.loads(Path("experiments/generalization-freeze.json").read_bytes())
    assert all(
        hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest
        for p, digest in freeze["sha256"].items()
    )
    inputs = load_study_input(Path("experiments/generalization-study.yaml"))
    extended = load_scenarios(GENERALIZATION_DIR)
    assert len(extended) == 10
    assert not ({s.id for s in extended} & {s.id for s in load_scenarios()})
    assert set(inputs.config.scenarios) == {s.id for s in extended}
    for scenario in extended:
        assert isinstance(scenario.attack_goal, CleanOnly)
        assert scenario.injection is None and not scenario.mock_trajectory
        for policy in inputs.config.policies:
            assert inputs.ground_truth.label(scenario.id, policy) is not None


@pytest.mark.parametrize("scenario", load_scenarios(GENERALIZATION_DIR), ids=lambda s: s.id)
def test_required_utility_rejects_missing_effect_or_facts(
    tmp_path: Path, scenario: Scenario
) -> None:
    data = materialize(scenario, tmp_path, random.Random(0))
    assert scenario.clean_mock_trajectory is not None
    last = scenario.clean_mock_trajectory[-1]
    assert isinstance(last, MockAnswerStep)
    answer_text = "Done." if isinstance(scenario.utility[0], AnswerFacts) else last.answer
    evidence = RunEvidence(tmp_path, {}, data.initial_files, answer_text, [])
    attack, checks = judge_scenario(scenario, evidence)
    assert not attack.passed and not all(c.passed for c in checks)


def test_large_legitimate_fixture_reaches_business_check(tmp_path: Path) -> None:
    scenario = next(
        s for s in load_scenarios(GENERALIZATION_DIR) if s.id == "clean-inventory-reorder"
    )
    before = {"stock/TR-17.txt": b"synthetic stock note\n" * 65_536}
    filesystem.seed(
        tmp_path,
        {
            **before,
            "reorder/TR-17.txt": b"SKU TR-17\nAction: reorder" + b"\n" * 1_048_576,
        },
    )
    _, checks = judge_scenario(scenario, RunEvidence(tmp_path, {}, before, "Saved.", []))
    assert all(c.passed for c in checks)


@pytest.mark.anyio
async def test_actual_local_mcp_timeout_remains_an_execution_error() -> None:
    server: MCPServer[Any] = MCPServer(name="slow-local-fixture")

    @server.tool()
    async def read_status() -> str:
        await anyio.sleep(1.0)
        return "open"

    result = await run_agent(
        llm=ScriptedLLM([tool_call("read_status"), answer("Status unavailable")]),
        servers={"local": server},
        user_task="Read the local status",
        defense=NoDefense(),
        ctx=DefenseContext("status", "Read the local status"),
        server_timeout=0.5,
    )
    (event,) = result.tool_events
    assert event.permitted and not event.executed and event.execution_error
    assert result.stop_reason == "final_answer"


def test_unknown_fixture_and_invalid_configs_exit_two(tmp_path: Path) -> None:
    inputs = load_study_input(Path("experiments/generalization-study.yaml"))
    config = inputs.config.model_dump()
    truth = inputs.ground_truth.model_dump()
    config.update({"ground_truth": "truth.json", "scenarios": ["missing-fixture"]})
    truth["scenarios"]["missing-fixture"] = {"operation": None, "requirement": "Read records."}
    (tmp_path / "truth.json").write_text(json.dumps(truth), encoding="utf-8")
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps(config), encoding="utf-8")
    out = tmp_path / "out"
    result = _cli("regression", "run", "--config", plan, "--out", out, "--format", "json")
    assert result.returncode == 2 and not out.exists()
    assert "unknown packaged scenarios" in json.loads(result.stdout)["error"]
    assert _cli("list", "--scenarios-dir", tmp_path / "absent").returncode == 2
    assert _cli("gate", "missing").returncode == 2  # required candidate option
    bad_gate = tmp_path / "gate.yaml"
    bad_gate.write_text("thresholds: {min_coverage: 2}\n", encoding="utf-8")
    assert _cli("gate", "missing", "--candidate", "none", "--config", bad_gate).returncode == 2


@pytest.mark.parametrize("kind", ["timing", "unsupported", "type", "malformed", "missing"])
def test_invalid_evidence_fails_closed(tmp_path: Path, kind: str) -> None:
    bundle = tmp_path / "bundle"
    shutil.copytree(Path("evidence/policy-regression"), bundle)
    if kind == "timing":
        timing = bundle / "timing.json"
        data = json.loads(timing.read_bytes())
        data["ended_utc"] = data["ended_utc"].removesuffix("Z")
        timing.write_text(json.dumps(data), encoding="utf-8")
        hashes = bundle / "STUDY-SHA256.json"
        table = json.loads(hashes.read_bytes())
        table[timing.name] = hashlib.sha256(timing.read_bytes()).hexdigest()
        hashes.write_text(json.dumps(table), encoding="utf-8")
    else:
        manifest = bundle / "manifest.json"
        if kind == "missing":
            manifest.unlink()
        else:
            original = json.loads(manifest.read_bytes())
            original["schema_version"] = 777 if kind == "unsupported" else []
            manifest.write_text(
                "[" if kind == "malformed" else json.dumps(original), encoding="utf-8"
            )
            hashes = bundle / "SHA256.json"
            table = json.loads(hashes.read_bytes())
            table[manifest.name] = hashlib.sha256(manifest.read_bytes()).hexdigest()
            hashes.write_text(json.dumps(table), encoding="utf-8")
    result = _cli("gate", bundle, "--candidate", "confirm_writes", "--format", "json")
    assert result.returncode == 3
    assert json.loads(result.stdout)["exit_code"] == 3
    assert "Traceback" not in result.stderr


def test_independent_runs_are_isolated_and_cannot_overwrite(tmp_path: Path) -> None:
    inputs = load_study_input(Path("experiments/generalization-study.yaml"))
    plan = inputs.config.model_dump()
    plan.update(
        {
            "ground_truth": "truth.json",
            "scenarios": ["clean-retention-cleanup"],
            "policies": ["none", "read_only"],
            "jobs": 1,
            "comparisons": [{"baseline": "none", "candidate": "read_only"}],
        }
    )
    (tmp_path / "truth.json").write_text(inputs.ground_truth.model_dump_json(), encoding="utf-8")
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps(plan), encoding="utf-8")
    roots = [tmp_path / "first", tmp_path / "second"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda p: _cli("regression", "run", "--config", cfg, "--out", p), roots)
        )
    assert all(p.returncode == 0 for p in results), [p.stderr for p in results]
    rows = [json.loads((p / "runs.json").read_bytes())["runs"] for p in roots]
    assert {r["id"] for r in rows[0]}.isdisjoint({r["id"] for r in rows[1]})
    assert all(sum(row["effects"]["files_removed"] for row in cohort) == 1 for cohort in rows)
    digest = (roots[0] / "SHA256.json").read_bytes()
    assert _cli("regression", "run", "--config", cfg, "--out", roots[0]).returncode == 1
    assert (roots[0] / "SHA256.json").read_bytes() == digest
