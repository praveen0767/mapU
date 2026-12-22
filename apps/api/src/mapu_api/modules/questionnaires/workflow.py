"""Version-aware survey workflow derivation (single-visit vs two-visit)."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class WorkflowConfig:
    workflow_mode: Literal["single_visit", "two_visit"]
    visit_count: Literal[1, 2]
    active_visit_stage: Literal["visit_1"]
    required_visit_stages: list[str]
    requires_visit_2: bool
    final_submission_stage: Literal["visit_1", "visit_2"]


def derive_workflow_config(questions: Iterable[object]) -> WorkflowConfig:
    """Derive authoritative workflow semantics from a SurveyVersion's questions."""
    stages = {str(getattr(q, "visit_stage", "visit_1")) for q in questions}
    has_visit_2 = any(s in ("visit_2", "both") for s in stages)
    if has_visit_2:
        return WorkflowConfig(
            workflow_mode="two_visit",
            visit_count=2,
            active_visit_stage="visit_1",
            required_visit_stages=["visit_1", "visit_2"],
            requires_visit_2=True,
            final_submission_stage="visit_2",
        )
    return WorkflowConfig(
        workflow_mode="single_visit",
        visit_count=1,
        active_visit_stage="visit_1",
        required_visit_stages=["visit_1"],
        requires_visit_2=False,
        final_submission_stage="visit_1",
    )


def survey_requires_visit_2(questions: Iterable[object]) -> bool:
    return derive_workflow_config(questions).requires_visit_2
