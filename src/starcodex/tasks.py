"""Structured task construction for detected analysis gaps."""

from __future__ import annotations

from .models import (
    AnalysisGap,
    AnalysisState,
    ArtifactType,
    CodingTask,
    GapType,
    MeasurementBatch,
    ValidationLevel,
    to_jsonable,
)


ARTIFACT_FOR_GAP = {
    GapType.DATA: ArtifactType.DATA_AUDIT,
    GapType.PROFILE: ArtifactType.PROFILE_CATALOG,
    GapType.FEATURE: ArtifactType.FEATURE_TABLE,
    GapType.FAILURE: ArtifactType.FAILURE_REPORT,
    GapType.EXPERIMENT: ArtifactType.EXPERIMENT_REPORT,
}


class TaskBuilder:
    """Build a bounded coding task with explicit inputs and output contract."""

    def build(
        self,
        gap: AnalysisGap,
        batch: MeasurementBatch,
        state: AnalysisState,
    ) -> CodingTask:
        levels = [
            ValidationLevel.CODE,
            ValidationLevel.DATA,
            ValidationLevel.OUTPUT,
        ]
        if gap.gap_type in {GapType.PROFILE, GapType.FEATURE, GapType.FAILURE}:
            levels.insert(2, ValidationLevel.MEASUREMENT)

        return CodingTask(
            task_id=f"{batch.batch_id}-{gap.gap_type.value}",
            gap=gap,
            expected_artifact=ARTIFACT_FOR_GAP[gap.gap_type],
            validation_levels=levels,
            context={
                "batch": to_jsonable(batch),
                "state": to_jsonable(state),
                "gap_evidence": to_jsonable(gap.evidence),
            },
        )
