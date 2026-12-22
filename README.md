<div align="center">

# StarCodex

**A Dynamic Coding Harness for Automated Maintenance of Starlink Measurement Analysis**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MIT License](https://img.shields.io/badge/License-MIT-2E8B57)](LICENSE)
[![Tests](https://github.com/luopeng69131/StarCodex/actions/workflows/tests.yml/badge.svg)](https://github.com/luopeng69131/StarCodex/actions/workflows/tests.yml)

English · [简体中文](README.zh-CN.md)

[Simulator](docs/SIMULATOR.md) · [Data preparation](docs/DATASET.md) · [Method core](docs/ARCHITECTURE.md)

<img src="assets/measurement-to-report.png" width="100%" alt="StarCodex recovers a missed throughput-overestimation interval and reuses the corrected diagnostic on later batches">

<sub>A missing forecast event becomes visible after repair. The same diagnostic carries forward to later measurements.</sub>

</div>

## Why StarCodex?

A throughput forecast can stay high just as Starlink capacity drops. The resulting forecast error matters for video streaming, and a reporting program that drops history at a storage boundary may miss the entire event. As measurements arrive, researchers need to keep existing reports running, check new analytical behavior, and carry verified repairs forward.

StarCodex models this as two concurrent activities: scheduled reports use the active program, while a gap triggers maintenance. A coding task supplies the reporting rule and measurement evidence. The harness checks the candidate and adopts it for still-due reports and future batches.

<p align="center">
  <img src="assets/framework.png" width="94%" alt="Parallel paths for report generation and gap-triggered maintenance, joined by validation and artifact adoption">
  <br><sub>Report delivery and program maintenance share an active analysis state.</sub>
</p>

## Run the simulator

The discrete-event simulator models the **measurement-analysis workload**: batch arrivals, report deadlines, candidate attempts, validation, and program reuse. Give it one-second throughput CSVs and a JSON scenario. It returns a timeline of missing or corrected reports, accepted versions, and correctness on later batches. Simulated time advances directly between events. The example runs locally with Python 3.10+ and uses deterministic candidate programs.

~~~bash
git clone https://github.com/luopeng69131/StarCodex.git
cd StarCodex
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .

starcodex simulate --scenario examples/simulator/scenario.json --output outputs/report.json
~~~

The first candidate fails validation; the second is accepted at **8 simulated seconds**. The repaired program recovers a forecast event spanning two segments, delivers **9/9** correct reports on time, and passes **1/1** held-out batch. The complete timeline, program adoptions, and held-out outputs are in `outputs/report.json`.

| Change in the scenario | What it lets you study |
| --- | --- |
| Batch release times and dependent reports per batch | Report load and overlap with maintenance |
| Report deadline, duration, and repair budget | Which reports a repair can recover in time |
| Candidate order and simulated attempt duration | Validation failures, retries, and reuse |
| History, forecast window, duration, capacity cap, and ratio | Which throughput-overestimation events qualify |

Try a 6-second report deadline: the first batch expires before adoption, leaving **7/9** correct reports on time. See the [scenario specification and Python API](docs/SIMULATOR.md) to use your own reporting programs.

## Work with your measurements

Start with the [StarNet release](https://github.com/ConnectedSystemsLab/StarNet) for measured throughput and latency or use your own one-second throughput CSVs. [Data preparation](docs/DATASET.md) shows how to convert a StarNet log into simulator input, preserve missing seconds, and inspect archive-level coverage. The walkthrough CSVs are synthetic.

## Explore the method core

The [architecture guide](docs/ARCHITECTURE.md) maps gap detection, structured tasks, coding backends, validation, and Artifact Memory to the Python modules. Run the task/validation workflow locally with:

~~~bash
starcodex demo --workspace outputs/harness
~~~

Extend the harness with your own backend or connect an authenticated [Codex CLI](https://github.com/openai/codex). The [architecture guide](docs/ARCHITECTURE.md) describes the artifact interface and how to run generated code in a controlled workspace.

## License

[MIT](LICENSE) for the project code and documentation. The figures are StarCodex project illustrations; upstream measurement datasets are available from their respective maintainers.
