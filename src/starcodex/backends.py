"""Artifact-generation backends for StarCodex."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Protocol

from .models import ArtifactRecord, CodingTask, to_jsonable


class CodingBackend(Protocol):
    def generate(self, task: CodingTask, task_dir: Path) -> ArtifactRecord:
        ...

    def repair(
        self,
        task: CodingTask,
        task_dir: Path,
        feedback: list[dict],
        attempt: int,
    ) -> ArtifactRecord:
        ...


def write_task_bundle(task: CodingTask, task_dir: Path) -> None:
    task_dir.mkdir(parents=True, exist_ok=True)
    task_json = to_jsonable(task)
    (task_dir / "task.json").write_text(
        json.dumps(task_json, indent=2), encoding="utf-8"
    )
    contract = {
        "program": "artifact.py",
        "invocation": "python artifact.py --task task.json --output artifact_output.json",
        "required_output_fields": [
            "status",
            "task_id",
            "artifact_type",
            "evidence_refs",
        ],
        "expected_artifact_type": task.expected_artifact.value,
    }
    (task_dir / "artifact_contract.json").write_text(
        json.dumps(contract, indent=2), encoding="utf-8"
    )
    (task_dir / "TASK.md").write_text(
        "\n".join(
            [
                f"# StarCodex task: {task.task_id}",
                "",
                f"Gap: `{task.gap.gap_type.value}`",
                f"Reason: {task.gap.reason}",
                f"Expected artifact: `{task.expected_artifact.value}`",
                "",
                "Implement `artifact.py` using the context in `task.json`.",
                "The program must follow `artifact_contract.json` and must base",
                "its output on the supplied measurement evidence.",
                "",
            ]
        ),
        encoding="utf-8",
    )


class DemoBackend:
    """Deterministic backend used by the runnable example and tests."""

    def generate(self, task: CodingTask, task_dir: Path) -> ArtifactRecord:
        write_task_bundle(task, task_dir)
        self._write_program(task_dir)
        return self._record(task, task_dir, attempt=0)

    def repair(
        self,
        task: CodingTask,
        task_dir: Path,
        feedback: list[dict],
        attempt: int,
    ) -> ArtifactRecord:
        (task_dir / "validation_feedback.json").write_text(
            json.dumps(feedback, indent=2), encoding="utf-8"
        )
        self._write_program(task_dir)
        return self._record(task, task_dir, attempt=attempt)

    @staticmethod
    def _write_program(task_dir: Path) -> None:
        source = '''#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--task", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
task = json.loads(Path(args.task).read_text(encoding="utf-8"))
evidence = task["gap"].get("evidence", {})
result = {
    "status": "ok",
    "task_id": task["task_id"],
    "artifact_type": task["expected_artifact"],
    "evidence_refs": sorted(evidence),
    "summary": {
        "gap_type": task["gap"]["gap_type"],
        "evidence_fields": len(evidence),
    },
}
Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
'''
        (task_dir / "artifact.py").write_text(source, encoding="utf-8")

    @staticmethod
    def _record(
        task: CodingTask, task_dir: Path, attempt: int
    ) -> ArtifactRecord:
        return ArtifactRecord(
            artifact_id=f"{task.task_id}-attempt-{attempt}",
            task_id=task.task_id,
            artifact_type=task.expected_artifact,
            program_path=str(task_dir / "artifact.py"),
            output_path=str(task_dir / "artifact_output.json"),
            attempt=attempt,
        )


class CodexCLIBackend:
    """Invoke an authenticated local Codex CLI inside a task workspace."""

    def __init__(
        self,
        model: str | None = None,
        reasoning_effort: str | None = None,
        timeout_s: int = 1800,
        binary: str = "codex",
    ) -> None:
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.timeout_s = timeout_s
        self.binary = binary

    def generate(self, task: CodingTask, task_dir: Path) -> ArtifactRecord:
        write_task_bundle(task, task_dir)
        self._run(task_dir, "Read TASK.md and implement artifact.py.", "generation")
        return self._record(task, task_dir, attempt=0)

    def repair(
        self,
        task: CodingTask,
        task_dir: Path,
        feedback: list[dict],
        attempt: int,
    ) -> ArtifactRecord:
        (task_dir / "validation_feedback.json").write_text(
            json.dumps(feedback, indent=2), encoding="utf-8"
        )
        self._run(
            task_dir,
            "Read TASK.md and validation_feedback.json, then repair artifact.py.",
            f"repair_{attempt}",
        )
        return self._record(task, task_dir, attempt=attempt)

    def _run(self, task_dir: Path, prompt: str, phase: str) -> None:
        executable = shutil.which(self.binary)
        if not executable:
            raise FileNotFoundError(
                "Codex CLI was not found. Install and authenticate Codex, or use --backend demo."
            )
        command = [
            executable,
            "exec",
            "--skip-git-repo-check",
            "--ephemeral",
            "-C",
            str(task_dir),
        ]
        if self.model:
            command.extend(["-m", self.model])
        if self.reasoning_effort:
            command.extend(
                ["-c", f'model_reasoning_effort="{self.reasoning_effort}"']
            )
        command.append(prompt)
        completed = subprocess.run(
            command,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=self.timeout_s,
            check=False,
        )
        record = {
            "phase": phase,
            "returncode": completed.returncode,
            "model": self.model,
            "reasoning_effort": self.reasoning_effort,
            "output_tail": completed.stdout[-4000:],
        }
        (task_dir / f"{phase}_codex_record.json").write_text(
            json.dumps(record, indent=2), encoding="utf-8"
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"Codex failed during {phase}:\n{completed.stdout[-2000:]}"
            )
        if not (task_dir / "artifact.py").is_file():
            raise FileNotFoundError("Codex completed without producing artifact.py")

    @staticmethod
    def _record(
        task: CodingTask, task_dir: Path, attempt: int
    ) -> ArtifactRecord:
        return ArtifactRecord(
            artifact_id=f"{task.task_id}-attempt-{attempt}",
            task_id=task.task_id,
            artifact_type=task.expected_artifact,
            program_path=str(task_dir / "artifact.py"),
            output_path=str(task_dir / "artifact_output.json"),
            attempt=attempt,
        )
