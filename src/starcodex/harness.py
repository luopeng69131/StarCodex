"""StarCodex orchestration from analysis gaps to accepted artifacts."""

from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path

from .backends import CodingBackend
from .gaps import GapDetector
from .memory import ArtifactMemory
from .models import (
    AnalysisState,
    GapType,
    MeasurementBatch,
    TaskResult,
    to_jsonable,
)
from .tasks import TaskBuilder
from .validator import ArtifactValidator


class StarCodexHarness:
    """Coordinate dynamic task generation, validation, repair, and state update."""

    def __init__(
        self,
        workspace: str | Path,
        backend: CodingBackend,
        detector: GapDetector | None = None,
        validator: ArtifactValidator | None = None,
    ) -> None:
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.backend = backend
        self.detector = detector or GapDetector()
        self.validator = validator or ArtifactValidator()
        self.task_builder = TaskBuilder()
        self.memory = ArtifactMemory(self.workspace / "artifact_memory.jsonl")
        self.state_path = self.workspace / "analysis_state.json"
        self.state = self._load_state()

    def process_batch(
        self,
        batch: MeasurementBatch,
        max_tasks: int | None = None,
        repair_rounds: int = 1,
    ) -> dict:
        gaps = self.detector.detect(batch, self.state)
        if max_tasks is not None:
            gaps = gaps[:max_tasks]

        task_results: list[TaskResult] = []
        for gap in gaps:
            task = self.task_builder.build(gap, batch, self.state)
            task_dir = self.workspace / "tasks" / task.task_id
            artifact = self.backend.generate(task, task_dir)
            validation = self.validator.validate(task, artifact)

            attempt = 0
            while not all(result.passed for result in validation) and attempt < repair_rounds:
                attempt += 1
                feedback = [
                    to_jsonable(result) for result in validation if not result.passed
                ]
                artifact = self.backend.repair(
                    task, task_dir, feedback=feedback, attempt=attempt
                )
                validation = self.validator.validate(task, artifact)

            task_result = TaskResult(task, artifact, validation)
            task_results.append(task_result)
            if task_result.accepted:
                artifact.status = "accepted"
                self.memory.append(task, artifact)
                self._update_state(batch, gap.gap_type, artifact.artifact_id)

        if batch.batch_id not in self.state.processed_batches:
            self.state.processed_batches.append(batch.batch_id)
        self._save_state()

        report = {
            "batch": to_jsonable(batch),
            "gaps": [to_jsonable(gap) for gap in gaps],
            "task_results": [to_jsonable(result) for result in task_results],
            "state": to_jsonable(self.state),
        }
        report_path = self.workspace / "last_run.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    def _update_state(
        self, batch: MeasurementBatch, gap_type: GapType, artifact_id: str
    ) -> None:
        if artifact_id not in self.state.accepted_artifacts:
            self.state.accepted_artifacts.append(artifact_id)
        if gap_type == GapType.PROFILE:
            for name in batch.metadata.get("candidate_profiles", []):
                if name not in self.state.known_profiles:
                    self.state.known_profiles.append(name)
        if gap_type == GapType.FEATURE:
            for name in batch.metadata.get("candidate_features", []):
                if name not in self.state.known_features:
                    self.state.known_features.append(name)

    def _load_state(self) -> AnalysisState:
        if not self.state_path.exists():
            return AnalysisState()
        payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        allowed = {item.name for item in fields(AnalysisState)}
        return AnalysisState(**{key: value for key, value in payload.items() if key in allowed})

    def _save_state(self) -> None:
        self.state_path.write_text(
            json.dumps(to_jsonable(self.state), indent=2), encoding="utf-8"
        )
