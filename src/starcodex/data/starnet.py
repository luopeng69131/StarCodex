"""Build valid fixed-duration measurement segments from StarNet zip archives."""

from __future__ import annotations

import csv
import io
import json
import re
import statistics
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable


NETWORK_RE = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?) "
    r"(?P<kind>TP|Lt): (?P<value>[-+]?\d+(?:\.\d+)?)"
)
SATELLITE_RE = re.compile(r"^\[Candidate 0\]\s+([^,]+),")


@dataclass
class SegmentRecord:
    archive: str
    region: str
    source_run: str
    segment_index: int
    segment_start_utc: str
    duration_s: int
    throughput_samples: int
    latency_samples: int
    throughput_mean_mbps: float
    throughput_p05_mbps: float
    throughput_p50_mbps: float
    throughput_p95_mbps: float
    latency_mean_ms: float
    latency_p95_ms: float
    run_handover_changes: int


class StarNetProcessor:
    """Parse the public StarNet archives into valid replay-sized segments."""

    def __init__(
        self,
        segment_seconds: int = 600,
        min_throughput_samples: int = 300,
        min_latency_samples: int = 300,
    ) -> None:
        self.segment_seconds = segment_seconds
        self.min_throughput_samples = min_throughput_samples
        self.min_latency_samples = min_latency_samples

    def process(
        self, data_root: str | Path, output_dir: str | Path
    ) -> dict[str, object]:
        data_root = Path(data_root)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        archives = sorted(data_root.glob("*.zip"))
        if not archives:
            raise FileNotFoundError(
                f"no StarNet zip archives were found under {data_root}"
            )

        records: list[SegmentRecord] = []
        run_audit: list[dict[str, object]] = []
        for archive in archives:
            archive_records, archive_audit = self._process_archive(archive)
            records.extend(archive_records)
            run_audit.extend(archive_audit)

        self._write_segments(output_dir / "valid_segments.csv", records)
        summary = {
            "source": "https://github.com/ConnectedSystemsLab/StarNet",
            "archives": [archive.name for archive in archives],
            "segment_seconds": self.segment_seconds,
            "minimum_throughput_samples": self.min_throughput_samples,
            "minimum_latency_samples": self.min_latency_samples,
            "runs_seen": len(run_audit),
            "valid_segments": len(records),
            "regions": self._counts(record.region for record in records),
            "run_audit": run_audit,
        }
        (output_dir / "processing_audit.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        return summary

    def _process_archive(
        self, archive: Path
    ) -> tuple[list[SegmentRecord], list[dict[str, object]]]:
        records: list[SegmentRecord] = []
        audits: list[dict[str, object]] = []
        region = self._infer_region(archive.name)
        with zipfile.ZipFile(archive) as handle:
            names = set(handle.namelist())
            network_names = sorted(
                name for name in names if name.endswith("network_measurements.log")
            )
            for network_name in network_names:
                run_dir = network_name.rsplit("/", 1)[0]
                segment_stats, audit = self._parse_network_member(handle, network_name)
                satellite_name = f"{run_dir}/sat_measurements.log"
                handovers = (
                    self._parse_handovers_member(handle, satellite_name)
                    if satellite_name in names
                    else 0
                )
                run_records = [
                    SegmentRecord(
                        archive=archive.name,
                        region=region,
                        source_run=run_dir,
                        run_handover_changes=handovers,
                        **stats,
                    )
                    for stats in segment_stats
                ]
                audit.update(
                    {
                        "archive": archive.name,
                        "source_run": run_dir,
                        "valid_segments": len(run_records),
                    }
                )
                records.extend(run_records)
                audits.append(audit)
        return records, audits

    def _parse_network_member(
        self,
        handle: zipfile.ZipFile,
        name: str,
    ) -> tuple[list[dict[str, object]], dict[str, object]]:
        """Reproduce fixed-duration sample mapping with bounded memory."""

        first_timestamp: datetime | None = None
        last_timestamp: datetime | None = None
        throughput_samples = 0
        latency_samples = 0
        with handle.open(name) as raw:
            with io.TextIOWrapper(raw, encoding="utf-8", errors="replace") as text:
                for line in text:
                    match = NETWORK_RE.match(line.strip())
                    if not match or float(match.group("value")) < 0:
                        continue
                    timestamp = self._parse_timestamp(match.group("timestamp"))
                    if first_timestamp is None:
                        first_timestamp = timestamp
                    last_timestamp = timestamp
                    if match.group("kind") == "TP":
                        throughput_samples += 1
                    else:
                        latency_samples += 1

        if first_timestamp is None or last_timestamp is None:
            return [], {
                "status": "no_parseable_measurements",
                "candidate_windows": 0,
                "rejected_windows": 0,
                "throughput_samples": throughput_samples,
                "latency_samples": latency_samples,
            }

        duration_s = max(0.0, (last_timestamp - first_timestamp).total_seconds())
        segment_count = int(duration_s // self.segment_seconds)
        if segment_count <= 0:
            return [], {
                "status": "short_run",
                "candidate_windows": 0,
                "rejected_windows": 0,
                "throughput_samples": throughput_samples,
                "latency_samples": latency_samples,
            }

        tp_starts, tp_ends = self._sample_boundaries(
            throughput_samples, duration_s, segment_count
        )
        latency_starts, latency_ends = self._sample_boundaries(
            latency_samples, duration_s, segment_count
        )
        tp_bins: dict[int, list[float]] = {}
        latency_bins: dict[int, list[float]] = {}
        tp_seen = 0
        latency_seen = 0
        tp_segment = 0
        latency_segment = 0
        next_finalize = 0
        segments: list[dict[str, object]] = []
        rejected_windows = 0

        def finalize(index: int) -> None:
            nonlocal rejected_windows
            tp_values = tp_bins.pop(index, [])
            latency_values = latency_bins.pop(index, [])
            if (
                len(tp_values) < self.min_throughput_samples
                or len(latency_values) < self.min_latency_samples
            ):
                rejected_windows += 1
                return
            left = first_timestamp + timedelta(seconds=index * self.segment_seconds)
            segments.append(
                {
                    "segment_index": index,
                    "segment_start_utc": left.isoformat(sep=" "),
                    "duration_s": self.segment_seconds,
                    "throughput_samples": len(tp_values),
                    "latency_samples": len(latency_values),
                    "throughput_mean_mbps": round(statistics.fmean(tp_values), 4),
                    "throughput_p05_mbps": round(
                        self._percentile(tp_values, 0.05), 4
                    ),
                    "throughput_p50_mbps": round(
                        self._percentile(tp_values, 0.50), 4
                    ),
                    "throughput_p95_mbps": round(
                        self._percentile(tp_values, 0.95), 4
                    ),
                    "latency_mean_ms": round(statistics.fmean(latency_values), 4),
                    "latency_p95_ms": round(
                        self._percentile(latency_values, 0.95), 4
                    ),
                }
            )

        with handle.open(name) as raw:
            with io.TextIOWrapper(raw, encoding="utf-8", errors="replace") as text:
                for line in text:
                    match = NETWORK_RE.match(line.strip())
                    if not match:
                        continue
                    value = float(match.group("value"))
                    if value < 0:
                        continue
                    if match.group("kind") == "TP":
                        while tp_segment < segment_count and tp_seen >= tp_ends[tp_segment]:
                            tp_segment += 1
                        if (
                            tp_segment < segment_count
                            and tp_seen >= tp_starts[tp_segment]
                        ):
                            tp_bins.setdefault(tp_segment, []).append(value)
                        tp_seen += 1
                    else:
                        while (
                            latency_segment < segment_count
                            and latency_seen >= latency_ends[latency_segment]
                        ):
                            latency_segment += 1
                        if (
                            latency_segment < segment_count
                            and latency_seen >= latency_starts[latency_segment]
                        ):
                            latency_bins.setdefault(latency_segment, []).append(value)
                        latency_seen += 1

                    while (
                        next_finalize < segment_count
                        and tp_seen >= tp_ends[next_finalize]
                        and latency_seen >= latency_ends[next_finalize]
                    ):
                        finalize(next_finalize)
                        next_finalize += 1

        while next_finalize < segment_count:
            finalize(next_finalize)
            next_finalize += 1

        return segments, {
            "status": "processed",
            "candidate_windows": segment_count,
            "rejected_windows": rejected_windows,
            "throughput_samples": throughput_samples,
            "latency_samples": latency_samples,
        }

    def _sample_boundaries(
        self, sample_count: int, duration_s: float, segment_count: int
    ) -> tuple[list[int], list[int]]:
        starts = [
            int(round(index * self.segment_seconds / duration_s * sample_count))
            for index in range(segment_count)
        ]
        ends = [
            int(round((index + 1) * self.segment_seconds / duration_s * sample_count))
            for index in range(segment_count)
        ]
        return starts, ends

    @staticmethod
    def _parse_handovers_member(handle: zipfile.ZipFile, name: str) -> int:
        previous: str | None = None
        changes = 0
        with handle.open(name) as raw:
            with io.TextIOWrapper(raw, encoding="utf-8", errors="replace") as text:
                for line in text:
                    match = SATELLITE_RE.match(line.strip())
                    if match:
                        current = match.group(1)
                        if previous is not None and current != previous:
                            changes += 1
                        previous = current
        return changes

    @staticmethod
    def _parse_timestamp(value: str) -> datetime:
        format_string = "%Y-%m-%d %H:%M:%S.%f" if "." in value else "%Y-%m-%d %H:%M:%S"
        return datetime.strptime(value, format_string)

    @staticmethod
    def _infer_region(name: str) -> str:
        lowered = name.lower()
        if "osn" in lowered:
            return "OSN"
        if "victoria" in lowered or "vic" in lowered:
            return "VIC"
        if "us" in lowered or "4_26" in lowered:
            return "US"
        return "unknown"

    @staticmethod
    def _percentile(values: list[float], fraction: float) -> float:
        ordered = sorted(values)
        if not ordered:
            return 0.0
        position = (len(ordered) - 1) * fraction
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        weight = position - lower
        return ordered[lower] * (1 - weight) + ordered[upper] * weight

    @staticmethod
    def _counts(values: Iterable[str]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for value in values:
            counts[value] = counts.get(value, 0) + 1
        return counts

    @staticmethod
    def _write_segments(path: Path, records: list[SegmentRecord]) -> None:
        fieldnames = list(SegmentRecord.__dataclass_fields__)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(asdict(record) for record in records)
