<div align="center">

# StarCodex

### Dynamic Coding for Starlink Measurement Analysis and Experiment Automation

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-2E8B57.svg)](LICENSE)
[![Tests](https://github.com/luopeng69131/StarCodex/actions/workflows/tests.yml/badge.svg)](https://github.com/luopeng69131/StarCodex/actions/workflows/tests.yml)
[![Dataset](https://img.shields.io/badge/Data-StarNet-0B7285)](https://github.com/ConnectedSystemsLab/StarNet)

[English](README.md) | [简体中文](README_CN.md)

</div>

<p align="center">
  <img src="assets/starcodex_concept.png" width="92%" alt="StarCodex concept">
</p>

## Overview

StarCodex is a dynamic coding harness for turning newly available Starlink
measurements into executable and validated analysis artifacts. It detects gaps
in the current analysis state, formulates a bounded coding task, asks Codex to
generate or repair an analysis program, and accepts the resulting artifact only
after layered validation.

The public release focuses on the reusable method path:

- state-aware analysis-gap detection;
- structured coding-task construction;
- Codex CLI generation and repair;
- code, data, measurement, and output validation;
- persistent Artifact Memory; and
- streaming preparation of fixed-duration segments from StarNet archives.

## Workflow

<p align="center">
  <img src="assets/starcodex_framework.png" width="94%" alt="StarCodex framework">
</p>

For each measurement batch, StarCodex follows five steps:

1. **Detect** missing data, profile, feature, failure, or experiment analysis.
2. **Formulate** the selected gap as a structured coding task and artifact contract.
3. **Generate** an executable analysis program with Codex.
4. **Validate and repair** the program using explicit validation feedback.
5. **Commit** accepted artifacts to Artifact Memory and update the analysis state.

## Installation

```bash
git clone https://github.com/luopeng69131/StarCodex.git
cd StarCodex
python -m pip install -e .
```

StarCodex requires Python 3.10 or later. The reference package has no mandatory
third-party Python dependencies.

## Quick Start

### 1. Run the complete workflow locally

The deterministic demo backend exercises task construction, artifact execution,
validation, state update, and Artifact Memory without requiring an LLM account.

```bash
starcodex demo --workspace outputs/demo
```

### 2. Run with Codex

Install and authenticate the [Codex CLI](https://github.com/openai/codex), then run:

```bash
starcodex run \
  --batch examples/demo_batch.json \
  --workspace outputs/codex \
  --backend codex \
  --reasoning-effort high
```

The generated program, validation feedback, accepted output, and state changes
remain in the selected workspace for inspection.

### 3. Prepare StarNet measurements

The dataset is not redistributed in this repository. Obtain the public data by
following the instructions in the
[ConnectedSystemsLab/StarNet](https://github.com/ConnectedSystemsLab/StarNet)
repository, place the downloaded ZIP archives in one directory, and run:

```bash
starcodex prepare-starnet \
  --data-root /path/to/starnet-archives \
  --output outputs/starnet
```

The processor streams the archives and exports:

- `valid_segments.csv`: valid fixed-duration measurement segments and summaries;
- `processing_audit.json`: archive, run, rejection, and region counts.

The default protocol uses 10-minute segments with at least 300 throughput and
300 latency samples. See [Dataset Protocol](docs/DATASET.md) for the exact logic.

## Repository Layout

```text
StarCodex/
├── src/starcodex/          # Core harness and data processor
├── examples/               # Minimal measurement-batch input
├── tests/                  # Contract and workflow tests
├── docs/                   # Architecture, data, and release scope
├── assets/                 # Paper concept and framework figures
└── .github/workflows/      # Continuous integration
```

## Reproducibility Scope

This repository publishes the method skeleton and the measurement-processing
protocol needed to inspect, extend, and test the StarCodex workflow. Dataset
archives, credentials, generated workspaces, and paper-specific experiment
orchestration are intentionally not distributed. The stable public contracts
and release boundaries are documented in [Release Scope](docs/RELEASE_SCOPE.md).

Generated analysis programs are executable code. Review their task workspace
and run them in an appropriately isolated environment when processing untrusted
inputs.

## Citation

```bibtex
@article{luo2026starcodex,
  title   = {StarCodex: Dynamic Coding for Starlink Measurement Analysis and Experiment Automation},
  author  = {Luo, Pengcheng and others},
  year    = {2026},
  note    = {Manuscript under review}
}
```

## Acknowledgements

StarCodex uses measurements released by the
[StarNet](https://github.com/ConnectedSystemsLab/StarNet) project. Please cite
the original StarNet work when using its dataset.
