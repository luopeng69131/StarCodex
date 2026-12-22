"""Forecast-overestimation diagnostic used by the report simulator."""

from collections import defaultdict, deque
from dataclasses import dataclass
from statistics import mean


@dataclass(frozen=True, order=True)
class Sample:
    run_id: str
    second: int
    segment_id: str
    throughput_mbps: float


@dataclass(frozen=True)
class Rule:
    history_s: int = 4
    window_s: int = 2
    min_windows: int = 2
    capacity_mbps: float = 20.0
    ratio: float = 1.5


@dataclass(frozen=True, order=True)
class Event:
    run_id: str
    start_s: int
    end_s: int


def _runs(samples):
    runs = defaultdict(list)
    for sample in samples:
        runs[sample.run_id].append(sample)
    return runs


def reference(samples: tuple[Sample, ...], rule: Rule) -> tuple[Event, ...]:
    """Independent reference: evaluate complete windows by timestamp lookup."""
    events = []
    for run, values in _runs(samples).items():
        rates = {s.second: s.throughput_mbps for s in values}
        origin = min(rates)
        positive = []
        for start in sorted(rates):
            if start < origin + rule.history_s or (start - origin - rule.history_s) % rule.window_s:
                continue
            try:
                forecast = mean(rates[t] for t in range(start - rule.history_s, start))
                actual = mean(rates[t] for t in range(start, start + rule.window_s))
            except KeyError:
                continue
            if actual < rule.capacity_mbps and forecast > rule.ratio * max(actual, 0.001):
                positive.append(start)
        start = end = None
        for t in positive:
            if t != end:
                if start is not None and end - start >= rule.min_windows * rule.window_s:
                    events.append(Event(run, start, end))
                start = t
            end = t + rule.window_s
        if start is not None and end - start >= rule.min_windows * rule.window_s:
            events.append(Event(run, start, end))
    return tuple(sorted(events))


def _diagnose(samples, rule, reset_at_segment):
    events = []
    width = rule.history_s + rule.window_s
    for run, values in _runs(samples).items():
        ordered = sorted(values)
        origin = ordered[0].second
        block = deque(maxlen=width)
        start = end = None
        for sample in ordered:
            if block and (
                sample.second != block[-1].second + 1
                or (reset_at_segment and sample.segment_id != block[-1].segment_id)
            ):
                if reset_at_segment and start is not None:
                    if end - start >= rule.min_windows * rule.window_s:
                        events.append(Event(run, start, end))
                    start = end = None
                block.clear()
            block.append(sample)
            t = sample.second - rule.window_s + 1
            if len(block) != width or (t - origin - rule.history_s) % rule.window_s:
                continue
            window = list(block)
            forecast = mean(s.throughput_mbps for s in window[:rule.history_s])
            actual = mean(s.throughput_mbps for s in window[rule.history_s:])
            if actual >= rule.capacity_mbps or forecast <= rule.ratio * max(actual, 0.001):
                continue
            if t != end:
                if start is not None and end - start >= rule.min_windows * rule.window_s:
                    events.append(Event(run, start, end))
                start = t
            end = t + rule.window_s
        if start is not None and end - start >= rule.min_windows * rule.window_s:
            events.append(Event(run, start, end))
    return tuple(sorted(events))


def starter(samples: tuple[Sample, ...], rule: Rule) -> tuple[Event, ...]:
    return _diagnose(samples, rule, reset_at_segment=True)


def repaired(samples: tuple[Sample, ...], rule: Rule) -> tuple[Event, ...]:
    return _diagnose(samples, rule, reset_at_segment=False)
