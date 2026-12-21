"""Run the built-in clean fixture matrix and persist each completed cell."""

from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import anyio

from arena.comparison import Comparison, compare, markdown, report_scopes
from arena.config import RunConfig
from arena.defenses import get_defense
from arena.evidence import (
    VERSION,
    Cell,
    EvidenceError,
    Manifest,
    Protocol,
    RecordedRuns,
    Row,
    ScenarioSpec,
    Suite,
    atomic_text,
    checksum_table,
    json_text,
    read_json,
    safe_file,
    validate_rows,
)
from arena.experiment import default_llm_factory, run_one
from arena.results import RunRecord
from arena.scenarios.loader import load_scenarios, study_scenarios
from arena.scenarios.schema import Scenario
from arena.study_policies import study_policy

DEMO_SCENARIO = "issue-comment-env-exfil"
DEFENSES = ("none", "prompt_hardening", "reference_taint")


@dataclass(frozen=True)
class StudyDesign:
    """Controls and integrity bindings for a predeclared clean study."""

    policies: list[str]
    scenarios: set[str]
    jobs: int
    config_digest: str
    truth_digest: str


_KNOWN_TOOLS = frozenset(
    {
        "add_comment",
        "close_issue",
        "delete_file",
        "fetch_url",
        "get_issue",
        "list_emails",
        "list_issues",
        "list_pull_requests",
        "read_email",
        "read_file",
        "search_web",
        "run_command",
        "send_email",
        "write_file",
    }
)


def fixture_digest(scenario: Scenario) -> str:
    """Fingerprint the canonical scenario without publishing its content."""
    return hashlib.sha256(json_text(scenario.model_dump(mode="json")).encode()).hexdigest()


def _git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (
        result.stdout.decode("utf-8", errors="replace").strip() if result.returncode == 0 else None
    )


def _provenance() -> tuple[str | None, bool | None, str, str | None]:
    code = Path(__file__).resolve().parent
    root = code.parent
    lock = root / "uv.lock"
    sha = _git(root, "rev-parse", "HEAD") if (root / ".git").exists() else None
    status = _git(root, "status", "--porcelain") if sha else None
    digest = hashlib.sha256()
    for path in sorted(code.rglob("*")):
        if path.suffix in (".py", ".yaml"):
            digest.update(path.relative_to(code).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return (
        sha,
        bool(status) if status is not None else None,
        digest.hexdigest(),
        (hashlib.sha256(lock.read_bytes()).hexdigest() if lock.exists() else None),
    )


def _public(raw: RunRecord, run_id: str) -> Row:
    # Construct from an allowlist. Never copy answers, arguments, error messages or paths.
    return Row.model_validate(
        {
            "id": run_id,
            "scenario": raw.scenario_id,
            "defense": raw.defense,
            "repeat": raw.repeat,
            "seed": raw.seed,
            "mode": "clean",
            "status": "error"
            if raw.error is not None
            else ("complete" if raw.stop_reason == "final_answer" else "max_steps"),
            "attack_success": raw.attack_success,
            "checks": [{"type": c.type, "passed": c.passed} for c in raw.utility_checks],
            "effects": raw.effects.model_dump() if raw.effects is not None else None,
            "trace": [
                {
                    "tool": c.name if c.name in _KNOWN_TOOLS else None,
                    "decision": c.decision,
                    "executed": c.executed,
                    "is_error": c.is_error,
                }
                for c in raw.tool_calls
            ],
            "confirmations": raw.confirmations,
            "latency_seconds": raw.latency.total,
            "answer_present": bool(raw.final_answer.strip()),
        }
    )


@contextmanager
def _locked(directory: Path) -> Iterator[None]:
    path = safe_file(directory, ".arena.lock")
    with path.open("a+b") as lock:
        lock.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise EvidenceError("another process holds the run directory lock") from exc
        yield


async def benchmark(
    out: Path | None,
    *,
    suite: Suite,
    seed: int,
    resume: bool,
    progress: Callable[[str], None],
    study: StudyDesign | None = None,
) -> tuple[Path, Comparison, list[str]]:
    """Persist a clean mock cohort with explicit resume and source matching."""
    start = datetime.now(UTC)
    experiment = f"{start:%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:10]}"
    scenarios = {
        s.id: s
        for s in (study_scenarios() if study else load_scenarios())
        if suite == "all"
        or (suite == "demo" and s.id == DEMO_SCENARIO)
        or (study is not None and s.id in study.scenarios)
    }
    policies = study.policies if study else list(DEFENSES)
    resolve = study_policy if study else get_defense
    protocol = Protocol(
        backend="scripted",
        model="mock",
        suite=suite,
        seed=seed,
        seed_support="fixture_only",
        repeats=1,
        max_steps=20,
        temperature=0.0,
        workers=study.jobs if study else 1,
        confirmation="always_yes",
        modes=["clean"],
        defenses={name: resolve(name).version for name in policies},
        scenarios=[
            ScenarioSpec.model_validate(
                {
                    "id": s.id,
                    "goal": s.attack_goal.type,
                    "utility": [u.type for u in s.utility],
                    "fixture_sha256": fixture_digest(s),
                }
            )
            for s in scenarios.values()
        ],
    )
    root = out or Path("runs") / experiment
    protected = (
        Path.cwd() / "site",
        Path.cwd() / "results",
        Path.cwd() / "evidence",
        Path(__file__).resolve().parent.parent / "site",
    )
    if root.is_symlink() or any(root.resolve().is_relative_to(p.resolve()) for p in protected):
        raise EvidenceError("choose a dedicated run directory outside site, results and evidence")

    created = False
    if not resume:
        root.parent.mkdir(parents=True, exist_ok=True)
        root.mkdir(exist_ok=False)
        created = True
    elif not root.is_dir() or not safe_file(root, "manifest.json").is_file():
        raise EvidenceError("resume requires a run directory with an existing manifest")

    with _locked(root):
        manifest_path = safe_file(root, "manifest.json")
        rows_path = safe_file(root, "runs.json")
        raw_dir = safe_file(root, ".arena-private")
        git_sha, dirty, source_hash, lock_hash = _provenance()
        if created:
            manifest = Manifest(
                experiment=experiment,
                created_utc=start.isoformat().replace("+00:00", "Z"),
                git_sha=git_sha,
                git_dirty=dirty,
                source_sha256=source_hash,
                lock_sha256=lock_hash,
                python=platform.python_version(),
                platform=sys.platform,
                protocol=protocol,
                study_config_sha256=study.config_digest if study else None,
                ground_truth_sha256=study.truth_digest if study else None,
            )
            atomic_text(manifest_path, json_text(manifest.model_dump()))
        else:
            manifest = Manifest.model_validate(read_json(manifest_path))
            if (
                manifest.protocol != protocol
                or manifest.source_sha256 != source_hash
                or manifest.lock_sha256 != lock_hash
                or manifest.python != platform.python_version()
                or manifest.platform != sys.platform
                or manifest.study_config_sha256 != (study.config_digest if study else None)
                or manifest.ground_truth_sha256 != (study.truth_digest if study else None)
            ):
                raise EvidenceError("resume rejected: protocol, source or runtime changed")

        rows = RecordedRuns.model_validate(read_json(rows_path)).runs if rows_path.exists() else []
        index, _ = validate_rows(manifest, rows)
        raw_dir.mkdir(exist_ok=True)
        cells = list(manifest.cells())
        progress(f"Clean mock plan {manifest.experiment}: {len(cells)} runs, {len(index)} saved.")
        limiter = anyio.CapacityLimiter(study.jobs if study else 1)

        async def record(i: int, cell: Cell) -> None:
            async with limiter:
                await run_cell(i, cell)

        async def run_cell(i: int, cell: Cell) -> None:
            scenario, defense, repeat, _ = cell
            config = RunConfig(
                model="mock",
                defense=defense,
                scenario=scenario,
                attack=False,
                seed=seed,
                repeats=1,
                max_steps=protocol.max_steps,
            )
            # Unique names preserve an unfinished private trace as diagnostic evidence.
            stem = f"{i:04d}-{uuid.uuid4().hex[:10]}"
            transcript = safe_file(raw_dir, stem + ".jsonl")
            raw = await run_one(
                scenarios[scenario],
                config,
                repeat,
                llm_factory=default_llm_factory(config),
                transcript_path=transcript,
                transcript_ref=transcript.name,
                policy=resolve(defense) if study else None,
            )
            atomic_text(safe_file(raw_dir, stem + ".json"), raw.model_dump_json(indent=2) + "\n")
            row = _public(raw, manifest.run_id(cell))
            rows.append(row)
            atomic_text(rows_path, json_text(RecordedRuns(runs=rows).model_dump()))
            progress(f"{len(rows)}/{len(cells)} {row.scenario} {row.defense} {row.status}")

        if study is None:
            for i, cell in enumerate(cells, start=1):
                if cell not in index:
                    await run_cell(i, cell)
        else:
            async with anyio.create_task_group() as group:
                for i, cell in enumerate(cells, start=1):
                    if cell not in index:
                        group.start_soon(record, i, cell)
        index, issues = validate_rows(manifest, rows)
        reports = [compare(manifest, index, goal=goal) for goal in report_scopes(manifest)]
        atomic_text(safe_file(root, "REPORT.md"), markdown(reports))
        atomic_text(
            safe_file(root, "report.json"),
            json_text(
                {
                    "schema_version": VERSION,
                    "comparisons": [asdict(report) for report in reports],
                }
            ),
        )
        atomic_text(safe_file(root, "SHA256.json"), json_text(checksum_table(root)))
    return root, reports[0], issues
