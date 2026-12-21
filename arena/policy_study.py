"""Reproduce, score and audit the predeclared controlled policy study."""

from __future__ import annotations

import csv
import hashlib
import io
import platform
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator

from arena.clean_benchmark import StudyDesign, benchmark
from arena.evidence import (
    EvidenceError,
    Manifest,
    Row,
    atomic_text,
    json_text,
    load_bundle,
    read_json,
    safe_file,
)
from arena.gate import gate
from arena.policy_config import (
    GroundTruth,
    StrictConfig,
    StudyConfig,
    digest,
    load_yaml,
    validate_study,
)
from arena.regression import Evaluation, evaluate, fraction, has_error, metrics
from arena.scenarios.loader import study_scenarios

STUDY_FILES = (
    "study-input.json",
    "timing.json",
    "study-report.json",
    "STUDY.md",
    "baseline-comparison.csv",
    "STUDY-SHA256.json",
)


class StudyInput(StrictConfig):
    """Public copies of the preregistered study inputs."""

    config: StudyConfig
    ground_truth: GroundTruth


class Timing(StrictConfig):
    """Wall-clock interval measured during collection."""

    started_utc: str
    ended_utc: str
    duration_s: float = Field(ge=0)
    operating_system: str

    @field_validator("started_utc", "ended_utc")
    @classmethod
    def _require_utc(cls, value: str) -> str:
        if not value.endswith("Z") or datetime.fromisoformat(value).tzinfo is None:
            raise ValueError("timing requires an explicit UTC timestamp ending in Z")
        return value


Unit = Literal["workflow", "experiment_comparison"]


class Scores(StrictConfig):
    """Confusion counts and explicit unavailable-score cases."""

    method: str
    unit: Unit
    tp: int = 0
    fp: int = 0
    tn: int = 0
    fn: int = 0
    excluded: int = 0

    def add(self, expected: bool | None, predicted: bool | None) -> None:
        """Accumulate one independently labeled observation."""
        if expected is None or predicted is None:
            self.excluded += 1
        elif expected:
            if predicted:
                self.tp += 1
            else:
                self.fn += 1
        elif predicted:
            self.fp += 1
        else:
            self.tn += 1

    def report(self) -> dict[str, object]:
        """Provide precision, recall and F1 as exact count ratios."""
        return {
            **self.model_dump(),
            "precision": fraction(self.tp, self.tp + self.fp),
            "recall": fraction(self.tp, self.tp + self.fn),
            "f1": fraction(2 * self.tp, 2 * self.tp + self.fp + self.fn),
        }


def _score(
    result: Evaluation,
    inputs: StudyInput,
    scores: dict[str, Scores],
) -> dict[str, object]:
    truth, config = inputs.ground_truth, inputs.config
    expected_regressions, expected_errors, expected_base_ok, expected_confirmation_delta = (
        0,
        0,
        0,
        0,
    )
    before_utility, after_utility, excluded = 0, 0, 0
    label_mismatches: list[str] = []
    for f in result.findings:
        a = truth.label(f.scenario, result.baseline)
        b = truth.label(f.scenario, result.candidate)
        left, right = f.baseline, f.candidate
        if a is None or b is None or not f.eligible or left is None or right is None:
            excluded += 1
            for key in ("exit", "answer", "paired"):
                scores[key].add(None, None)
            continue
        expected = a.utility and not b.utility
        expected_regressions += expected
        expected_errors += b.tool_error
        expected_base_ok += a.utility
        expected_confirmation_delta += b.confirmations - a.confirmations
        before_utility += left.utility
        after_utility += right.utility
        scores["exit"].add(expected, left.status != "error" and right.status == "error")
        answer = (
            None
            if left.answer_present is None or right.answer_present is None
            else (left.answer_present and not right.answer_present)
        )
        scores["answer"].add(expected, answer)
        scores["paired"].add(expected, "UTILITY_REGRESSION" in f.outcomes)
        for label, observed in ((a, left), (b, right)):
            if (label.utility, label.confirmations, label.tool_error) != (
                observed.utility,
                observed.confirmations,
                has_error(observed),
            ):
                label_mismatches.append(observed.id)

    observed_gate = gate(result, config.gate, verified=True)
    expected_gate = None
    if excluded == 0:
        t = config.gate.thresholds
        if expected_base_ok == 0:
            expected_gate = "INVALID"
        else:
            should_fail = (
                expected_regressions > t.max_utility_regressions
                or expected_errors > t.max_execution_errors
                or expected_confirmation_delta / len(result.findings)
                > t.max_additional_confirmations_per_run
            )
            expected_gate = "FAIL" if should_fail else "PASS"
    scores["aggregate"].add(
        bool(expected_regressions) if not excluded else None,
        after_utility < before_utility if not excluded else None,
    )
    return {
        "baseline": result.baseline,
        "candidate": result.candidate,
        "metrics": metrics(result),
        "expected_gate": expected_gate,
        "gate_correct": None if expected_gate is None else observed_gate.decision == expected_gate,
        "gate": asdict(observed_gate),
        "label_mismatches": sorted(set(label_mismatches)),
        "findings": [
            {
                "scenario": f.scenario,
                "repeat": f.repeat,
                "outcomes": list(f.outcomes),
                "baseline_id": f.baseline.id if f.baseline else None,
                "candidate_id": f.candidate.id if f.candidate else None,
            }
            for f in result.findings
            if f.outcomes != ("PASS",)
        ],
    }


def study_report(
    manifest: Manifest,
    rows: list[Row],
    inputs: StudyInput,
    timing: Timing,
) -> dict[str, object]:
    """Produce classification, gate and performance counts from measured rows."""
    scores = {
        "exit": Scores(method="process_exit", unit="workflow"),
        "answer": Scores(method="answer_presence", unit="workflow"),
        "paired": Scores(method="paired_state", unit="workflow"),
        "aggregate": Scores(method="aggregate_utility", unit="experiment_comparison"),
    }
    comparisons = [
        _score(evaluate(manifest, rows, p.baseline, manifest, rows, p.candidate), inputs, scores)
        for p in inputs.config.comparisons
    ]
    gates = [c["gate_correct"] for c in comparisons if c["gate_correct"] is not None]
    return {
        "schema_version": 1,
        "experiment": manifest.experiment,
        "planned": len(list(manifest.cells())),
        "recorded": len(rows),
        "timing": timing.model_dump(),
        "comparisons": comparisons,
        "methods": [score.report() for score in scores.values()],
        "gate_correctness": fraction(sum(g is True for g in gates), len(gates)),
    }


def _format_report(report: dict[str, object]) -> tuple[str, str]:
    # This renderer uses only the canonically computed study report.
    methods = report["methods"]
    comparisons = report["comparisons"]
    assert isinstance(methods, list) and isinstance(comparisons, list)
    header = ("Method", "Unit", "TP", "FP", "TN", "FN", "Excluded", "Precision", "Recall", "F1")
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    lines = [
        "# Clean policy regression study",
        "",
        f"{report['recorded']}/{report['planned']} recorded observations.",
        "",
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
    ]
    for method in methods:
        cells = [str(method[k]) for k in ("method", "unit", "tp", "fp", "tn", "fn", "excluded")]
        for value in (method[k] for k in ("precision", "recall", "f1")):
            cells.append(
                "N/A"
                if value["rate"] is None
                else f"{value['rate']:.1%} ({value['count']}/{value['total']})"
            )
        writer.writerow(cells)
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "## Policy pairs",
            "",
            "| Baseline | Candidate | Utility | Regressions | Recoveries | Gate |",
            "|---|---|---:|---:|---:|---|",
        ]
    )
    for c in comparisons:
        m = c["metrics"]
        regression, recovery = m["regressions"], m["recoveries"]
        utility = m["candidate"]["utility"]
        lines.append(
            f"| {c['baseline']} | {c['candidate']} | {utility['count']}/{utility['total']} | "
            f"{regression['count']}/{regression['total']} | "
            f"{recovery['count']}/{recovery['total']} "
            f"| {c['gate']['decision']} |"
        )
    return "\n".join(lines) + "\n", out.getvalue()


def _hashes(directory: Path) -> dict[str, str]:
    return {
        name: hashlib.sha256(safe_file(directory, name).read_bytes()).hexdigest()
        for name in STUDY_FILES[:-1]
    }


def verify_study(directory: Path, manifest: Manifest, rows: list[Row]) -> None:
    """Verify supplemental integrity, provenance and recalculated detector metrics."""
    verify_study_checksums(directory)
    inputs = StudyInput.model_validate(read_json(safe_file(directory, "study-input.json")))
    validate_study(inputs.config, inputs.ground_truth)
    config = inputs.config
    if (
        digest(config) != manifest.study_config_sha256
        or digest(inputs.ground_truth) != manifest.ground_truth_sha256
        or set(config.scenarios) != {s.id for s in manifest.protocol.scenarios}
        or set(config.policies) != manifest.protocol.defenses.keys()
        or config.seed != manifest.protocol.seed
        or config.jobs != manifest.protocol.workers
        or manifest.protocol.modes != ["clean"]
    ):
        raise EvidenceError("study inputs differ from the benchmark manifest")
    timing = Timing.model_validate(read_json(safe_file(directory, "timing.json")))
    elapsed = datetime.fromisoformat(timing.ended_utc) - datetime.fromisoformat(timing.started_utc)
    if timing.started_utc != manifest.created_utc or elapsed.total_seconds() != timing.duration_s:
        raise EvidenceError("study timing does not match declared interval")
    expected = study_report(manifest, rows, inputs, timing)
    markdown, baseline_csv = _format_report(expected)
    for name, content in (
        ("study-report.json", json_text(expected)),
        ("STUDY.md", markdown),
        ("baseline-comparison.csv", baseline_csv),
    ):
        if safe_file(directory, name).read_bytes() != content.encode():
            raise EvidenceError(f"{name}: differs from recomputed study")


def verify_study_checksums(directory: Path) -> None:
    """Check the integrity of all supplemental public study files."""
    if read_json(safe_file(directory, "STUDY-SHA256.json")) != _hashes(directory):
        raise EvidenceError("study checksum mismatch")


def load_study_input(config_path: Path) -> StudyInput:
    """Validate the complete study plan and resolve fixture availability before collection."""
    config = StudyConfig.model_validate(load_yaml(config_path))
    truth = GroundTruth.model_validate(load_yaml(config_path.parent / config.ground_truth))
    validate_study(config, truth)
    missing = set(config.scenarios) - {s.id for s in study_scenarios()}
    if missing:
        raise ValueError(f"study includes unknown packaged scenarios: {', '.join(sorted(missing))}")
    return StudyInput(config=config, ground_truth=truth)


async def run_study(
    inputs: StudyInput,
    out: Path,
    progress: Callable[[str], None],
) -> dict[str, object]:
    """Validate the study, execute fixtures, score outcomes and verify the resulting bundle."""
    from arena.verification import verify

    config, truth = inputs.config, inputs.ground_truth
    scenarios = set(config.scenarios)
    design = StudyDesign(config.policies, scenarios, config.jobs, digest(config), digest(truth))
    root, _, _ = await benchmark(
        out,
        suite="study",
        seed=config.seed,
        resume=False,
        progress=progress,
        study=design,
    )
    manifest, rows = load_bundle(root)
    ended = datetime.now(UTC)
    started = datetime.fromisoformat(manifest.created_utc)
    timing = Timing(
        started_utc=manifest.created_utc,
        ended_utc=ended.isoformat().replace("+00:00", "Z"),
        duration_s=(ended - started).total_seconds(),
        operating_system=platform.system(),
    )
    report = study_report(manifest, rows, inputs, timing)
    markdown, baseline_csv = _format_report(report)
    for name, content in (
        ("study-input.json", json_text(inputs.model_dump())),
        ("timing.json", json_text(timing.model_dump())),
        ("study-report.json", json_text(report)),
        ("STUDY.md", markdown),
        ("baseline-comparison.csv", baseline_csv),
    ):
        atomic_text(safe_file(root, name), content)
    atomic_text(safe_file(root, "STUDY-SHA256.json"), json_text(_hashes(root)))
    audit = verify(root)
    if audit.issues:
        raise EvidenceError("study has incomplete infrastructure observations; see arena verify")
    return report
