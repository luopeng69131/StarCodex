import csv
import json
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from starcodex.data import StarNetProcessor


class StarNetProcessorTest(unittest.TestCase):
    def test_builds_valid_duration_mapped_segment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "data_osn.zip"
            start = datetime(2026, 1, 1, 0, 0, 0)
            lines = []
            for second in range(601):
                timestamp = start + timedelta(seconds=second)
                stamp = timestamp.strftime("%Y-%m-%d %H:%M:%S")
                lines.append(f"{stamp} TP: {50 + second % 10}")
                lines.append(f"{stamp} Lt: {30 + second % 5}")
            satellites = "\n".join(
                [
                    "[Candidate 0] SAT-A, x",
                    "[Candidate 0] SAT-B, x",
                    "[Candidate 0] SAT-B, x",
                    "[Candidate 0] SAT-C, x",
                ]
            )
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr("run-001/network_measurements.log", "\n".join(lines))
                handle.writestr("run-001/sat_measurements.log", satellites)

            output = root / "output"
            summary = StarNetProcessor().process(root, output)
            self.assertEqual(summary["valid_segments"], 1)
            self.assertEqual(summary["regions"], {"OSN": 1})

            with (output / "valid_segments.csv").open(
                newline="", encoding="utf-8"
            ) as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 1)
            # Both measurements at t=0 and t=600 belong to the complete run.
            self.assertEqual(rows[0]["throughput_samples"], "601")
            self.assertEqual(rows[0]["latency_samples"], "601")
            self.assertEqual(rows[0]["run_handover_changes"], "2")

            audit = json.loads(
                (output / "processing_audit.json").read_text(encoding="utf-8")
            )
            self.assertEqual(audit["runs_seen"], 1)
            self.assertEqual(audit["run_audit"][0]["status"], "processed")


if __name__ == "__main__":
    unittest.main()
