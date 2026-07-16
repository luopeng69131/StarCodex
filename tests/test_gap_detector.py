import unittest

from starcodex.gaps import GapDetector
from starcodex.models import AnalysisState, GapType, MeasurementBatch


class GapDetectorTest(unittest.TestCase):
    def test_detects_each_supported_gap_from_explicit_evidence(self) -> None:
        batch = MeasurementBatch(
            batch_id="batch-1",
            metadata={
                "schema_changed": True,
                "invalid_ratio": 0.10,
                "unknown_profile_ratio": 0.30,
                "unexplained_failures": 4,
                "feature_shift": True,
                "severe_session_cases": 2,
                "overestimation_cases": 3,
                "requested_outputs": ["table"],
            },
        )
        gaps = GapDetector().detect(batch, AnalysisState())
        self.assertEqual(
            {gap.gap_type for gap in gaps},
            {
                GapType.DATA,
                GapType.PROFILE,
                GapType.FEATURE,
                GapType.FAILURE,
                GapType.EXPERIMENT,
            },
        )

    def test_returns_no_gap_for_clean_known_batch(self) -> None:
        batch = MeasurementBatch(
            batch_id="batch-clean",
            metadata={
                "invalid_ratio": 0.0,
                "unknown_profile_ratio": 0.0,
                "unexplained_failures": 0,
                "severe_session_cases": 0,
                "overestimation_cases": 0,
            },
        )
        state = AnalysisState(known_features=["throughput-tail"])
        self.assertEqual(GapDetector().detect(batch, state), [])


if __name__ == "__main__":
    unittest.main()
