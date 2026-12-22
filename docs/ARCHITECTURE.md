# Method core

The [discrete-event simulator](SIMULATOR.md) connects scheduled report
delivery, reference checks, accepted programs, and reuse in an executable
scenario. The modules below expose the dynamic coding harness separately,
so you can supply your own task context and validation criteria.

StarCodex separates dynamic program generation from artifact acceptance. The
architecture exposes each transition from measurement evidence to an accepted
analysis artifact.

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
the package provides both a deterministic demo backend and a Codex CLI
backend. `ArtifactValidator` compiles and executes the program, then checks its
input contract, referenced data path, measurement-evidence references, and
structured output. Failed checks are returned to the backend for repair.
Accepted records are appended to Artifact Memory, and the state is persisted
for the next batch.

## Extension Points

The following interfaces support extension:

- replace `GapDetector` to introduce domain-specific gap evidence;
- implement `CodingBackend` to connect another coding harness;
- extend `ArtifactValidator` with domain checks or isolated execution;
- add artifact-specific schemas to `TaskBuilder`;
- map accepted outputs into a project-specific experiment pipeline.

The generated task workspace contains the task JSON,
artifact contract, generated program, execution output, validation feedback, and
Codex run record.

Install and authenticate the [Codex CLI](https://github.com/openai/codex) to
use the optional backend:

~~~bash
starcodex run --batch examples/demo_batch.json --workspace outputs/codex --backend codex
~~~

The CLI backend writes a task bundle and asks Codex for a program following
the artifact contract. The local validator runs the resulting Python as a
subprocess. Review candidate code and use an isolated, low-privilege work
environment for generated programs; the output checks assess report structure
and evidence references. For numerical validation, implement a report-specific
reference check as in the simulator.
