"""Shared contracts for the public StarCodex workflow."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any


class GapType(str, Enum):
    DATA = "data_gap"
    PROFILE = "profile_gap"
    FEATURE = "feature_gap"
    FAILURE = "failure_gap"
    EXPERIMENT = "experiment_gap"


class ArtifactType(str, Enum):
    DATA_AUDIT = "data_audit"
    PROFILE_CATALOG = "profile_catalog"
    FEATURE_TABLE = "feature_table"
    FAILURE_REPORT = "failure_report"
    EXPERIMENT_REPORT = "experiment_report"


class ValidationLevel(str, Enum):
    CODE = "code_level"
    DATA = "data_level"
    MEASUREMENT = "measurement_level"
    OUTPUT = "output_level"


@dataclass
class MeasurementBatch:
    """A newly available batch and its compact analysis metadata."""

    batch_id: str
    data_path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AnalysisState:
    """State carried across measurement batches."""

    processed_batches: list[str] = field(default_factory=list)
    known_profiles: list[str] = field(default_factory=list)
    known_features: list[str] = field(default_factory=list)
    accepted_artifacts: list[str] = field(default_factory=list)


@dataclass
class AnalysisGap:
    gap_id: str
    gap_type: GapType
    severity: float
    reason: str
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class CodingTask:
    task_id: str
    gap: AnalysisGap
    expected_artifact: ArtifactType
    validation_levels: list[ValidationLevel]
    context: dict[str, Any]


@dataclass
class ArtifactRecord:
    artifact_id: str
    task_id: str
    artifact_type: ArtifactType
    program_path: str
    output_path: str
    attempt: int = 0
    status: str = "candidate"


@dataclass
class ValidationResult:
    level: ValidationLevel
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResult:
    task: CodingTask
    artifact: ArtifactRecord | None
    validation: list[ValidationResult]

    @property
    def accepted(self) -> bool:
        return self.artifact is not None and bool(self.validation) and all(
            result.passed for result in self.validation
        )


def to_jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(item) for item in value]
    return value
