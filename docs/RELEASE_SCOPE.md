# Public Release Scope

This repository is the minimal public reference implementation of StarCodex.
Its purpose is to make the method path readable, executable, and extensible
without presenting paper-specific experiment choices as universal software
defaults.

## Included

- shared data, gap, task, artifact, and validation contracts;
- state-aware gap detection and prioritization;
- Codex CLI generation and repair backend;
- layered artifact validation and Artifact Memory;
- command-line examples and automated tests;
- the StarNet fixed-duration measurement-processing protocol.

## Not Distributed

- StarNet dataset archives or derived paper datasets;
- credentials, Codex sessions, prompts containing local context, or run logs;
- manuscript-specific baseline implementations and plotting scripts;
- tuned experiment thresholds, fixed result tables, or generated workspaces;
- paper source files and submission materials.

These exclusions keep the public code tied to stable method contracts. Experiment
replication can build on the exported segment protocol and plug project-specific
analysis tasks, validators, and downstream evaluators into the same interfaces.

## Security Boundary

The Codex backend writes generated code to a dedicated task directory, but the
reference validator executes that code with the permissions of the current
Python process. Inspect generated code and use an isolated environment for
untrusted data or task inputs. Authentication material is neither read by the
package nor stored in Artifact Memory.
