"""Consent-aware, voter-linked survey workbook export (timestamps shown in IST)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from uuid import UUID
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.modules.assignments.models import Assignment, BoothElector, HouseholdReference
from mapu_api.modules.consent.models import ConsentDisposition
from mapu_api.modules.organisation.models import Booth, Constituency, User
from mapu_api.modules.questionnaires.models import Question, QuestionOption, SurveyVersion
from mapu_api.modules.surveys.models import Response as SurveyResponse
from mapu_api.modules.surveys.models import ResponseSelectedOption, Visit, VisitElector

IST = ZoneInfo("Asia/Kolkata")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_excel_cell(value: object) -> object:
    if value is None:
        return ""
    if isinstance(value, (int, float, bool, Decimal)):
        return value
    text = str(value)
    return f"'{text}" if text and text[0] in _FORMULA_PREFIXES else text


def _fmt_ist(dt: datetime | None) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def _visit_reference(visit_id: UUID) -> str:
    """Stable pseudonymous export reference that does not expose a database UUID."""
    return sha256(str(visit_id).encode("utf-8")).hexdigest()[:20].upper()


def _style_header(ws, headers: list[str]) -> None:
    ws.append([safe_excel_cell(header) for header in headers])
    fill = PatternFill(start_color="0F2744", end_color="0F2744", fill_type="solid")
    for cell in ws[1]:
        cell.fill = fill
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "D2" if ws.title == "Master Survey Responses" else "A2"


def _finish_sheet(ws, *, table_name: str | None = None) -> None:
    if ws.max_column:
        ws.auto_filter.ref = ws.dimensions
    if table_name and ws.max_row >= 2:
        table = Table(displayName=table_name, ref=ws.dimensions)
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        ws.add_table(table)
    for col_idx, cells in enumerate(ws.columns, start=1):
        max_len = max((len(str(c.value or "").split("\n", 1)[0]) for c in cells), default=0)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 3, 13), 52)
    for cell in ws[1]:
        if cell.column >= 4:
            ws.column_dimensions[get_column_letter(cell.column)].width = min(
                max(len(str(cell.value or "")) + 2, 24), 48
            )


def _voter_record_status(
    assignment: Assignment,
    elector: BoothElector | None,
    household: HouseholdReference | None,
    consent: ConsentDisposition | None,
    *,
    duplicate_serial: bool = False,
) -> tuple[str, str]:
    """Classify voter identity and workflow state independently of consent."""
    ineligible = (
        (consent is not None and consent.outcome == "declined")
        or assignment.status in {"declined", "cancelled", "reassigned"}
        or (household is not None and household.status in {"declined", "inactive"})
    )
    if consent is not None and consent.outcome == "declined":
        return "RED — Consent explicitly declined", "workflow_ineligible"
    if ineligible:
        return "RED — Assignment or household state is ineligible", "workflow_ineligible"
    if assignment.elector_id is None:
        return "YELLOW — Missing voter linkage", "unmatched"
    if elector is None:
        return "GREY — Source record unavailable", "source_unavailable"
    if elector.id != assignment.elector_id:
        return "YELLOW — Ambiguous voter ID", "ambiguous"
    if (
        elector.booth_id != assignment.booth_id
        or (household is not None and household.booth_id != assignment.booth_id)
        or elector.serial_number <= 0
        or duplicate_serial
    ):
        return "YELLOW — Booth or serial mismatch", "ambiguous"
    return "GREEN — Exact voter ID, booth, and serial verified", "matched"


def _consent_eligibility(
    assignment: Assignment,
    household: HouseholdReference | None,
    consent: ConsentDisposition | None,
) -> tuple[str, bool]:
    """Only an explicit grant with an eligible workflow state permits answer export."""
    if consent is not None and consent.outcome == "declined":
        return "INELIGIBLE — Explicitly declined", False
    if assignment.status in {"declined", "cancelled", "reassigned"} or (
        household is not None and household.status in {"declined", "inactive"}
    ):
        return "INELIGIBLE — Assignment or household state", False
    if consent is None:
        return "NOT VERIFIED — Consent record missing", False
    if consent.outcome == "granted":
        return "ELIGIBLE — Explicitly granted", True
    return "NOT VERIFIED — Unknown persisted disposition", False


def _find_answer_by_key(answers: dict[str, object], key: str) -> str:
    """Return the non-empty answer for a questionnaire key, regardless of prompt version."""
    for identity, value in answers.items():
        if identity.split("|", 1)[0] == key and value not in (None, ""):
            return str(value).strip()
    return ""


def _format_shared_issue(raw: str | None) -> str:
    """Decode family shared issue JSON into readable categories and notes."""
    if not raw:
        return ""
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return raw.strip()
    if not isinstance(parsed, dict):
        return raw.strip()
    parts: list[str] = []
    categories = parsed.get("categories")
    if isinstance(categories, list):
        parts.extend(str(item).strip() for item in categories if str(item).strip())
    notes = parsed.get("notes")
    if isinstance(notes, str) and notes.strip():
        parts.append(notes.strip())
    return " | ".join(parts)


def _colour_label(value: str | None) -> str:
    normalized = (value or "").strip().lower()
    return {
        "green": "Green",
        "yellow": "Yellow",
        "red": "Red",
        "not_recorded": "Not Recorded",
    }.get(normalized, "Not Recorded")


def build_daily_survey_workbook(
    db: Session,
    *,
    target_date: date | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    status: str | None = None,
    booth_id: UUID | None = None,
    surveyor_id: UUID | None = None,
    visit_number: int | None = None,
    survey_version_id: UUID | None = None,
    authorized_booth_ids: set[UUID] | None = None,
    environment_name: str = "production",
) -> tuple[bytes, dict[str, int]]:
    """Create a consent-gated, voter-linked daily register and audit worksheets.

    Main sheet rows are one per exact elector linked to a submitted, explicitly
    consented visit. Family surveys include only individually consented VisitElector
    rows. Missing saved answers remain Not Recorded; no values are inferred.
    """
    if status not in (None, "all", "draft", "submitted"):
        raise ValueError("status must be all, draft, or submitted")
    if period_start and period_end and period_start > period_end:
        raise ValueError("period_start must be on or before period_end")
    if period_start is None and period_end is None and target_date is not None:
        period_start = period_end = target_date

    activity_ts = func.coalesce(Visit.submitted_at, Visit.last_saved_at, Visit.started_at)
    stmt = (
        select(
            Visit,
            Assignment,
            Booth,
            Constituency,
            User,
            SurveyVersion,
            HouseholdReference,
            BoothElector,
        )
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .join(Booth, Booth.id == Assignment.booth_id)
        .join(Constituency, Constituency.id == Booth.constituency_id)
        .join(User, User.id == Visit.field_worker_id)
        .join(SurveyVersion, SurveyVersion.id == Visit.survey_version_id)
        .outerjoin(HouseholdReference, HouseholdReference.id == Assignment.household_reference_id)
        .outerjoin(BoothElector, BoothElector.id == Assignment.elector_id)
        .order_by(activity_ts.asc(), Visit.id.asc())
    )
    if period_start:
        stmt = stmt.where(activity_ts >= datetime.combine(period_start, time.min, tzinfo=IST))
    if period_end:
        stmt = stmt.where(
            activity_ts < datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=IST)
        )
    if status and status != "all":
        stmt = stmt.where(Visit.status == status)
    if booth_id:
        stmt = stmt.where(Booth.id == booth_id)
    if surveyor_id:
        stmt = stmt.where(Visit.field_worker_id == surveyor_id)
    if visit_number:
        stmt = stmt.where(Visit.visit_number == visit_number)
    if survey_version_id:
        stmt = stmt.where(Visit.survey_version_id == survey_version_id)
    if authorized_booth_ids is not None:
        stmt = (
            stmt.where(Booth.id.in_(authorized_booth_ids))
            if authorized_booth_ids
            else stmt.where(False)
        )

    rows = list(db.execute(stmt).all())
    visit_ids = [v.id for v, *_ in rows]
    assignment_ids = [a.id for _, a, *_ in rows]
    survey_version_ids = {sv.id for *_, sv, _, _ in rows}

    questions_by_version: dict[UUID, list[Question]] = {}
    question_by_id: dict[UUID, Question] = {}
    if survey_version_ids:
        for q in db.scalars(
            select(Question)
            .where(Question.survey_version_id.in_(survey_version_ids))
            .order_by(Question.display_order.asc(), Question.id.asc())
        ):
            questions_by_version.setdefault(q.survey_version_id, []).append(q)
            question_by_id[q.id] = q

    responses_by_visit: dict[UUID, list[SurveyResponse]] = {}
    response_ids: list[UUID] = []
    if visit_ids:
        for response in db.scalars(
            select(SurveyResponse)
            .where(SurveyResponse.visit_id.in_(visit_ids))
            .order_by(SurveyResponse.updated_at.asc(), SurveyResponse.id.asc())
        ):
            responses_by_visit.setdefault(response.visit_id, []).append(response)
            response_ids.append(response.id)

    selected_by_response: dict[UUID, list[str]] = {}
    if response_ids:
        selection_stmt = (
            select(ResponseSelectedOption.response_id, QuestionOption.option_label)
            .join(QuestionOption, QuestionOption.id == ResponseSelectedOption.option_id)
            .where(ResponseSelectedOption.response_id.in_(response_ids))
            .order_by(QuestionOption.display_order.asc(), QuestionOption.option_label.asc())
        )
        for response_id, label in db.execute(selection_stmt):
            selected_by_response.setdefault(response_id, []).append(label)

    answers_by_participant: dict[tuple[UUID, UUID | None], dict[str, str]] = {}
    response_audit_rows: list[dict[str, object]] = []
    for visit_id, responses in responses_by_visit.items():
        for response in responses:
            question = question_by_id.get(response.question_id)
            if question is None:
                continue
            selected = selected_by_response.get(response.id, [])
            if selected:
                value = "; ".join(selected)
            elif response.text_value is not None:
                value = response.text_value
            elif response.numeric_value is not None:
                value = str(response.numeric_value)
            elif response.yes_no_value is not None:
                value = "Yes" if response.yes_no_value else "No"
            else:
                value = ""
            key = f"{question.question_key}|{question.prompt_text}"
            answers_by_participant.setdefault((visit_id, response.elector_id), {})[key] = value
            response_audit_rows.append(
                {
                    "visit_id": visit_id,
                    "question_key": question.question_key,
                    "prompt": question.prompt_text,
                    "answer": value,
                    "updated_at": response.updated_at,
                }
            )

    consent_by_assignment: dict[UUID, ConsentDisposition] = {}
    if assignment_ids:
        for consent in db.scalars(
            select(ConsentDisposition)
            .where(ConsentDisposition.assignment_id.in_(assignment_ids))
            .order_by(ConsentDisposition.recorded_at.desc(), ConsentDisposition.id.desc())
        ):
            consent_by_assignment.setdefault(consent.assignment_id, consent)

    family_by_visit: dict[UUID, list[VisitElector]] = {}
    if visit_ids:
        for member in db.scalars(
            select(VisitElector)
            .where(VisitElector.visit_id.in_(visit_ids), VisitElector.consent_granted.is_(True))
            .order_by(VisitElector.is_primary.desc(), VisitElector.created_at.asc())
        ):
            family_by_visit.setdefault(member.visit_id, []).append(member)

    identity_counts = {
        "matched": 0,
        "unmatched": 0,
        "ambiguous": 0,
        "workflow_ineligible": 0,
        "source_unavailable": 0,
    }
    consent_counts = {"eligible": 0, "ineligible": 0, "not_verified": 0}
    missing_voter = missing_consent = missing_answers = withheld_response_count = 0
    seen_voters: set[tuple[UUID, UUID]] = set()
    operational_rows: list[list[object]] = []
    audit_rows: list[list[object]] = []

    for visit, assignment, booth, _constituency, worker, version, household, assigned_elector in rows:
        consent = consent_by_assignment.get(assignment.id)
        identity_status, identity_category = _voter_record_status(
            assignment,
            assigned_elector,
            household,
            consent,
        )
        consent_label, consent_ok = _consent_eligibility(assignment, household, consent)

        if assigned_elector is None:
            missing_voter += 1
        if consent is None:
            missing_consent += 1
        identity_counts[identity_category] += 1
        if consent_label.startswith("ELIGIBLE"):
            consent_counts["eligible"] += 1
        elif consent_label.startswith("INELIGIBLE"):
            consent_counts["ineligible"] += 1
        else:
            consent_counts["not_verified"] += 1

        audit_rows.append(
            [
                _visit_reference(visit.id),
                booth.code,
                consent_label,
                visit.status,
                _fmt_ist(visit.started_at),
                _fmt_ist(visit.submitted_at),
                f"{version.code} v{version.version_number}",
                worker.display_name,
            ]
        )

        if not consent_ok:
            withheld_response_count += len(responses_by_visit.get(visit.id, []))
            continue

        participants: list[tuple[BoothElector, str, str, bool]] = []
        if visit.is_family_survey:
            for member in family_by_visit.get(visit.id, []):
                participant = db.get(BoothElector, member.elector_id)
                if participant is None:
                    continue
                participants.append(
                    (
                        participant,
                        _colour_label(member.colour_grade),
                        member.personal_issue or "",
                        member.is_primary,
                    )
                )
        elif assigned_elector is not None:
            participants.append((assigned_elector, "Not Recorded", "", True))

        for participant, member_colour, personal_issue, is_primary in participants:
            dedupe_key = (visit.id, participant.id)
            if dedupe_key in seen_voters:
                continue
            seen_voters.add(dedupe_key)

            own_booth = db.get(Booth, participant.booth_id)
            if own_booth is None:
                continue
            answers = answers_by_participant.get((visit.id, participant.id), {})
            shared_answers = answers_by_participant.get((visit.id, None), {})
            first_priority = _find_answer_by_key(answers, "first_priority_issue")
            issue_answer = _find_answer_by_key(answers, "major_community_issues")

            if is_primary:
                first_priority = first_priority or _find_answer_by_key(shared_answers, "first_priority_issue")
                issue_answer = issue_answer or _find_answer_by_key(shared_answers, "major_community_issues")

            issue = personal_issue or issue_answer
            if is_primary and not issue:
                issue = _format_shared_issue(visit.shared_booth_issues_json)

            colour = member_colour
            if not visit.is_family_survey:
                colour = _colour_label(
                    _find_answer_by_key(answers, "voter_classification")
                    or _find_answer_by_key(shared_answers, "voter_classification")
                )

            if participant.serial_number <= 0:
                verified_label = "Serial requires review"
            elif participant.booth_id == assignment.booth_id:
                verified_label = "Verified voter link" if identity_category == "matched" else identity_status
            else:
                verified_label = "Consented family member — own booth retained"

            operational_rows.append(
                [
                    safe_excel_cell(own_booth.code),
                    safe_excel_cell(participant.serial_number),
                    safe_excel_cell(participant.full_name),
                    safe_excel_cell(colour),
                    safe_excel_cell(first_priority or "Not Recorded"),
                    safe_excel_cell(issue or "Not Recorded"),
                    safe_excel_cell(_fmt_ist(visit.submitted_at)),
                    safe_excel_cell(worker.display_name),
                    safe_excel_cell(verified_label),
                ]
            )

            participant_answers = dict(answers)
            if is_primary:
                participant_answers.update(shared_answers)
            if len(participant_answers) < len(questions_by_version.get(version.id, [])):
                missing_answers += 1

    wb = Workbook()
    master = wb.active
    master.title = "Daily Voter Register"
    _style_header(
        master,
        [
            "Booth",
            "Serial Number",
            "Name of Voter",
            "Color",
            "First Priority",
            "Issue They Face",
            "Submitted At (IST)",
            "Surveyor",
            "Identity Verification",
        ],
    )
    for row in operational_rows:
        master.append(row)
    _finish_sheet(master, table_name="DailyVoterRegister")
    for color, fill in (("Green", "D9EAD3"), ("Yellow", "FFF2CC"), ("Red", "F4CCCC")):
        if master.max_row > 1:
            master.conditional_formatting.add(
                f"D2:D{master.max_row}",
                FormulaRule(formula=[f'D2="{color}"'], fill=PatternFill("solid", fgColor=fill)),
            )

    audit = wb.create_sheet("Visit Audit")
    _style_header(
        audit,
        [
            "Visit Reference",
            "Booth Number",
            "Consent Eligibility",
            "Survey Status",
            "Survey Started At (IST)",
            "Survey Submitted At (IST)",
            "Questionnaire Version",
            "Surveyor",
        ],
    )
    for row in audit_rows:
        audit.append(row)
    _finish_sheet(audit, table_name="VisitAudit")

    detail = wb.create_sheet("Response Detail")
    _style_header(
        detail,
        ["Visit Reference", "Question Key", "Question", "Answer", "Timestamp (IST)", "Data Use Status"],
    )
    visit_lookup = {visit.id: (visit, booth) for visit, _, booth, *_ in rows}
    for item in response_audit_rows:
        visit = visit_lookup.get(item["visit_id"])
        if visit is None:
            continue
        visit_record, _ = visit
        consent = consent_by_assignment.get(visit_record.assignment_id)
        consent_ok = consent is not None and consent.outcome == "granted"
        detail.append(
            [
                _visit_reference(item["visit_id"]),
                item["question_key"],
                item["prompt"],
                safe_excel_cell(item["answer"]) if consent_ok else "",
                _fmt_ist(item["updated_at"]),
                "INCLUDED — Granted consent" if consent_ok else "WITHHELD — Consent not verified",
            ]
        )
    _finish_sheet(detail, table_name="ResponseDetail")

    quality = wb.create_sheet("Data Quality")
    _style_header(quality, ["Check", "Count", "Notes"])
    submitted = sum(visit.status == "submitted" for visit, *_ in rows)
    for row in [
        ("Total visits", len(rows), "Visits matched under the export filters."),
        ("Submitted visits", submitted, "Submitted status only."),
        ("Draft visits", len(rows) - submitted, "Draft status only."),
        (
            "Visits missing voter link",
            missing_voter,
            "No primary elector link on the assignment; family participants are checked separately.",
        ),
        (
            "Visits missing consent",
            missing_consent,
            "Answer content is excluded unless consent is explicitly granted.",
        ),
        ("Consent eligible", consent_counts["eligible"], "Persisted grant and eligible workflow state."),
        ("Consent ineligible", consent_counts["ineligible"], "Explicit decline or workflow-ineligible state."),
        ("Consent not verified", consent_counts["not_verified"], "No persisted grant."),
        (
            "Voter-linked rows exported",
            len(operational_rows),
            "One row per consented voter participant.",
        ),
        (
            "Rows with unanswered prompts",
            missing_answers,
            "Truly missing values are Not Recorded; no answers are fabricated.",
        ),
        (
            "Response rows withheld",
            withheld_response_count,
            "Questionnaire response content excluded when consent is not verified.",
        ),
    ]:
        quality.append([safe_excel_cell(value) for value in row])
    _finish_sheet(quality)

    summary = wb.create_sheet("Export Summary")
    _style_header(summary, ["Metric", "Value"])
    for label, value in [
        ("Export generated (IST)", _fmt_ist(datetime.now(UTC))),
        ("Timezone", "Asia/Kolkata"),
        ("Environment", environment_name),
        ("Period start", period_start.isoformat() if period_start else "All"),
        ("Period end", period_end.isoformat() if period_end else "All"),
        ("Status filter", status or "all"),
        ("Total visits", len(rows)),
        ("Submitted", submitted),
        ("Draft", len(rows) - submitted),
        ("Voter-linked rows", len(operational_rows)),
    ]:
        summary.append([safe_excel_cell(label), safe_excel_cell(value)])
    _finish_sheet(summary)

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue(), {
        "total_visits": len(rows),
        "submitted_visits": submitted,
        "draft_visits": len(rows) - submitted,
        "missing_voter_links": missing_voter,
        "matched_voter_links": identity_counts["matched"],
        "unmatched_voter_links": identity_counts["unmatched"],
        "ambiguous_voter_links": identity_counts["ambiguous"],
        "workflow_ineligible": identity_counts["workflow_ineligible"],
        "source_unavailable": identity_counts["source_unavailable"],
        "consent_eligible": consent_counts["eligible"],
        "consent_ineligible": consent_counts["ineligible"],
        "consent_not_verified": consent_counts["not_verified"],
        "responses_withheld": withheld_response_count,
        "voter_linked_rows_exported": len(operational_rows),
        "visits_with_unanswered_prompts": missing_answers,
    }
