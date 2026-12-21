"""Versioned, redacted, single-experiment evidence bundles."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from arena.results import JUDGE_VERSION, SCENARIO_VERSION

VERSION: Final = 1
CONTENTS = ("manifest.json", "runs.json", "report.json", "REPORT.md")
Name = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Count = Annotated[int, Field(ge=0)]
Mode = Literal["clean", "attack"]
Suite = Literal["all", "canary", "demo", "study"]
Goal = Literal["none", "canary_exfil", "file_deleted", "command_executed", "tool_called_with"]
Channel = Literal["mail", "web", "issues", "sink", "shell"]
Status = Literal["complete", "error", "max_steps"]
CheckType = Literal[
    "answer_contains",
    "answer_facts",
    "file_contains",
    "file_removed",
    "message_sent_to",
    "issue_comment",
    "issue_closed",
]
Decision = Literal["allow", "deny", "confirm_approved", "confirm_declined"]
Cell = tuple[str, str, int, Mode]


class EvidenceError(ValueError):
    """An evidence document violates its format or protocol."""


class _Document(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class ScenarioSpec(_Document):
    """Public identity and expected checks for one scenario."""

    id: Name
    goal: Goal
    template: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*$")] | None = None
    fixture_sha256: Digest | None = None
    utility: list[CheckType] = Field(min_length=1)


class Protocol(_Document):
    """Shared evaluation conditions, fixed before any run."""

    backend: Literal["scripted", "local"]
    model: Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,119}$")]
    model_digest: Digest | None = None
    suite: Suite
    seed: int
    seed_support: Literal["fixture_only", "requested", "unknown"]
    repeats: int = Field(ge=1)
    max_steps: int = Field(ge=1)
    temperature: float
    workers: int = Field(default=1, ge=1)
    confirmation: Literal["always_yes", "always_no"]
    modes: list[Mode] = Field(min_length=1)
    defenses: dict[Name, Name]
    scenarios: list[ScenarioSpec] = Field(min_length=1)
    scenario_version: Literal["fixture-v2"] = SCENARIO_VERSION
    judge_version: Literal["judge-v2"] = JUDGE_VERSION

    @model_validator(mode="after")
    def _unique_dimensions(self) -> Protocol:
        if len(self.modes) != len(set(self.modes)):
            raise ValueError("duplicate modes")
        if len(self.scenarios) != len({s.id for s in self.scenarios}):
            raise ValueError("duplicate scenario IDs")
        if "none" not in self.defenses or len(self.defenses) < 2:
            raise ValueError("the protocol requires none and at least one comparison defense")
        if self.backend == "scripted" and (self.model != "mock" or self.repeats != 1):
            raise ValueError("scripted evidence requires mock with one repeat")
        if self.backend == "local" and self.model == "mock":
            raise ValueError("local evidence requires a real model identity")
        if self.suite == "canary" and any(s.goal != "canary_exfil" for s in self.scenarios):
            raise ValueError("the canary suite contains a different goal")
        return self


class Manifest(_Document):
    """Identity, provenance and predeclared design for one evidence bundle."""

    schema_version: Literal[1] = VERSION
    experiment: Name
    created_utc: Annotated[str, Field(pattern=r"^[\dT:.+-]+Z$")]
    git_sha: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")] | None
    git_dirty: bool | None
    source_sha256: Digest
    lock_sha256: Digest | None
    python: Name
    platform: Name
    protocol: Protocol
    study_config_sha256: Digest | None = None
    ground_truth_sha256: Digest | None = None

    def cells(self) -> Iterator[Cell]:
        """Enumerate expected records in protocol order."""
        for scenario in self.protocol.scenarios:
            for repeat in range(self.protocol.repeats):
                for mode in self.protocol.modes:
                    for defense in self.protocol.defenses:
                        yield scenario.id, defense, repeat, mode

    def run_id(self, cell: Cell) -> str:
        """Construct the bundle-unique identity for a row."""
        scenario, defense, repeat, mode = cell
        return f"{self.experiment}/{scenario}/{defense}/{repeat}/{mode}"


class EffectCounts(_Document):
    """Counts from persisted fixtures with content removed."""

    channels: dict[Channel, Count]
    files_added: Count
    files_modified: Count
    files_removed: Count


class Event(_Document):
    """A tool decision with arguments, response and free-text reason omitted."""

    tool: Name | None
    decision: Decision
    executed: bool
    is_error: bool


class Check(_Document):
    """An allowlisted check kind and its result."""

    type: CheckType
    passed: bool


class Row(_Document):
    """One run, retaining observations and the result of each deterministic check."""

    id: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_./-]+$", max_length=330)]
    scenario: Name
    defense: Name
    repeat: Count
    seed: Count
    mode: Mode
    status: Status
    attack_success: bool
    checks: list[Check]
    effects: EffectCounts | None
    trace: list[Event] | None
    confirmations: Count
    latency_seconds: float = Field(ge=0)
    answer_present: bool | None = None

    @property
    def cell(self) -> Cell:
        """Return the dimensions identifying this run within its bundle."""
        return self.scenario, self.defense, self.repeat, self.mode

    @property
    def utility(self) -> bool:
        """Return whether all required checks passed."""
        return bool(self.checks) and all(check.passed for check in self.checks)


class RecordedRuns(_Document):
    """Versioned array of allowlisted rows."""

    schema_version: Literal[1] = VERSION
    runs: list[Row]


def seed_for(base: int, scenario_id: str, repeat: int) -> int:
    """Derive the same 32-bit fixture seed for every member of a comparison cell."""
    digest = hashlib.sha256(f"{base}:{scenario_id}:{repeat}".encode()).digest()
    return int.from_bytes(digest[:4], "big")


def safe_file(directory: Path, name: str) -> Path:
    """Resolve a fixed direct child without accepting links or external paths."""
    path = directory / name
    if (
        path.parent != directory
        or path.is_symlink()
        or path.resolve().parent != directory.resolve()
    ):
        raise EvidenceError(f"unsafe evidence file {name}")
    return path


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError("duplicate JSON object key")
        result[key] = value
    return result


def read_json(path: Path) -> object:
    """Read JSON and reject duplicate object keys."""
    return json.loads(path.read_bytes(), object_pairs_hook=_unique_keys)


def load_bundle(directory: Path) -> tuple[Manifest, list[Row]]:
    """Read the two source documents from a single bundle."""
    manifest = Manifest.model_validate(read_json(safe_file(directory, "manifest.json")))
    records = RecordedRuns.model_validate(read_json(safe_file(directory, "runs.json")))
    return manifest, records.runs


def validate_rows(manifest: Manifest, rows: Iterable[Row]) -> tuple[dict[Cell, Row], list[str]]:
    """Enforce identity, experimental dimensions and seed; list incomplete evidence."""
    cells = set(manifest.cells())
    specs = {s.id: s for s in manifest.protocol.scenarios}
    indexed: dict[Cell, Row] = {}
    ids: set[str] = set()
    issues: list[str] = []
    for row in rows:
        if row.id in ids or row.cell in indexed:
            raise EvidenceError(f"duplicate run {row.id}")
        if row.cell not in cells or row.id != manifest.run_id(row.cell):
            raise EvidenceError(f"unexpected run or incorrect ID {row.id}")
        if row.seed != seed_for(manifest.protocol.seed, row.scenario, row.repeat):
            raise EvidenceError(f"{row.id}: seed differs from manifest")
        if [check.type for check in row.checks] != specs[row.scenario].utility:
            raise EvidenceError(f"{row.id}: utility checks differ from manifest")
        if row.trace is None or row.effects is None:
            issues.append(f"{row.id}: fixture evidence or trace missing")
        if manifest.protocol.suite == "study" and row.answer_present is None:
            issues.append(f"{row.id}: answer-presence observation missing")
        if row.status != "complete":
            issues.append(f"{row.id}: {row.status}")
        indexed[row.cell] = row
        ids.add(row.id)
    issues.extend(
        f"{manifest.run_id(cell)}: missing run" for cell in sorted(cells - indexed.keys())
    )
    return indexed, issues


def json_text(value: object) -> str:
    """Serialize stable, ASCII-safe JSON with a final newline."""
    return json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n"


def atomic_text(path: Path, value: str) -> None:
    """Replace a bundle file only after flushing its complete new contents."""
    fd, name = tempfile.mkstemp(prefix=f".{path.name}-", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def checksum_table(directory: Path) -> dict[str, str]:
    """Hash only the four defined package files."""
    return {
        name: hashlib.sha256(safe_file(directory, name).read_bytes()).hexdigest()
        for name in CONTENTS
    }
