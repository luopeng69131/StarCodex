"""Persistent Artifact Memory."""

from __future__ import annotations

import json
from pathlib import Path

from .models import ArtifactRecord, CodingTask, to_jsonable


class ArtifactMemory:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, task: CodingTask, artifact: ArtifactRecord) -> None:
        record = {
            "task": to_jsonable(task),
            "artifact": to_jsonable(artifact),
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def records(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [
            json.loads(line)
            for line in self.path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
