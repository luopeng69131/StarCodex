"""Convert a single StarNet throughput log to timestamp-preserving simulator input."""

import csv
import io
import math
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .starnet import NETWORK_RE


def convert_trace(
    archive: str | Path, member: str, output: str | Path, *,
    segment_seconds: int, run_id: str,
) -> int:
    if segment_seconds < 1 or not run_id.strip():
        raise ValueError("use a positive segment duration and a nonempty run ID")
    seconds = defaultdict(lambda: [0.0, 0])
    with zipfile.ZipFile(archive) as bundle, bundle.open(member) as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8", errors="replace"):
            match = NETWORK_RE.match(line.strip())
            if not match or match["kind"] != "TP":
                continue
            rate = float(match["value"])
            if not math.isfinite(rate) or rate < 0:
                continue
            time = datetime.fromisoformat(match["timestamp"]).replace(microsecond=0)
            seconds[time][0] += rate
            seconds[time][1] += 1
    if not seconds:
        raise ValueError("the selected member contains no valid throughput records")
    origin = min(seconds)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("run_id", "second", "segment_id", "throughput_mbps"))
        for time, (total, count) in sorted(seconds.items()):
            second = int((time - origin).total_seconds())
            writer.writerow((run_id, second, f"s{second // segment_seconds}", total / count))
    return len(seconds)
