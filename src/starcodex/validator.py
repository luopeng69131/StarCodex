"""Layered validation for candidate analysis artifacts."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from .models import (
    ArtifactRecord,
    CodingTask,
    ValidationLevel,
    ValidationResult,
)


class ArtifactValidator:
    def __init__(self, timeout_s: int = 120) -> None:
        self.timeout_s = timeout_s

    def validate(
        self, task: CodingTask, artifact: ArtifactRecord
    ) -> list[ValidationResult]:
        results: dict[ValidationLevel, ValidationResult] = {}
        program = Path(artifact.program_path)
        task_path = program.parent / "task.json"
        output_path = Path(artifact.output_path)

        results[ValidationLevel.CODE] = self._code_check(program)
        if not results[ValidationLevel.CODE].passed:
            return self._ordered(task, results)

        results[ValidationLevel.DATA] = self._data_check(task_path)
        if not results[ValidationLevel.DATA].passed:
            return self._ordered(task, results)

        output_path.unlink(missing_ok=True)
        try:
            execution = subprocess.run(
                [
                    sys.executable,
                    str(program),
                    "--task",
                    str(task_path),
                    "--output",
                    str(output_path),
                ],
                cwd=program.parent,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=self.timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            results[ValidationLevel.OUTPUT] = ValidationResult(
                ValidationLevel.OUTPUT, False, "artifact execution timed out"
            )
            return self._ordered(task, results)
        if execution.returncode != 0:
            results[ValidationLevel.OUTPUT] = ValidationResult(
                ValidationLevel.OUTPUT,
                False,
                "artifact execution failed",
                {"returncode": execution.returncode, "output": execution.stdout[-1000:]},
            )
            return self._ordered(task, results)

        output_result, payload = self._output_check(task, output_path)
        results[ValidationLevel.OUTPUT] = output_result
        if ValidationLevel.MEASUREMENT in task.validation_levels:
            results[ValidationLevel.MEASUREMENT] = self._measurement_check(
                task, payload
            )
        return self._ordered(task, results)

    @staticmethod
    def _code_check(program: Path) -> ValidationResult:
        if not program.is_file():
            return ValidationResult(
                ValidationLevel.CODE, False, "artifact.py is missing"
            )
        try:
            compile(program.read_text(encoding="utf-8"), str(program), "exec")
        except SyntaxError as error:
            return ValidationResult(
                ValidationLevel.CODE,
                False,
                "artifact.py does not compile",
                {"error": str(error)},
            )
        return ValidationResult(ValidationLevel.CODE, True, "artifact.py compiles")

    @staticmethod
    def _data_check(task_path: Path) -> ValidationResult:
        try:
            payload = json.loads(task_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            return ValidationResult(
                ValidationLevel.DATA,
                False,
                "task input is unavailable or invalid",
                {"error": str(error)},
            )
        required = {"task_id", "gap", "expected_artifact", "context"}
        missing = sorted(required.difference(payload))
        batch = payload.get("context", {}).get("batch", {})
        data_path = batch.get("data_path") if isinstance(batch, dict) else None
        unavailable_path = bool(data_path) and not Path(data_path).is_file()
        passed = not missing and not unavailable_path
        details = {"missing": missing}
        if data_path:
            details.update(
                {
                    "data_path": data_path,
                    "data_path_available": not unavailable_path,
                }
            )
        return ValidationResult(
            ValidationLevel.DATA,
            passed,
            "task input contract and referenced data are available"
            if passed
            else "task input or referenced data is unavailable",
            details,
        )

    @staticmethod
    def _output_check(
        task: CodingTask, output_path: Path
    ) -> tuple[ValidationResult, dict]:
        try:
            payload = json.loads(output_path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("artifact output must be a JSON object")
        except (OSError, ValueError) as error:
            return (
                ValidationResult(
                    ValidationLevel.OUTPUT,
                    False,
                    "artifact output is unavailable or invalid",
                    {"error": str(error)},
                ),
                {},
            )
        expected = {
            "status": "ok",
            "task_id": task.task_id,
            "artifact_type": task.expected_artifact.value,
        }
        mismatches = {
            key: {"expected": value, "observed": payload.get(key)}
            for key, value in expected.items()
            if payload.get(key) != value
        }
        if not isinstance(payload.get("evidence_refs"), list):
            mismatches["evidence_refs"] = {
                "expected": "list",
                "observed": type(payload.get("evidence_refs")).__name__,
            }
        return (
            ValidationResult(
                ValidationLevel.OUTPUT,
                not mismatches,
                "artifact output matches its contract"
                if not mismatches
                else "artifact output violates its contract",
                {"mismatches": mismatches},
            ),
            payload,
        )

    @staticmethod
    def _measurement_check(
        task: CodingTask, payload: dict
    ) -> ValidationResult:
        evidence_refs = payload.get("evidence_refs")
        available = set(task.gap.evidence)
        referenced = (
            set(evidence_refs)
            if isinstance(evidence_refs, list) and all(isinstance(x, str) for x in evidence_refs)
            else set()
        )
        unknown = sorted(referenced.difference(available))
        passed = bool(referenced) and not unknown
        return ValidationResult(
            ValidationLevel.MEASUREMENT,
            passed,
            "artifact references measurement fields supplied by the task"
            if passed
            else "artifact does not reference valid task measurement fields",
            {
                "evidence_refs": evidence_refs,
                "available_evidence": sorted(available),
                "unknown_evidence_refs": unknown,
            },
        )

    @staticmethod
    def _ordered(
        task: CodingTask,
        results: dict[ValidationLevel, ValidationResult],
    ) -> list[ValidationResult]:
        return [results[level] for level in task.validation_levels if level in results]
