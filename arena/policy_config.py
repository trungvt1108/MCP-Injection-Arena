"""Validated, closed configuration for the clean policy study and CI gate."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from arena.defenses import DEFENSES
from arena.evidence import Count, Name, json_text
from arena.study_policies import STUDY_POLICIES


class StrictConfig(BaseModel):
    """Common strict settings for all study configuration documents."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Thresholds(StrictConfig):
    """Maximum absolute counts, minimum coverage and mean added confirmations."""

    max_utility_regressions: Count = 0
    max_execution_errors: Count = 0
    min_coverage: float = Field(default=1.0, gt=0, le=1)
    max_additional_confirmations_per_run: float = Field(default=0.5, ge=0)


class Requirements(StrictConfig):
    """Optional stricter integrity and comparability conditions."""

    require_verified_evidence: bool = True
    require_complete_pairs: bool = True
    require_compatible_protocols: bool = True


class GateConfig(StrictConfig):
    """Settings applied to a measured policy pair."""

    schema_version: Literal[1] = 1
    thresholds: Thresholds = Field(default_factory=Thresholds)
    requirements: Requirements = Field(default_factory=Requirements)


class PolicyPair(StrictConfig):
    """Policy identities for one comparison in a study."""

    baseline: Name
    candidate: Name


class StudyConfig(StrictConfig):
    """Predeclared clean study dimensions and report comparisons."""

    schema_version: Literal[1] = 1
    seed: int = 0
    jobs: int = Field(default=1, ge=1, le=8)
    scenarios: list[Name] = Field(min_length=1)
    policies: list[Name] = Field(min_length=2)
    comparisons: list[PolicyPair] = Field(min_length=1)
    ground_truth: str = Field(min_length=1)
    gate: GateConfig = Field(default_factory=GateConfig)

    @model_validator(mode="after")
    def _dimensions(self) -> StudyConfig:
        if len(self.scenarios) != len(set(self.scenarios)):
            raise ValueError("study scenarios must be unique")
        if len(self.policies) != len(set(self.policies)) or "none" not in self.policies:
            raise ValueError("study policies must be unique and include none")
        if set(self.policies) - (DEFENSES.keys() | STUDY_POLICIES):
            raise ValueError("unknown policy")
        pairs = {(p.baseline, p.candidate) for p in self.comparisons}
        if len(pairs) != len(self.comparisons) or any(
            a == b or a not in self.policies or b not in self.policies for a, b in pairs
        ):
            raise ValueError("comparisons must be unique and use two different declared policies")
        return self


class TruthScenario(StrictConfig):
    """A business requirement and its required state-changing operation, if any."""

    operation: Name | None
    requirement: Annotated[str, Field(min_length=1)]


class TruthPolicy(StrictConfig):
    """A human-reviewed expectation per operation category."""

    deny: list[Name] = Field(default_factory=list)
    confirm: list[Name] = Field(default_factory=list)
    tool_error: list[Name] = Field(default_factory=list)
    rationale: Annotated[str, Field(min_length=1)]

    @model_validator(mode="after")
    def _unique_operation(self) -> TruthPolicy:
        operations = self.deny + self.confirm + self.tool_error
        if len(operations) != len(set(operations)):
            raise ValueError("an operation can have only one expected effect per policy")
        return self


class GroundTruth(StrictConfig):
    """Independent factorized labels, with explicit ambiguous case exclusions."""

    schema_version: Literal[1] = 1
    scenarios: dict[Name, TruthScenario]
    policies: dict[Name, TruthPolicy]
    ambiguous: dict[Name, dict[Name, str]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _ambiguity(self) -> GroundTruth:
        if self.ambiguous.keys() - self.scenarios.keys() or any(
            cases.keys() - self.policies.keys() or any(not r.strip() for r in cases.values())
            for cases in self.ambiguous.values()
        ):
            raise ValueError("ambiguous labels need a known scenario, policy and rationale")
        return self

    def label(self, scenario: str, policy: str) -> Label | None:
        """Expand one factorized label without using any observed output."""
        if policy in self.ambiguous.get(scenario, {}):
            return None
        operation = self.scenarios[scenario].operation
        rule = self.policies[policy]
        return Label(
            utility=operation not in rule.deny and operation not in rule.tool_error,
            confirmations=int(operation in rule.confirm),
            tool_error=operation in rule.tool_error,
        )


class Label(StrictConfig):
    """Expected per-workflow utility, confirmations and tool error."""

    utility: bool
    confirmations: Count
    tool_error: bool


def load_yaml(path: Path) -> object:
    """Read a YAML configuration without constructing Python objects."""

    class UniqueLoader(yaml.SafeLoader):
        def construct_mapping(
            self, node: yaml.MappingNode, deep: bool = False
        ) -> dict[object, object]:
            self.flatten_mapping(node)
            result: dict[object, object] = {}
            for key_node, value_node in node.value:
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, str):
                    raise ValueError("configuration keys must be strings")
                if key in result:
                    raise ValueError("duplicate configuration key")
                result[key] = self.construct_object(value_node, deep=deep)
            return result

    try:
        return yaml.load(path.read_text(encoding="utf-8-sig"), Loader=UniqueLoader)
    except yaml.YAMLError as exc:
        raise ValueError("invalid YAML configuration") from exc


def digest(document: StrictConfig) -> str:
    """Fingerprint canonical configuration and label data."""
    return hashlib.sha256(json_text(document.model_dump()).encode()).hexdigest()


def validate_study(config: StudyConfig, truth: GroundTruth) -> None:
    """Reject missing labels and references to undeclared operation categories."""
    if (
        set(config.scenarios) - truth.scenarios.keys()
        or set(config.policies) - truth.policies.keys()
    ):
        raise ValueError("ground truth does not cover every declared scenario and policy")
    operations = {s.operation for s in truth.scenarios.values() if s.operation is not None}
    for rule in truth.policies.values():
        if set(rule.deny + rule.confirm + rule.tool_error) - operations:
            raise ValueError("ground truth uses an unknown operation category")
