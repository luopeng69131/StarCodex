"""Configurable analysis-gap detection."""

from __future__ import annotations

from dataclasses import dataclass

from .models import AnalysisGap, AnalysisState, GapType, MeasurementBatch


@dataclass(frozen=True)
class GapPolicy:
    """Transparent thresholds used by the reference detector."""

    max_invalid_ratio: float = 0.05
    max_unknown_profile_ratio: float = 0.15
    min_unexplained_failures: int = 1


class GapDetector:
    """Map batch metadata and accumulated state to prioritized analysis gaps."""

    def __init__(self, policy: GapPolicy | None = None) -> None:
        self.policy = policy or GapPolicy()

    def detect(
        self, batch: MeasurementBatch, state: AnalysisState
    ) -> list[AnalysisGap]:
        metadata = batch.metadata
        gaps: list[AnalysisGap] = []

        invalid_ratio = float(metadata.get("invalid_ratio", 0.0))
        missing_fields = list(metadata.get("missing_fields", []))
        schema_changed = bool(metadata.get("schema_changed", False))
        if (
            invalid_ratio > self.policy.max_invalid_ratio
            or missing_fields
            or schema_changed
        ):
            gaps.append(
                AnalysisGap(
                    gap_id=f"{batch.batch_id}:data",
                    gap_type=GapType.DATA,
                    severity=max(invalid_ratio, 0.5 if schema_changed else 0.0),
                    reason="the new batch exposes a data-quality or schema gap",
                    evidence={
                        "invalid_ratio": invalid_ratio,
                        "missing_fields": missing_fields,
                        "schema_changed": schema_changed,
                    },
                )
            )

        unknown_ratio = float(metadata.get("unknown_profile_ratio", 0.0))
        if unknown_ratio > self.policy.max_unknown_profile_ratio:
            gaps.append(
                AnalysisGap(
                    gap_id=f"{batch.batch_id}:profile",
                    gap_type=GapType.PROFILE,
                    severity=unknown_ratio,
                    reason="current profile descriptions leave part of the batch unexplained",
                    evidence={"unknown_profile_ratio": unknown_ratio},
                )
            )

        unexplained = int(metadata.get("unexplained_failures", 0))
        feature_shift = bool(metadata.get("feature_shift", False))
        if unexplained >= self.policy.min_unexplained_failures and (
            feature_shift or not state.known_features
        ):
            gaps.append(
                AnalysisGap(
                    gap_id=f"{batch.batch_id}:feature",
                    gap_type=GapType.FEATURE,
                    severity=min(1.0, unexplained / 50.0),
                    reason="failure evidence requires additional explanatory features",
                    evidence={
                        "unexplained_failures": unexplained,
                        "feature_shift": feature_shift,
                    },
                )
            )

        severe_cases = int(metadata.get("severe_session_cases", 0))
        overestimation_cases = int(metadata.get("overestimation_cases", 0))
        if severe_cases > 0 or overestimation_cases > 0:
            gaps.append(
                AnalysisGap(
                    gap_id=f"{batch.batch_id}:failure",
                    gap_type=GapType.FAILURE,
                    severity=min(1.0, (severe_cases + overestimation_cases) / 100.0),
                    reason="downstream evidence contains unexplained prediction or playback failures",
                    evidence={
                        "severe_session_cases": severe_cases,
                        "overestimation_cases": overestimation_cases,
                    },
                )
            )

        requested_outputs = list(metadata.get("requested_outputs", []))
        if requested_outputs:
            gaps.append(
                AnalysisGap(
                    gap_id=f"{batch.batch_id}:experiment",
                    gap_type=GapType.EXPERIMENT,
                    severity=min(1.0, len(requested_outputs) / 5.0),
                    reason="the current analysis state is missing requested experiment products",
                    evidence={"requested_outputs": requested_outputs},
                )
            )

        return sorted(gaps, key=lambda item: item.severity, reverse=True)
