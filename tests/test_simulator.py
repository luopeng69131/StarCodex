import json
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path

from starcodex.data.trace_csv import convert_trace
from starcodex.forecast import Event, reference, repaired, starter
from starcodex.simulator import Attempt, load_scenario, read_batch_csv, simulate


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "simulator" / "scenario.json"


class SimulatorTest(unittest.TestCase):
    def setUp(self):
        self.scenario = load_scenario(EXAMPLE)

    def test_repair_and_reuse(self):
        scenario = self.scenario
        batch = scenario.batches[0]
        expected = (Event("run-a", 4, 8),)
        self.assertEqual(reference(batch.samples, scenario.rule), expected)
        self.assertEqual(starter(batch.samples, scenario.rule), ())
        self.assertEqual(repaired(batch.samples, scenario.rule), expected)

        result = simulate(scenario)
        checks = [event for event in result["events"] if event["kind"] == "validation"]
        self.assertEqual([event["passed"] for event in checks], [False, True])
        self.assertEqual(result["summary"]["fix_time_s"], 8)
        self.assertEqual(result["summary"]["correct_on_time"], 9)
        self.assertEqual(result["summary"]["held_out_correct"], 1)
        self.assertEqual(result["held_out"][0]["events"][0]["start_s"], 5)
        self.assertEqual(result["summary"]["analysis_loss_pct"], 0)

    def test_late_delivery_and_exhausted_repair(self):
        tight = simulate(replace(self.scenario, report_deadline_s=6))
        self.assertEqual(tight["summary"]["correct_on_time"], 7)
        unresolved = simulate(replace(self.scenario, repair_budget_s=7))
        self.assertIsNone(unresolved["summary"]["fix_time_s"])
        self.assertEqual(unresolved["summary"]["correct_on_time"], 5)
        self.assertEqual(unresolved["summary"]["held_out_correct"], 0)
        self.assertTrue(any(e["kind"] == "repair_budget_exceeded" for e in unresolved["events"]))

    def test_actual_missing_data_is_not_bridged(self):
        samples = tuple(s for s in self.scenario.batches[0].samples if s.second != 6)
        self.assertEqual(reference(samples, self.scenario.rule), ())
        self.assertEqual(repaired(samples, self.scenario.rule), ())

    def test_regression_check_for_custom_candidate(self):
        scenario = replace(
            self.scenario, batches=(replace(self.scenario.batches[2], release_s=0),
                                    replace(self.scenario.batches[0], release_s=1)),
            attempts=(Attempt(3, "constant"), Attempt(5, "repaired")),
        )
        result = simulate(scenario, {"constant": lambda samples, rule: (Event("run-a", 4, 8),)})
        checks = [event for event in result["events"] if event["kind"] == "validation"]
        self.assertEqual(checks[0]["failed_batches"], ["batch-3"])
        self.assertTrue(checks[1]["passed"])

    def test_duplicate_seconds_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.csv"
            path.write_text("run_id,second,segment_id,throughput_mbps\nr,0,a,3\nr,0,b,4\n")
            with self.assertRaisesRegex(ValueError, "duplicate run/second"):
                read_batch_csv(path)

    def test_scenario_validation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.json"
            path.write_text(json.dumps({"rule": {"history_s": 0}}))
            with self.assertRaisesRegex(ValueError, "history_s"):
                load_scenario(path)

    def test_converter_preserves_gaps_and_averages_samples(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            archive, output = root / "example.zip", root / "batch.csv"
            member = "run/network_measurements.log"
            with zipfile.ZipFile(archive, "w") as data:
                data.writestr(
                    member,
                    "2026-01-01 00:00:00.100 TP: 9\n"
                    "2026-01-01 00:00:00.900 TP: 11\n"
                    "2026-01-01 00:00:01 Lt: 40\n"
                    "2026-01-01 00:00:02 TP: 13\n",
                )
            self.assertEqual(convert_trace(archive, member, output, segment_seconds=2, run_id="demo"), 2)
            rows = read_batch_csv(output)
            self.assertEqual([(r.second, r.segment_id, r.throughput_mbps) for r in rows],
                             [(0, "s0", 10), (2, "s1", 13)])
