# Measurement-analysis simulator

The simulator uses a virtual clock to model a small maintenance workload:
one active diagnostic, one repair episode, and a stream of released measurement
batches. The installed Python package includes a segment-reset starter, a
history-preserving repair, and an empty-report candidate to demonstrate feedback.
The report scheduler and forecast-report rule are independent of any model
service. All attempt and report durations are scenario inputs.

## Input

Each CSV is one analysis batch and can contain one or more runs. A row records a
single observed second: `run_id,second,segment_id,throughput_mbps`. Seconds are
nonnegative integers relative to a run; within a batch, a run/second pair occurs
once. Use different segment IDs to represent storage boundaries in a run.
Missing seconds are represented by absent rows. To test a boundary, include
the relevant observations from both sides in the same batch. The simulator
maintains the **program version** across batch arrivals; each batch supplies its
own analysis input.

The default [scenario](../examples/simulator/scenario.json) shows all settings:

| Field | Meaning |
| --- | --- |
| `batches` | Released batch IDs, release times in seconds, and CSV paths relative to the scenario JSON. |
| `held_out` | Batch IDs and paths for evaluation after the live workload. |
| `report_deadline_s` | Deadline relative to a batch's release, inclusive. |
| `report_duration_s` | Simulated cost to produce a report, from release or adoption. |
| `dependent_reports` | Number of required reports sharing the diagnostic per batch. Each batch also has one independent control report with the same configurable duration. |
| `repair_budget_s` | Time available from the first detected gap to adoption. |
| `attempts` | Ordered candidates, each with a program name and a simulated duration. An empty list leaves the starter in place. |
| `rule` | History length, non-overlapping forecast window length, minimum consecutive flagged windows, measured capacity cap, and forecast-to-capacity ratio. |

The forecast uses the preceding `history_s` seconds. A window qualifies when
its observed mean is below `capacity_mbps` and the forecast exceeds `ratio`
times the observed mean (with a floor of 0.001 Mbps for the ratio). Complete
consecutive windows form a single half-open event interval. The grid is anchored
to the first observed second of each run; the shared timestamp grid is preserved
across segments. Both the history and forecast horizon must have valid observations.

## Evaluation

At release, the scheduler runs the active version and checks its event list
against a timestamp-based reference. A discrepancy opens the maintenance
episode. Each candidate is checked on the triggering batch and the already
released batches where a correct output has been established. The first passing
candidate takes over, and still-due reports are retried if their simulated
completion can meet the deadline. Reports for later batches use the active
version. Held-out batches score that version after the live stream.

The CLI writes a JSON file with:

- `summary`: required reports, correct on-time reports, percent analysis loss,
  elapsed fix time (null if the repair is unresolved), and held-out counts;
- `events`: ordered releases, reference events, checks, adoption, and delivery
  attempts, including event intervals and whether each report was on time;
- `artifact_memory`: adoption records;
- `held_out`: predicted and reference events for each held-out batch.

Each required report counts once. A wrong first delivery does not count as a
loss if it is replaced by a correct delivery within the deadline. Report events
for the dependent group represent all of its identically timed reports.

## Python API

~~~python
from dataclasses import replace

from starcodex.forecast import repaired
from starcodex.simulator import Attempt, load_scenario, simulate

scenario = load_scenario("examples/simulator/scenario.json")
scenario = replace(scenario, attempts=(Attempt(5, "my_diagnostic"),))
result = simulate(scenario, programs={"my_diagnostic": repaired})
print(result["summary"])
~~~

Register a callable and set an attempt's `program` to that name to test it.
The function receives a tuple of `Sample` records and a `Rule`, and returns
`Event(run_id, start_s, end_s)` records. Use deterministic, trusted local
implementations to keep scenario comparisons repeatable. Code-generation
providers connect through the separate [method core](ARCHITECTURE.md).
