"""Circular-economy self-assessment scoring by life-cycle stage."""

from sustainkit.circularity.assessment import (
    LEVELS,
    STAGES,
    CircularityDataError,
    CircularityResult,
    bundled_criteria,
    load_assessment,
    load_criteria,
    score,
)

__all__ = ["LEVELS", "STAGES", "CircularityDataError", "CircularityResult", "bundled_criteria",
           "load_assessment", "load_criteria", "score"]
