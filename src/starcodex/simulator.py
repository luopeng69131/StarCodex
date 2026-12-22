"""Discrete-event simulation of reporting and program maintenance."""

from __future__ import annotations

import csv
import heapq
import itertools
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from .forecast import Event, Rule, Sample, reference, repaired, starter

Program = Callable[[tuple[Sample, ...], Rule], tuple[Event, ...]]


@dataclass(frozen=True)
class Attempt:
    duration_s: float
    program: str


@dataclass(frozen=True)
class Batch:
    batch_id: str
    samples: tuple[Sample, ...]
    release_s: float = 0


@dataclass(frozen=True)
class Scenario:
    batches: tuple[Batch, ...]
    held_out: tuple[Batch, ...]
    rule: Rule
    report_deadline_s: float
    repair_budget_s: float
    report_duration_s: float
    dependent_reports: int
    attempts: tuple[Attempt, ...]


def _number(value, name, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"{name} must be finite and {'positive' if positive else 'nonnegative'}")
    return value


def _integer(value, name):
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def read_batch_csv(path: Path) -> tuple[Sample, ...]:
    """Read one-second throughput rows with explicit run and segment identity."""
    rows = []
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"run_id", "second", "segment_id", "throughput_mbps"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: expected columns {', '.join(sorted(required))}")
        for row in reader:
            try:
                run = row["run_id"].strip()
                segment = row["segment_id"].strip()
                second = int(row["second"])
                rate = float(row["throughput_mbps"])
            except (AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"{path}:{reader.line_num}: invalid measurement") from error
            if not run or not segment or second < 0 or not math.isfinite(rate) or rate < 0:
                raise ValueError(f"{path}:{reader.line_num}: invalid measurement")
            key = run, second
            if key in seen:
                raise ValueError(f"{path}:{reader.line_num}: duplicate run/second {key}")
            seen.add(key)
            rows.append(Sample(run, second, segment, rate))
    if not rows:
        raise ValueError(f"{path}: no measurements")
    return tuple(sorted(rows))


def load_scenario(path: str | Path) -> Scenario:
    path = Path(path)
    with path.open(encoding="utf-8") as stream:
        cfg = json.load(stream)
    rule = Rule(**cfg.get("rule", {}))
    for name in ("history_s", "window_s", "min_windows"):
        _integer(getattr(rule, name), name)
    _number(rule.capacity_mbps, "capacity_mbps", positive=True)
    if _number(rule.ratio, "ratio") < 1:
        raise ValueError("ratio must be at least one")

    def load(rows, live):
        return tuple(
            Batch(
                row["id"], read_batch_csv(path.parent / row["csv"]),
                _number(row["release_s"], "release_s") if live else 0,
            )
            for row in rows
        )

    batches = load(cfg["batches"], live=True)
    held_out = load(cfg.get("held_out", []), live=False)
    ids = [b.batch_id for b in (*batches, *held_out)]
    if not batches or any(not isinstance(i, str) or not i.strip() for i in ids):
        raise ValueError("at least one live batch and nonempty string IDs are required")
    if len(set(ids)) != len(ids):
        raise ValueError("batch IDs must be unique")
    return Scenario(
        tuple(sorted(batches, key=lambda b: b.release_s)), held_out, rule,
        _number(cfg["report_deadline_s"], "report_deadline_s", positive=True),
        _number(cfg["repair_budget_s"], "repair_budget_s", positive=True),
        _number(cfg.get("report_duration_s", 1), "report_duration_s"),
        _integer(cfg.get("dependent_reports", 1), "dependent_reports"),
        tuple(
            Attempt(_number(a["duration_s"], "duration_s"), a["program"])
            for a in cfg.get("attempts", [])
        ),
    )


def simulate(scenario: Scenario, programs: dict[str, Program] | None = None) -> dict:
    """Run a scenario without sleeping; other candidates may be registered by name."""
    pool = {"starter": starter, "repaired": repaired, "empty": lambda samples, rule: ()}
    if programs:
        if "starter" in programs:
            raise ValueError("starter is reserved for the initial program")
        pool.update(programs)
    for attempt in scenario.attempts:
        if not isinstance(attempt.program, str) or attempt.program not in pool:
            raise ValueError(f"unknown candidate program: {attempt.program}")
    expect = {}
    delivered = set()
    accepted = []
    trace = []
    queue = []
    serial = itertools.count()
    batches = {}
    checked = set()
    active = "starter"
    trigger = None
    started = None
    index = 0

    def schedule(time, priority, kind, batch, program=None):
        heapq.heappush(queue, (time, priority, next(serial), kind, batch, program))

    def note(time, kind, batch, **extra):
        trace.append({"time_s": time, "kind": kind, "batch_id": batch, **extra})

    def evaluate(program, batch):
        try:
            result = tuple(sorted(pool[program](batch.samples, scenario.rule)))
            if not all(isinstance(event, Event) for event in result):
                raise TypeError("candidate must return Event records")
            return result, None
        except Exception as error:
            return None, type(error).__name__

    def submit(time):
        if index == len(scenario.attempts):
            note(time, "repair_exhausted", trigger.batch_id)
            return
        candidate = scenario.attempts[index]
        finish = time + candidate.duration_s
        if finish > started + scenario.repair_budget_s:
            note(time, "repair_budget_exceeded", trigger.batch_id, program=candidate.program)
            return
        note(time, "candidate_started", trigger.batch_id, program=candidate.program)
        schedule(finish, 1, "validation", trigger, candidate.program)

    for batch in scenario.batches:
        schedule(batch.release_s, 2, "release", batch)
    while queue:
        time, _, _, kind, batch, program = heapq.heappop(queue)
        bid = batch.batch_id
        if kind == "release":
            batches[bid] = batch
            expect[bid] = reference(batch.samples, scenario.rule)
            note(time, "batch_released", bid, program=active,
                 reference_events=[asdict(e) for e in expect[bid]])
            finish = time + scenario.report_duration_s
            schedule(finish, 0, "dependent_report", batch, active)
            schedule(finish, 0, "independent_report", batch)
            observed, error = evaluate(active, batch)
            if observed == expect[bid]:
                checked.add(bid)
            else:
                note(time, "analysis_gap", bid, program=active, error=error)
                if trigger is None:
                    trigger = batch
                    started = time
                    submit(time)
        elif kind == "validation":
            # Use released inputs only. Previously correct reports act as regression checks.
            cases = {bid, *checked}
            failures = [key for key in sorted(cases)
                        if evaluate(program, batches[key])[0] != expect[key]]
            note(time, "validation", bid, program=program, passed=not failures, failed_batches=failures)
            index += 1
            if failures:
                submit(time)
                continue
            active = program
            checked.add(bid)
            accepted.append({"time_s": time, "batch_id": bid, "program": program})
            note(time, "program_adopted", bid, program=program)
            for previous in batches.values():
                finish = time + scenario.report_duration_s
                if (previous.batch_id, "dependent_report") not in delivered and finish <= (
                    previous.release_s + scenario.report_deadline_s
                ):
                    schedule(finish, 0, "dependent_report", previous, active)
        else:
            if kind == "independent_report":
                observed, error, correct = None, None, True
            else:
                observed, error = evaluate(program, batch)
                correct = observed == expect[bid]
            on_time = time <= batch.release_s + scenario.report_deadline_s
            if correct and on_time:
                delivered.add((bid, kind))
            note(time, kind, bid, program=program, correct=correct, on_time=on_time,
                 events=[asdict(e) for e in observed] if observed is not None else None,
                 error=error)

    held_out = []
    for batch in scenario.held_out:
        observed, error = evaluate(active, batch)
        expected = reference(batch.samples, scenario.rule)
        held_out.append({"batch_id": batch.batch_id, "program": active,
                         "correct": observed == expected, "error": error,
                         "events": [asdict(e) for e in observed] if observed is not None else None,
                         "reference_events": [asdict(e) for e in expected]})
    required = len(batches) * (1 + scenario.dependent_reports)
    timely = sum(scenario.dependent_reports if kind == "dependent_report" else 1
                 for _, kind in delivered)
    return {
        "summary": {"live_batches": len(batches), "required_reports": required,
                    "correct_on_time": timely, "analysis_loss_pct": 100 * (required - timely) / required,
                    "fix_time_s": accepted[0]["time_s"] - started if accepted else None,
                    "accepted_program": accepted[-1]["program"] if accepted else None,
                    "held_out_correct": sum(r["correct"] for r in held_out),
                    "held_out_total": len(held_out)},
        "events": trace,
        "artifact_memory": accepted,
        "held_out": held_out,
    }
