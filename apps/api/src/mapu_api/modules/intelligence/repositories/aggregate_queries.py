"""Pure SQLAlchemy aggregate queries. Never loads raw survey responses or reference codes."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from mapu_api.modules.assignments.models import Assignment, HouseholdReference
from mapu_api.modules.organisation.models import Booth, ElectionEvent
from mapu_api.modules.questionnaires.models import Question, QuestionOption, SurveyVersion
from mapu_api.modules.surveys.models import Response, ResponseSelectedOption, Visit

ACTIVE_ASSIGNMENT_STATUSES = ("assigned", "pending", "in_progress", "completed", "declined")
PENDING_ASSIGNMENT_STATUSES = ("assigned", "pending", "in_progress")
AGGREGATABLE_QUESTION_TYPES = ("single_choice", "multiple_choice", "yes_no")


def period_filter(column, start: date | None, end: date | None) -> list:
    clauses = []
    if start is not None:
        clauses.append(column >= datetime.combine(start, time.min, tzinfo=UTC))
    if end is not None:
        clauses.append(column < datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC))
    return clauses


@dataclass(frozen=True)
class BoothOperationalCounts:
    booth_id: UUID
    booth_code: str
    total_references: int
    unassigned_references: int
    assigned_references: int
    pending_assignments: int
    declined_assignments: int
    submitted_v1: int
    eligible_v2: int
    submitted_v2: int


def query_booth_operational_counts(
    db: Session,
    *,
    booth_ids: set[UUID],
    constituency_id: UUID | None,
    start: date | None,
    end: date | None,
    limit: int | None = None,
    offset: int = 0,
) -> list[BoothOperationalCounts]:
    """Aggregate operational counts in SQL using GROUP BY; never loads individual rows."""
    if not booth_ids:
        return []

    booth_query = select(Booth.id, Booth.code).where(Booth.id.in_(booth_ids))
    if constituency_id is not None:
        booth_query = booth_query.where(Booth.constituency_id == constituency_id)
    booth_query = booth_query.order_by(Booth.code)
    if limit is not None:
        booth_query = booth_query.offset(offset).limit(limit)
    booth_rows = list(db.execute(booth_query))
    scoped_ids = {row.id for row in booth_rows}
    if not scoped_ids:
        return []

    ref_period = period_filter(HouseholdReference.created_at, start, end)
    ref_totals: dict[UUID, int] = defaultdict(int)
    unassigned_totals: dict[UUID, int] = defaultdict(int)
    for b_id, status, cnt in db.execute(
        select(HouseholdReference.booth_id, HouseholdReference.status, func.count())
        .where(HouseholdReference.booth_id.in_(scoped_ids), *ref_period)
        .group_by(HouseholdReference.booth_id, HouseholdReference.status)
    ):
        ref_totals[b_id] += int(cnt)
        if status == "available":
            unassigned_totals[b_id] += int(cnt)

    assigned_totals: dict[UUID, int] = defaultdict(int)
    pending_totals: dict[UUID, int] = defaultdict(int)
    declined_totals: dict[UUID, int] = defaultdict(int)
    for b_id, status, distinct_refs in db.execute(
        select(
            Assignment.booth_id,
            Assignment.status,
            func.count(distinct(Assignment.household_reference_id)),
        )
        .join(HouseholdReference, HouseholdReference.id == Assignment.household_reference_id)
        .where(
            Assignment.booth_id.in_(scoped_ids),
            Assignment.valid_to.is_(None),
            Assignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            *ref_period,
        )
        .group_by(Assignment.booth_id, Assignment.status)
    ):
        c = int(distinct_refs)
        assigned_totals[b_id] += c
        if status in PENDING_ASSIGNMENT_STATUSES:
            pending_totals[b_id] += c
        elif status == "declined":
            declined_totals[b_id] += c

    # Eligible Visit 2 denominator: current cohort assignments with submitted Visit 1
    # ONLY for SurveyVersions that actually define visit_2 or both stage questions.
    two_visit_sv_ids = select(Question.survey_version_id).where(
        Question.visit_stage.in_(("visit_2", "both"))
    )
    eligible_v2_totals: dict[UUID, int] = defaultdict(int)
    for b_id, cnt in db.execute(
        select(Assignment.booth_id, func.count(distinct(Visit.assignment_id)))
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .join(HouseholdReference, HouseholdReference.id == Assignment.household_reference_id)
        .where(
            Assignment.booth_id.in_(scoped_ids),
            Assignment.valid_to.is_(None),
            Assignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            Visit.visit_number == 1,
            Visit.status == "submitted",
            Visit.submitted_at.is_not(None),
            Visit.survey_version_id.in_(two_visit_sv_ids),
            *ref_period,
        )
        .group_by(Assignment.booth_id)
    ):
        eligible_v2_totals[b_id] = int(cnt)

    # Submitted Visit 1 / Visit 2 within observation window
    visit_period = period_filter(Visit.submitted_at, start, end)
    submitted_totals: dict[tuple[UUID, int], int] = defaultdict(int)
    for b_id, v_num, cnt in db.execute(
        select(Assignment.booth_id, Visit.visit_number, func.count(Visit.id))
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .join(HouseholdReference, HouseholdReference.id == Assignment.household_reference_id)
        .where(
            Assignment.booth_id.in_(scoped_ids),
            Assignment.valid_to.is_(None),
            Assignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            Visit.status == "submitted",
            Visit.submitted_at.is_not(None),
            *ref_period,
            *visit_period,
        )
        .group_by(Assignment.booth_id, Visit.visit_number)
    ):
        submitted_totals[(b_id, int(v_num))] = int(cnt)

    return [
        BoothOperationalCounts(
            booth_id=row.id,
            booth_code=row.code,
            total_references=ref_totals[row.id],
            unassigned_references=unassigned_totals[row.id],
            assigned_references=assigned_totals[row.id],
            pending_assignments=pending_totals[row.id],
            declined_assignments=declined_totals[row.id],
            submitted_v1=submitted_totals[(row.id, 1)],
            eligible_v2=eligible_v2_totals[row.id],
            submitted_v2=submitted_totals[(row.id, 2)],
        )
        for row in booth_rows
    ]


@dataclass(frozen=True)
class QuestionAggregateCounts:
    survey_version_id: UUID
    survey_code: str
    survey_version_number: int
    survey_title: str
    question_id: UUID
    question_key: str
    prompt_text: str
    question_type: str
    visit_stage: str
    total_responses: int
    # List of (category_code, category_label, raw_count)
    categories: list[tuple[str, str, int]]


def query_community_issue_counts(
    db: Session,
    *,
    booth_ids: set[UUID],
    survey_version_id: UUID | None,
    start: date | None,
    end: date | None,
) -> list[QuestionAggregateCounts]:
    """Aggregate structured categorical/yes_no responses from submitted visits via SQL GROUP BY.

    Never selects individual Response rows, HouseholdReference codes, or free-text values.
    """
    if not booth_ids:
        return []

    sv_query = (
        select(
            SurveyVersion.id,
            SurveyVersion.code,
            SurveyVersion.version_number,
            SurveyVersion.title,
            Question.id.label("question_id"),
            Question.question_key,
            Question.prompt_text,
            Question.question_type,
            Question.visit_stage,
            Question.display_order,
        )
        .join(Question, Question.survey_version_id == SurveyVersion.id)
        .where(
            SurveyVersion.status.in_(("published", "retired")),
            Question.question_type.in_(AGGREGATABLE_QUESTION_TYPES),
        )
    )
    if survey_version_id is not None:
        sv_query = sv_query.where(SurveyVersion.id == survey_version_id)
    sv_query = sv_query.order_by(
        SurveyVersion.code, SurveyVersion.version_number.desc(), Question.display_order
    )
    question_rows = list(db.execute(sv_query))
    if not question_rows:
        return []

    q_ids = [row.question_id for row in question_rows]
    visit_period = period_filter(Visit.submitted_at, start, end)

    # Distinct submitted responses per question
    resp_totals: dict[UUID, int] = {
        q_id: int(cnt)
        for q_id, cnt in db.execute(
            select(Response.question_id, func.count(Response.id))
            .join(Visit, Visit.id == Response.visit_id)
            .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
            .where(
                HouseholdReference.booth_id.in_(booth_ids),
                Visit.status == "submitted",
                Visit.submitted_at.is_not(None),
                Response.question_id.in_(q_ids),
                *visit_period,
            )
            .group_by(Response.question_id)
        )
    }

    # Preload option labels for choice questions
    options_by_q: dict[UUID, list[tuple[UUID, str, str]]] = defaultdict(list)
    for q_id, opt_id, opt_code, opt_label in db.execute(
        select(
            QuestionOption.question_id,
            QuestionOption.id,
            QuestionOption.option_code,
            QuestionOption.option_label,
        )
        .where(QuestionOption.question_id.in_(q_ids))
        .order_by(QuestionOption.display_order)
    ):
        options_by_q[q_id].append((opt_id, opt_code, opt_label))

    # Option counts for single_choice / multiple_choice
    option_counts: dict[tuple[UUID, UUID], int] = {
        (q_id, opt_id): int(cnt)
        for q_id, opt_id, cnt in db.execute(
            select(
                Response.question_id,
                ResponseSelectedOption.option_id,
                func.count(ResponseSelectedOption.option_id),
            )
            .join(ResponseSelectedOption, ResponseSelectedOption.response_id == Response.id)
            .join(Visit, Visit.id == Response.visit_id)
            .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
            .where(
                HouseholdReference.booth_id.in_(booth_ids),
                Visit.status == "submitted",
                Visit.submitted_at.is_not(None),
                Response.question_id.in_(q_ids),
                *visit_period,
            )
            .group_by(Response.question_id, ResponseSelectedOption.option_id)
        )
    }

    # Boolean counts for yes_no
    yes_no_counts: dict[tuple[UUID, bool], int] = {}
    for q_id, val, cnt in db.execute(
        select(Response.question_id, Response.yes_no_value, func.count(Response.id))
        .join(Visit, Visit.id == Response.visit_id)
        .join(HouseholdReference, HouseholdReference.id == Visit.household_reference_id)
        .where(
            HouseholdReference.booth_id.in_(booth_ids),
            Visit.status == "submitted",
            Visit.submitted_at.is_not(None),
            Response.question_id.in_(q_ids),
            Response.yes_no_value.is_not(None),
            *visit_period,
        )
        .group_by(Response.question_id, Response.yes_no_value)
    ):
        yes_no_counts[(q_id, bool(val))] = int(cnt)

    results: list[QuestionAggregateCounts] = []
    for row in question_rows:
        q_id = row.question_id
        total = resp_totals.get(q_id, 0)
        if row.question_type in ("single_choice", "multiple_choice"):
            cats = [
                (opt_code, opt_label, option_counts.get((q_id, opt_id), 0))
                for opt_id, opt_code, opt_label in options_by_q.get(q_id, [])
            ]
        else:
            cats = [
                ("yes", "Yes", yes_no_counts.get((q_id, True), 0)),
                ("no", "No", yes_no_counts.get((q_id, False), 0)),
            ]
        results.append(
            QuestionAggregateCounts(
                survey_version_id=row.id,
                survey_code=row.code,
                survey_version_number=int(row.version_number),
                survey_title=row.title,
                question_id=q_id,
                question_key=row.question_key,
                prompt_text=row.prompt_text,
                question_type=row.question_type,
                visit_stage=row.visit_stage,
                total_responses=total,
                categories=cats,
            )
        )
    return results


def query_historical_event_count(
    db: Session,
    *,
    constituency_id: UUID | None,
    allowed_constituency_ids: set[UUID],
) -> ElectionEvent | None:
    """Return the latest verified ElectionEvent for the authorised constituency, if any."""
    target_ids = {constituency_id} if constituency_id is not None else allowed_constituency_ids
    if not target_ids:
        return None
    return db.scalar(
        select(ElectionEvent)
        .where(ElectionEvent.constituency_id.in_(target_ids))
        .order_by(ElectionEvent.election_year.desc())
    )
