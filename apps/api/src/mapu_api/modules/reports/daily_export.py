"""Consent-aware, voter-linked survey workbook export (timestamps shown in IST)."""

from __future__ import annotations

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
from sqlalchemy import func, select, tuple_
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
    """Build a dynamic, version-aware workbook without dropping unlinked visits."""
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
    sv_ids = {sv.id for *_, sv, _, _ in rows}

    questions_by_version: dict[UUID, list[Question]] = {}
    question_by_id: dict[UUID, Question] = {}
    if sv_ids:
        for q in db.scalars(
            select(Question)
            .where(Question.survey_version_id.in_(sv_ids))
            .order_by(Question.display_order.asc(), Question.id.asc())
        ):
            questions_by_version.setdefault(q.survey_version_id, []).append(q)
            question_by_id[q.id] = q

    elector_serial_pairs = {
        (elector.booth_id, elector.serial_number) for *_, elector in rows if elector is not None
    }
    duplicate_serial_pairs: set[tuple[UUID, int]] = set()
    if elector_serial_pairs:
        duplicate_serial_pairs = {
            (booth_key, serial)
            for booth_key, serial, _count in db.execute(
                select(
                    BoothElector.booth_id,
                    BoothElector.serial_number,
                    func.count(BoothElector.id),
                )
                .where(
                    tuple_(BoothElector.booth_id, BoothElector.serial_number).in_(
                        elector_serial_pairs
                    )
                )
                .group_by(BoothElector.booth_id, BoothElector.serial_number)
                .having(func.count(BoothElector.id) > 1)
            )
        }

    # Reuse a column only when key and wording are the same across versions.
    question_columns: list[tuple[str, str, str]] = []
    seen_columns: set[tuple[str, str]] = set()
    prompts_by_key: dict[str, set[str]] = {}
    display_order_by_identity: dict[tuple[str, str], int] = {}
    for question in question_by_id.values():
        prompts_by_key.setdefault(question.question_key, set()).add(question.prompt_text)
        identity = (question.question_key, question.prompt_text)
        display_order_by_identity[identity] = min(
            display_order_by_identity.get(identity, question.display_order), question.display_order
        )
    for _, _, _, _, _, sv, _, _ in rows:
        for q in questions_by_version.get(sv.id, []):
            identity = (q.question_key, q.prompt_text)
            if identity not in seen_columns:
                seen_columns.add(identity)
                version_suffix = (
                    f" [{sv.code} v{sv.version_number}]"
                    if len(prompts_by_key[q.question_key]) > 1
                    else ""
                )
                question_columns.append(
                    (
                        q.question_key,
                        q.prompt_text + version_suffix,
                        f"{q.question_key}|{q.prompt_text}",
                    )
                )
    question_columns.sort(
        key=lambda column: (
            display_order_by_identity[(column[0], column[2].partition("|")[2])],
            column[0],
            column[1],
        )
    )

    options_by_question: dict[UUID, dict[UUID, str]] = {}
    if question_by_id:
        for option in db.scalars(
            select(QuestionOption).where(QuestionOption.question_id.in_(question_by_id))
        ):
            options_by_question.setdefault(option.question_id, {})[option.id] = option.option_label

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
    selected_by_response: dict[UUID, list[tuple[UUID, str]]] = {}
    if response_ids:
        selection_stmt = (
            select(
                ResponseSelectedOption.response_id,
                ResponseSelectedOption.option_id,
                QuestionOption.option_label,
            )
            .join(QuestionOption, QuestionOption.id == ResponseSelectedOption.option_id)
            .where(ResponseSelectedOption.response_id.in_(response_ids))
            .order_by(QuestionOption.display_order.asc(), QuestionOption.option_label.asc())
        )
        for response_id, option_id, label in db.execute(selection_stmt):
            selected_by_response.setdefault(response_id, []).append((option_id, label))

    consent_by_assignment: dict[UUID, ConsentDisposition] = {}
    if assignment_ids:
        for consent in db.scalars(
            select(ConsentDisposition)
            .where(ConsentDisposition.assignment_id.in_(assignment_ids))
            .order_by(ConsentDisposition.recorded_at.desc(), ConsentDisposition.id.desc())
        ):
            consent_by_assignment.setdefault(consent.assignment_id, consent)

    identity_records: dict[UUID, dict[str, object]] = {}
    visit_records: list[dict[str, object]] = []
    response_detail_records: list[dict[str, object]] = []
    voter_status_counts = {
        "matched": 0,
        "unmatched": 0,
        "ambiguous": 0,
        "workflow_ineligible": 0,
        "source_unavailable": 0,
    }
    consent_counts = {"eligible": 0, "ineligible": 0, "not_verified": 0}
    missing_voter = missing_consent = missing_answers = withheld_response_count = 0

    for visit, assignment, booth, _constituency, worker, survey_version, household, elector in rows:
        consent = consent_by_assignment.get(assignment.id)
        voter_status, voter_category = _voter_record_status(
            assignment,
            elector,
            household,
            consent,
            duplicate_serial=(
                elector is not None
                and (elector.booth_id, elector.serial_number) in duplicate_serial_pairs
            ),
        )
        consent_eligibility, consent_eligible = _consent_eligibility(assignment, household, consent)
        identity_records.setdefault(
            assignment.id,
            {
                "assignment": assignment,
                "booth": booth,
                "elector": elector,
                "voter_status": voter_status,
                "voter_category": voter_category,
                "consent_eligibility": consent_eligibility,
                "consent_eligible": consent_eligible,
            },
        )
        answer_by_key: dict[str, object] = {}
        seen_answers: set[UUID] = set()
        for response in responses_by_visit.get(visit.id, []):
            question = question_by_id.get(response.question_id)
            if question is None:
                continue
            seen_answers.add(question.id)
            selected = selected_by_response.get(response.id, [])
            if selected:
                answer: object = "; ".join(label for _, label in selected)
            elif response.text_value is not None:
                answer = response.text_value
            elif response.numeric_value is not None:
                answer = response.numeric_value
            elif response.yes_no_value is not None:
                answer = "Yes" if response.yes_no_value else "No"
            else:
                answer = ""
            answer_exported = consent_eligible
            if not answer_exported:
                withheld_response_count += 1
            question_key = f"{question.question_key}|{question.prompt_text}"
            if answer_exported and answer != "":
                answer_by_key[question_key] = safe_excel_cell(answer)
            response_detail_records.append(
                {
                    "visit": visit,
                    "assignment": assignment,
                    "booth": booth,
                    "worker": worker,
                    "survey_version": survey_version,
                    "question": question,
                    "answer": safe_excel_cell(answer) if answer_exported else "",
                    "selected_options": (
                        "; ".join(label for _, label in selected) if answer_exported else ""
                    ),
                    "data_use_status": "INCLUDED — Granted consent"
                    if answer_exported
                    else "WITHHELD — Consent not verified or ineligible",
                    "response": response,
                }
            )
        if consent is None:
            missing_consent += 1
        if elector is None:
            missing_voter += 1
        if consent_eligible and len(seen_answers) < len(
            questions_by_version.get(survey_version.id, [])
        ):
            missing_answers += 1
        visit_records.append(
            {
                "visit": visit,
                "assignment": assignment,
                "booth": booth,
                "worker": worker,
                "survey_version": survey_version,
                "consent": consent,
                "consent_eligibility": consent_eligibility,
                "consent_eligible": consent_eligible,
                "answers": answer_by_key,
                "voter_status": voter_status,
            }
        )

    for identity in identity_records.values():
        voter_status_counts[str(identity["voter_category"])] += 1
        consent_label = str(identity["consent_eligibility"])
        if consent_label.startswith("ELIGIBLE"):
            consent_counts["eligible"] += 1
        elif consent_label.startswith("INELIGIBLE"):
            consent_counts["ineligible"] += 1
        else:
            consent_counts["not_verified"] += 1

    wb = Workbook()
    master = wb.active
    master.title = "Master Survey Responses"
    master_headers = (
        ["Anonymous Visit Reference", "Consent Eligibility", "Booth Number"]
        + [label for _, label, _ in question_columns]
        + [
            "Survey Status",
            "Survey Started At (IST)",
            "Survey Submitted At (IST)",
            "Questionnaire Version",
            "Surveyor",
        ]
    )
    _style_header(master, master_headers)
    for record in visit_records:
        visit = record["visit"]
        survey_version = record["survey_version"]
        values: list[object] = [
            _visit_reference(visit.id),
            record["consent_eligibility"],
            record["booth"].code,
        ]
        answer_values = record["answers"]
        values.extend(answer_values.get(key, "") for _, _, key in question_columns)
        values.extend(
            [
                visit.status,
                _fmt_ist(visit.started_at),
                _fmt_ist(visit.submitted_at),
                f"{survey_version.code} v{survey_version.version_number}",
                record["worker"].display_name,
            ]
        )
        master.append([safe_excel_cell(value) for value in values])
    _finish_sheet(master, table_name="MasterSurveyResponses")
    if master.max_row > 1:
        consent_column = get_column_letter(2)
        for formula, color in (
            (f'LEFT({consent_column}2,8)="ELIGIBLE"', "E2F0D9"),
            (f'LEFT({consent_column}2,10)="INELIGIBLE"', "F4CCCC"),
            (f'LEFT({consent_column}2,12)="NOT VERIFIED"', "FFF2CC"),
        ):
            master.conditional_formatting.add(
                f"{consent_column}2:{consent_column}{master.max_row}",
                FormulaRule(formula=[formula], fill=PatternFill("solid", fgColor=color)),
            )
        status_col = get_column_letter(len(master_headers) - 4)
        master.conditional_formatting.add(
            f"{status_col}2:{status_col}{master.max_row}",
            FormulaRule(
                formula=[f'{status_col}2="draft"'], fill=PatternFill("solid", fgColor="FCE4D6")
            ),
        )
        master.conditional_formatting.add(
            f"{status_col}2:{status_col}{master.max_row}",
            FormulaRule(
                formula=[f'{status_col}2="submitted"'], fill=PatternFill("solid", fgColor="E2F0D9")
            ),
        )

    elector_validation = wb.create_sheet("Elector Validation")
    _style_header(
        elector_validation,
        [
            "Voter Name",
            "Voter Record Status",
            "Consent Eligibility",
            "Data Quality Reason",
            "Booth Number",
            "Electoral Serial Number",
            "Elector ID",
            "Elector Booth ID",
            "Assignment Booth ID",
        ],
    )
    for identity in identity_records.values():
        assignment = identity["assignment"]
        booth = identity["booth"]
        elector = identity["elector"]
        voter_status = str(identity["voter_status"])
        elector_validation.append(
            [
                safe_excel_cell(elector.full_name if elector else ""),
                safe_excel_cell(voter_status),
                safe_excel_cell(identity["consent_eligibility"]),
                safe_excel_cell(voter_status.partition(" — ")[2]),
                safe_excel_cell(booth.code),
                safe_excel_cell(elector.serial_number if elector else ""),
                safe_excel_cell(str(elector.id) if elector else ""),
                safe_excel_cell(str(elector.booth_id) if elector else ""),
                safe_excel_cell(str(assignment.booth_id)),
            ]
        )
    _finish_sheet(elector_validation, table_name="ElectorValidation")
    if elector_validation.max_row > 1:
        for color, fill in (
            ("GREEN", "E2F0D9"),
            ("YELLOW", "FFF2CC"),
            ("RED", "F4CCCC"),
            ("GREY", "D9E1F2"),
        ):
            elector_validation.conditional_formatting.add(
                f"B2:B{elector_validation.max_row}",
                FormulaRule(
                    formula=[f'LEFT(B2,{len(color)})="{color}"'],
                    fill=PatternFill("solid", fgColor=fill),
                ),
            )
        for formula, color in (
            ('LEFT(C2,8)="ELIGIBLE"', "E2F0D9"),
            ('LEFT(C2,10)="INELIGIBLE"', "F4CCCC"),
            ('LEFT(C2,12)="NOT VERIFIED"', "FFF2CC"),
        ):
            elector_validation.conditional_formatting.add(
                f"C2:C{elector_validation.max_row}",
                FormulaRule(formula=[formula], fill=PatternFill("solid", fgColor=color)),
            )

    metadata = wb.create_sheet("Visit Metadata")
    _style_header(
        metadata,
        [
            "Anonymous Visit Reference",
            "Booth Number",
            "Consent Eligibility",
            "Surveyor",
            "Questionnaire Version",
            "Visit Number",
            "Consent Timestamp (IST)",
            "Status",
            "Started At (IST)",
            "Last Saved At (IST)",
            "Submitted At (IST)",
        ],
    )
    for record in visit_records:
        visit = record["visit"]
        consent = record["consent"]
        booth = record["booth"]
        worker = record["worker"]
        survey_version = record["survey_version"]
        metadata.append(
            [
                safe_excel_cell(value)
                for value in [
                    _visit_reference(visit.id),
                    booth.code,
                    record["consent_eligibility"],
                    worker.display_name,
                    f"{survey_version.code} v{survey_version.version_number}",
                    visit.visit_number,
                    _fmt_ist(consent.recorded_at) if consent else _fmt_ist(visit.consented_at),
                    visit.status,
                    _fmt_ist(visit.started_at),
                    _fmt_ist(visit.last_saved_at),
                    _fmt_ist(visit.submitted_at),
                ]
            ]
        )
    _finish_sheet(metadata, table_name="VisitMetadata")

    detail = wb.create_sheet("Response Detail")
    _style_header(
        detail,
        [
            "Anonymous Visit Reference",
            "Booth Number",
            "Question Key",
            "Question",
            "Answer",
            "Selected Options",
            "Questionnaire Version",
            "Timestamp (IST)",
            "Data Use Status",
        ],
    )
    for response_record in response_detail_records:
        visit = response_record["visit"]
        survey_version = response_record["survey_version"]
        question = response_record["question"]
        response = response_record["response"]
        booth = response_record["booth"]
        detail.append(
            [
                safe_excel_cell(value)
                for value in [
                    _visit_reference(visit.id),
                    booth.code,
                    question.question_key,
                    question.prompt_text,
                    response_record["answer"],
                    response_record["selected_options"],
                    f"{survey_version.code} v{survey_version.version_number}",
                    _fmt_ist(response.updated_at),
                    response_record["data_use_status"],
                ]
            ]
        )
    _finish_sheet(detail, table_name="ResponseDetail")

    quality = wb.create_sheet("Data Quality")
    _style_header(quality, ["Check", "Count", "Notes"])
    submitted = sum(v.status == "submitted" for v, *_ in rows)
    quality_rows = [
        ("Total visits", len(rows), "Visits included under the applied filters."),
        ("Submitted visits", submitted, "Status is submitted."),
        ("Draft visits", len(rows) - submitted, "Status is draft."),
        (
            "Visits missing voter links",
            missing_voter,
            "No elector resolved through assignment.elector_id.",
        ),
        (
            "Visits missing or lacking granted consent",
            missing_consent,
            "Consent disposition absent or not granted.",
        ),
        (
            "Visits with unanswered questions",
            missing_answers,
            "At least one questionnaire question has no response.",
        ),
        (
            "Responses with unknown question",
            sum(
                1
                for rs in responses_by_visit.values()
                for r in rs
                if r.question_id not in question_by_id
            ),
            "Response question is not in the loaded questionnaire versions.",
        ),
        (
            "Selected options with unknown question option",
            sum(
                1
                for sels in selected_by_response.values()
                for option_id, _ in sels
                if not any(option_id in values for values in options_by_question.values())
            ),
            "Unresolved options are excluded from answer labels.",
        ),
    ]
    for row in quality_rows:
        quality.append([safe_excel_cell(x) for x in row])
    _finish_sheet(quality)

    data_quality_summary = wb.create_sheet("Data Quality Summary")
    _style_header(data_quality_summary, ["Validation / Consent State", "Count", "Rule"])
    status_summary_rows = [
        (
            "Matched",
            voter_status_counts["matched"],
            "GREEN: exact elector ID; assignment, elector, household booth, and booth-scoped serial are consistent. This is identity only.",
        ),
        (
            "Unmatched",
            voter_status_counts["unmatched"],
            "YELLOW: assignment has no elector_id; identity is not inferred from names.",
        ),
        (
            "Ambiguous",
            voter_status_counts["ambiguous"],
            "YELLOW: linked record has a booth, serial, or identity inconsistency.",
        ),
        (
            "Workflow-ineligible identity records",
            voter_status_counts["workflow_ineligible"],
            "RED: assignment or household is in a persisted ineligible workflow state.",
        ),
        (
            "Source unavailable",
            voter_status_counts["source_unavailable"],
            "GREY: assignment references an elector ID whose source row is unavailable.",
        ),
        (
            "Consent eligible",
            consent_counts["eligible"],
            "Explicit granted disposition and an eligible assignment/household state.",
        ),
        (
            "Consent-ineligible",
            consent_counts["ineligible"],
            "Explicitly declined disposition or an ineligible assignment/household state.",
        ),
        (
            "Consent not verified",
            consent_counts["not_verified"],
            "Missing or unrecognized disposition; related response values are withheld.",
        ),
        (
            "Response rows withheld",
            withheld_response_count,
            "Original responses remain stored; answer text/options are omitted without verified eligibility.",
        ),
    ]
    for row in status_summary_rows:
        data_quality_summary.append([safe_excel_cell(value) for value in row])
    data_quality_summary.append(
        ["Total visits", len(rows), "All visits selected by export filters."]
    )
    _finish_sheet(data_quality_summary)

    summary = wb.create_sheet("Executive Summary")
    _style_header(summary, ["Metric", "Value"])
    summary_rows = [
        ("Export generated (IST)", _fmt_ist(datetime.now(UTC))),
        ("Environment", environment_name),
        ("Period start", period_start.isoformat() if period_start else "All"),
        ("Period end", period_end.isoformat() if period_end else "All"),
        ("Status filter", status or "all"),
        ("Visits", len(rows)),
        ("Submitted", submitted),
        ("Draft", len(rows) - submitted),
    ]
    for row in summary_rows:
        summary.append([safe_excel_cell(x) for x in row])
    _finish_sheet(summary)

    survey_summary = wb.create_sheet("Survey Summary")
    _style_header(survey_summary, ["Metric", "Value"])
    for label, value in [
        ("Export Timestamp (IST)", _fmt_ist(datetime.now(UTC))),
        ("Timezone", "Asia/Kolkata (IST)"),
        ("Environment", environment_name),
        ("Total Visits", len(rows)),
        ("Submitted Visits", submitted),
        ("Draft Visits", len(rows) - submitted),
        ("Distinct Surveyors", len({worker.id for _, _, _, _, worker, *_ in rows})),
        ("Distinct Booths", len({booth.id for _, _, booth, *_ in rows})),
    ]:
        survey_summary.append([safe_excel_cell(label), safe_excel_cell(value)])
    _finish_sheet(survey_summary)

    exceptions = wb.create_sheet("Voter Lookup Exceptions")
    _style_header(
        exceptions,
        [
            "Voter Name",
            "Booth Number",
            "Voter Record Status",
            "Consent Eligibility",
            "Data Quality Reason",
        ],
    )
    for identity in identity_records.values():
        if identity["voter_category"] != "matched":
            elector = identity["elector"]
            booth = identity["booth"]
            voter_status = str(identity["voter_status"])
            exceptions.append(
                [
                    safe_excel_cell(elector.full_name if elector else ""),
                    safe_excel_cell(booth.code),
                    safe_excel_cell(voter_status),
                    safe_excel_cell(identity["consent_eligibility"]),
                    safe_excel_cell(voter_status.partition(" — ")[2]),
                ]
            )
    _finish_sheet(exceptions)

    diary = wb.create_sheet("Diary Backfill Template")
    _style_header(
        diary,
        [
            "Survey Date (IST)",
            "Booth Number",
            "Surveyor Name",
            "Respondent Name (As Written in Diary)",
            "Locality / House No.",
            "Manual Verification Status",
            "Diary Reference / Page",
            "Notes",
        ],
    )
    _finish_sheet(diary)

    dictionary = wb.create_sheet("Data Dictionary")
    _style_header(dictionary, ["Field / Sheet", "Description", "Values / Format"])
    for row in [
        (
            "Voter Name",
            "Electoral-roll name in the separate Elector Validation worksheet.",
            "Never placed beside survey answers.",
        ),
        (
            "Voter Record Status",
            "Exact-ID, booth, serial, and persisted workflow validation.",
            "Identity status only; consent eligibility is separately reported.",
        ),
        (
            "Consent Eligibility",
            "Separate persisted data-use decision for answers.",
            "Only explicit granted consent permits answer export.",
        ),
        (
            "Anonymous Visit Reference",
            "Stable pseudonymous visit token in response worksheets.",
            "No elector or assignment UUID is exported with answers.",
        ),
        (
            "Question columns",
            "Dynamic union of questions for exported questionnaire versions.",
            "Display order; version-qualified when wording differs.",
        ),
        ("Survey Status", "Visit lifecycle status.", "draft | submitted"),
        (
            "Data Quality",
            "Counts of visits and relationship/answer gaps.",
            "Diagnostic; names are not included.",
        ),
        (
            "Data Quality Summary",
            "Separate identity counts, consent counts, and withheld response counts.",
            "Contains no respondent names or survey answers.",
        ),
    ]:
        dictionary.append([safe_excel_cell(value) for value in row])
    _finish_sheet(dictionary)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue(), {
        "total_visits": len(rows),
        "submitted_visits": submitted,
        "draft_visits": len(rows) - submitted,
        "missing_voter_links": missing_voter,
        "matched_voter_links": voter_status_counts["matched"],
        "unmatched_voter_links": voter_status_counts["unmatched"],
        "ambiguous_voter_links": voter_status_counts["ambiguous"],
        "workflow_ineligible": voter_status_counts["workflow_ineligible"],
        "consent_eligible": consent_counts["eligible"],
        "consent_ineligible": consent_counts["ineligible"],
        "consent_not_verified": consent_counts["not_verified"],
        "responses_withheld": withheld_response_count,
        "source_unavailable": voter_status_counts["source_unavailable"],
    }
