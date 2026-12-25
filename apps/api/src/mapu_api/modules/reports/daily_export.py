"""Consent-aware, voter-linked survey workbook export (timestamps shown in IST)."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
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
from mapu_api.modules.surveys.models import ResponseSelectedOption, Visit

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
    """Classify only persisted workflow and relational integrity states."""
    consent_declined = consent is not None and consent.outcome == "declined"
    ineligible = (
        consent_declined
        or assignment.status in {"declined", "cancelled", "reassigned"}
        or (household is not None and household.status in {"declined", "inactive"})
    )
    if ineligible:
        reason = "Consent declined" if consent_declined else "Record ineligible"
        return f"RED — {reason}", "consent_ineligible"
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

    wb = Workbook()
    master = wb.active
    master.title = "Master Survey Responses"
    master_headers = (
        [
            "Voter Name",
            "Voter Record Status",
            "Booth Number",
            "Electoral Serial Number",
        ]
        + [label for _, label, _ in question_columns]
        + [
            "Respondent Name",
            "Respondent Name Consent",
            "Village / Locality",
            "Elector ID",
            "Elector Booth ID",
            "Assignment Booth ID",
            "Surveyor",
            "Surveyor ID",
            "Assignment ID",
            "Visit ID",
            "Visit Number",
            "Consent Status",
            "Consent Timestamp (IST)",
            "Survey Status",
            "Survey Started At (IST)",
            "Survey Submitted At (IST)",
            "Questionnaire Version",
        ]
    )
    _style_header(master, master_headers)
    question_column_index = {key: idx for idx, (_, _, key) in enumerate(question_columns, start=5)}
    missing_voter = missing_consent = missing_answers = 0
    voter_status_counts = {
        "matched": 0,
        "unmatched": 0,
        "ambiguous": 0,
        "consent_ineligible": 0,
        "source_unavailable": 0,
    }
    for v, a, booth, _constituency, worker, sv, household, elector in rows:
        consent = consent_by_assignment.get(a.id)
        status_text, status_category = _voter_record_status(
            a,
            elector,
            household,
            consent,
            duplicate_serial=(
                elector is not None
                and (elector.booth_id, elector.serial_number) in duplicate_serial_pairs
            ),
        )
        voter_status_counts[status_category] += 1
        if elector is None:
            missing_voter += 1
        if consent is None or consent.outcome != "granted":
            missing_consent += 1
        answer_cells: dict[int, object] = {}
        seen_answers: set[UUID] = set()
        for response in responses_by_visit.get(v.id, []):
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
            key = f"{question.question_key}|{question.prompt_text}"
            if answer != "":
                answer_cells[question_column_index[key]] = safe_excel_cell(answer)
        if len(seen_answers) < len(questions_by_version.get(sv.id, [])):
            missing_answers += 1
        respondent_name_allowed = bool(v.respondent_name and v.respondent_name_consent_at)
        values: list[object] = [
            elector.full_name if elector else "",
            status_text,
            booth.code,
            elector.serial_number if elector else "",
        ]
        values.extend(answer_cells.get(i, "") for i in range(5, 5 + len(question_columns)))
        values.extend(
            [
                v.respondent_name if respondent_name_allowed else "",
                "Granted"
                if respondent_name_allowed
                else (
                    "Not recorded" if v.respondent_name_consent_at is None else "Name not provided"
                ),
                elector.section_name
                if elector
                else (household.reference_code if household else ""),
                str(elector.id) if elector else "",
                str(elector.booth_id) if elector else "",
                str(a.booth_id),
                worker.display_name,
                str(worker.id),
                str(a.id),
                str(v.id),
                v.visit_number,
                consent.outcome if consent else "not_recorded",
                _fmt_ist(consent.recorded_at) if consent else _fmt_ist(v.consented_at),
                v.status,
                _fmt_ist(v.started_at),
                _fmt_ist(v.submitted_at),
                f"{sv.code} v{sv.version_number}",
            ]
        )
        master.append([safe_excel_cell(x) for x in values])
    _finish_sheet(master, table_name="MasterSurveyResponses")
    if master.max_row > 1:
        for color, fill in (
            ("GREEN", "E2F0D9"),
            ("YELLOW", "FFF2CC"),
            ("RED", "F4CCCC"),
            ("GREY", "D9E1F2"),
        ):
            master.conditional_formatting.add(
                f"B2:B{master.max_row}",
                FormulaRule(
                    formula=[f'LEFT(B2,{len(color)})="{color}"'],
                    fill=PatternFill("solid", fgColor=fill),
                ),
            )
        status_col = get_column_letter(len(master_headers) - 3)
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

    metadata = wb.create_sheet("Visit Metadata")
    _style_header(
        metadata,
        [
            "Visit ID",
            "Assignment ID",
            "Household Reference",
            "Booth Number",
            "Elector ID",
            "Elector Booth ID",
            "Assignment Booth ID",
            "Surveyor",
            "Surveyor ID",
            "Questionnaire Version",
            "Visit Number",
            "Consent Status",
            "Consent Timestamp (IST)",
            "Status",
            "Started At (IST)",
            "Last Saved At (IST)",
            "Submitted At (IST)",
        ],
    )
    for v, a, booth, _c, worker, sv, household, _elector in rows:
        consent = consent_by_assignment.get(a.id)
        metadata.append(
            [
                safe_excel_cell(x)
                for x in [
                    str(v.id),
                    str(a.id),
                    household.reference_code if household else "",
                    booth.code,
                    str(_elector.id) if _elector else "",
                    str(_elector.booth_id) if _elector else "",
                    str(a.booth_id),
                    worker.display_name,
                    str(worker.id),
                    f"{sv.code} v{sv.version_number}",
                    v.visit_number,
                    consent.outcome if consent else "not_recorded",
                    _fmt_ist(consent.recorded_at) if consent else _fmt_ist(v.consented_at),
                    v.status,
                    _fmt_ist(v.started_at),
                    _fmt_ist(v.last_saved_at),
                    _fmt_ist(v.submitted_at),
                ]
            ]
        )
    _finish_sheet(metadata, table_name="VisitMetadata")

    detail = wb.create_sheet("Response Detail")
    _style_header(
        detail,
        [
            "Voter Name",
            "Booth Number",
            "Electoral Serial",
            "Visit ID",
            "Question Key",
            "Question",
            "Answer",
            "Selected Options",
            "Questionnaire Version",
            "Timestamp (IST)",
        ],
    )
    for v, _a, booth, _c, _worker, sv, _household, elector in rows:
        for response in responses_by_visit.get(v.id, []):
            question = question_by_id.get(response.question_id)
            selected = selected_by_response.get(response.id, [])
            if selected:
                answer = "; ".join(label for _, label in selected)
            elif response.text_value is not None:
                answer = response.text_value
            elif response.numeric_value is not None:
                answer = response.numeric_value
            elif response.yes_no_value is not None:
                answer = "Yes" if response.yes_no_value else "No"
            else:
                answer = ""
            detail.append(
                [
                    safe_excel_cell(x)
                    for x in [
                        elector.full_name if elector else "",
                        booth.code,
                        elector.serial_number if elector else "",
                        str(v.id),
                        question.question_key if question else "",
                        question.prompt_text if question else "",
                        answer,
                        "; ".join(label for _, label in selected),
                        f"{sv.code} v{sv.version_number}",
                        _fmt_ist(response.updated_at),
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
    _style_header(data_quality_summary, ["Voter Record Status", "Count", "Rule"])
    status_summary_rows = [
        (
            "Matched",
            voter_status_counts["matched"],
            "GREEN: exact elector ID; assignment, elector, household booth, and booth-scoped serial are consistent.",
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
            "Consent-ineligible",
            voter_status_counts["consent_ineligible"],
            "RED: persisted consent was declined or assignment/household state is ineligible.",
        ),
        (
            "Source unavailable",
            voter_status_counts["source_unavailable"],
            "GREY: assignment references an elector ID whose source row is unavailable.",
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
            "Assignment ID",
            "Booth Number",
            "Surveyor",
            "Lookup Status",
            "Reason / Notes",
        ],
    )
    for visit, assignment, booth, _constituency, worker, _version, _household, elector in rows:
        if elector is None:
            exceptions.append(
                [
                    safe_excel_cell(str(assignment.id)),
                    safe_excel_cell(booth.code),
                    safe_excel_cell(worker.display_name),
                    "Missing voter link",
                    "No elector resolved through assignment.elector_id; visit ID " + str(visit.id),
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
            "Electoral-roll name resolved through assignment.elector_id.",
            "Blank when voter linkage is unavailable.",
        ),
        (
            "Voter Record Status",
            "Exact-ID, booth, serial, and persisted workflow validation.",
            "GREEN | YELLOW | RED | GREY; no fuzzy name matching.",
        ),
        ("Booth Number", "Booth code from the assignment's booth.", "Authoritative booth code."),
        ("Electoral Serial Number", "Electoral-roll serial within the booth.", "Integer."),
        (
            "Respondent Name",
            "Shown only when a respondent name and separate consent timestamp are recorded.",
            "Blank otherwise.",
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
            "Counts of voter linkage and consent eligibility classifications.",
            "Matched | Unmatched | Ambiguous | Consent-ineligible | Source unavailable.",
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
        "consent_ineligible": voter_status_counts["consent_ineligible"],
        "source_unavailable": voter_status_counts["source_unavailable"],
    }
