"""Generic checklist engine: status, evidence, owner, completeness, scores and gap lists.

Bundled starter template: ``circular_economy`` (see :func:`template_path`).
"""

from sustainkit.checklists.engine import (
    STATUSES,
    ChecklistError,
    ChecklistResult,
    ScoreConfig,
    load_checklist,
    load_responses,
    merge,
    normalise_status,
    score_checklist,
    validate,
)
from sustainkit.checklists.cli import TEMPLATES, example_responses_path, template_path

__all__ = ["STATUSES", "TEMPLATES", "ChecklistError", "ChecklistResult", "ScoreConfig", "example_responses_path",
           "load_checklist", "load_responses", "merge", "normalise_status", "score_checklist", "template_path",
           "validate"]
