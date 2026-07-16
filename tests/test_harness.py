import json
import tempfile
import unittest
from pathlib import Path

from starcodex.backends import DemoBackend
from starcodex.harness import StarCodexHarness
from starcodex.models import MeasurementBatch


class BrokenOnceBackend(DemoBackend):
    def generate(self, task, task_dir):
        artifact = super().generate(task, task_dir)
        Path(artifact.program_path).write_text("not valid python !!!", encoding="utf-8")
        return artifact


class UnknownEvidenceBackend(DemoBackend):
    def generate(self, task, task_dir):
        artifact = super().generate(task, task_dir)
        program = Path(artifact.program_path)
        source = program.read_text(encoding="utf-8")
        program.write_text(
            source.replace(
                '"evidence_refs": sorted(evidence),',
                '"evidence_refs": ["invented_measurement"],',
            ),
            encoding="utf-8",
        )
        return artifact


class HarnessTest(unittest.TestCase):
    def test_demo_backend_accepts_validated_artifacts(self) -> None:
        batch = MeasurementBatch(
            batch_id="batch-1",
            metadata={
                "unknown_profile_ratio": 0.30,
                "unexplained_failures": 2,
                "feature_shift": True,
                "candidate_profiles": ["profile-a"],
                "candidate_features": ["feature-a"],
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            harness = StarCodexHarness(directory, DemoBackend())
            report = harness.process_batch(batch, repair_rounds=0)
            self.assertEqual(len(report["state"]["accepted_artifacts"]), 2)
            self.assertEqual(len(harness.memory.records()), 2)
            self.assertIn("profile-a", report["state"]["known_profiles"])
            self.assertIn("feature-a", report["state"]["known_features"])

    def test_validation_feedback_can_repair_a_failed_program(self) -> None:
        batch = MeasurementBatch(
            batch_id="batch-repair",
            metadata={"schema_changed": True},
        )
        with tempfile.TemporaryDirectory() as directory:
            harness = StarCodexHarness(directory, BrokenOnceBackend())
            report = harness.process_batch(batch, repair_rounds=1)
            result = report["task_results"][0]
            self.assertEqual(result["artifact"]["attempt"], 1)
            self.assertEqual(result["artifact"]["status"], "accepted")
            feedback_path = (
                Path(directory)
                / "tasks"
                / "batch-repair-data_gap"
                / "validation_feedback.json"
            )
            feedback = json.loads(feedback_path.read_text(encoding="utf-8"))
            self.assertEqual(feedback[0]["level"], "code_level")

    def test_rejects_unknown_measurement_evidence(self) -> None:
        batch = MeasurementBatch(
            batch_id="batch-evidence",
            metadata={"unknown_profile_ratio": 0.30},
        )
        with tempfile.TemporaryDirectory() as directory:
            harness = StarCodexHarness(directory, UnknownEvidenceBackend())
            report = harness.process_batch(batch, repair_rounds=0)
            result = report["task_results"][0]
            self.assertEqual(report["state"]["accepted_artifacts"], [])
            checks = {item["level"]: item for item in result["validation"]}
            self.assertFalse(checks["measurement_level"]["passed"])

    def test_rejects_missing_referenced_data(self) -> None:
        batch = MeasurementBatch(
            batch_id="batch-missing-data",
            data_path="/path/that/does/not/exist.csv",
            metadata={"schema_changed": True},
        )
        with tempfile.TemporaryDirectory() as directory:
            harness = StarCodexHarness(directory, DemoBackend())
            report = harness.process_batch(batch, repair_rounds=0)
            result = report["task_results"][0]
            self.assertEqual(report["state"]["accepted_artifacts"], [])
            self.assertEqual(result["validation"][-1]["level"], "data_level")
            self.assertFalse(result["validation"][-1]["passed"])


if __name__ == "__main__":
    unittest.main()
