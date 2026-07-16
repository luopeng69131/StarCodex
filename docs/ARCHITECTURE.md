# Architecture

StarCodex separates dynamic program generation from artifact acceptance. The
reference implementation is intentionally compact so each transition can be
inspected.

## Core Contracts

- `MeasurementBatch`: one newly available data batch and compact evidence.
- `AnalysisState`: processed batches and previously accepted knowledge.
- `AnalysisGap`: a missing analysis capability supported by batch evidence.
- `CodingTask`: the selected gap, context, expected artifact type, and checks.
- `ArtifactRecord`: one candidate program and its output location.
- `ValidationResult`: the outcome of one validation level.

## Processing Path

`GapDetector` compares a batch with `AnalysisState`. `TaskBuilder` maps each
selected gap to an artifact contract. A `CodingBackend` generates `artifact.py`;
the public package provides both a deterministic demo backend and a Codex CLI
backend. `ArtifactValidator` compiles and executes the program, then checks its
input contract, referenced data path, measurement-evidence references, and
structured output. Failed checks are
returned to the backend for repair. Accepted records are appended to Artifact
Memory, and the state is persisted for the next batch.

## Extension Points

The public interfaces are small by design:

- replace `GapDetector` to introduce domain-specific gap evidence;
- implement `CodingBackend` to connect another coding harness;
- extend `ArtifactValidator` with domain checks or isolated execution;
- add artifact-specific schemas to `TaskBuilder`;
- map accepted outputs into a project-specific experiment pipeline.

The generated task workspace is the audit boundary. It contains the task JSON,
artifact contract, generated program, execution output, validation feedback, and
Codex run record.
