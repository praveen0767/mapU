"""Daily survey Excel export (Asia/Kolkata IST window) with formula-injection protection."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from io import BytesIO
from uuid import UUID
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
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
    if isinstance(value, (int, float, bool)):
        return value
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return f"'{text}"
    return text


def _fmt_ist(dt: datetime | None) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def _style_header(ws, headers: list[str]) -> None:
    ws.append(headers)
    fill = PatternFill(start_color="0F2744", end_color="0F2744", fill_type="solid")
    font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = fill
        cell.font = font
    ws.freeze_panes = "A2"
    last_col = get_column_letter(max(1, len(headers)))
    ws.auto_filter.ref = f"A1:{last_col}1"


def _autofit_columns(ws) -> None:
    for col_idx, col_cells in enumerate(ws.columns, start=1):
        max_len = 0
        for cell in col_cells:
            val = str(cell.value or "")
            first_line = val.split("\n")[0] if val else ""
            max_len = max(max_len, len(first_line))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 14), 52)


def build_daily_survey_workbook(
    db: Session,
    *,
    target_date: date,
    authorized_booth_ids: set[UUID] | None = None,
    environment_name: str = "production",
) -> tuple[bytes, dict[str, int]]:
    start_ist = datetime.combine(target_date, time.min, tzinfo=IST)
    end_ist = start_ist + timedelta(days=1)

    activity_ts = func.coalesce(Visit.submitted_at, Visit.last_saved_at, Visit.started_at)
    stmt = (
        select(Visit, Assignment, Booth, Constituency, User, SurveyVersion, HouseholdReference)
        .join(Assignment, Assignment.id == Visit.assignment_id)
        .join(Booth, Booth.id == Assignment.booth_id)
        .join(Constituency, Constituency.id == Booth.constituency_id)
        .join(User, User.id == Visit.field_worker_id)
        .join(SurveyVersion, SurveyVersion.id == Visit.survey_version_id)
        .outerjoin(HouseholdReference, HouseholdReference.id == Assignment.household_reference_id)
        .where(activity_ts >= start_ist, activity_ts < end_ist)
        .order_by(activity_ts.asc(), Visit.id.asc())
    )
    if authorized_booth_ids is not None:
        if not authorized_booth_ids:
            rows = []
        else:
            stmt = stmt.where(Booth.id.in_(authorized_booth_ids))
            rows = list(db.execute(stmt).all())
    else:
        rows = list(db.execute(stmt).all())

    visit_ids = [v.id for v, *_ in rows]
    assignment_ids = [a.id for _, a, *_ in rows]
    sv_ids = {sv.id for *_, sv, _ in rows}

    # Load questions & options for referenced survey versions
    questions_by_sv: dict[UUID, list[Question]] = {}
    question_by_id: dict[UUID, Question] = {}
    if sv_ids:
        for q in db.scalars(
            select(Question)
            .where(Question.survey_version_id.in_(sv_ids))
            .order_by(Question.display_order.asc())
        ):
            questions_by_sv.setdefault(q.survey_version_id, []).append(q)
            question_by_id[q.id] = q

    option_by_id: dict[UUID, QuestionOption] = {}
    if question_by_id:
        for opt in db.scalars(
            select(QuestionOption).where(QuestionOption.question_id.in_(question_by_id.keys()))
        ):
            option_by_id[opt.id] = opt

    # Load responses & selected options
    responses_by_visit: dict[UUID, list[SurveyResponse]] = {}
    resp_ids: list[UUID] = []
    if visit_ids:
        for r in db.scalars(
            select(SurveyResponse)
            .where(SurveyResponse.visit_id.in_(visit_ids))
            .order_by(SurveyResponse.updated_at.asc())
        ):
            responses_by_visit.setdefault(r.visit_id, []).append(r)
            resp_ids.append(r.id)

    selected_by_resp: dict[UUID, list[QuestionOption]] = {}
    if resp_ids:
        for sel in db.scalars(
            select(ResponseSelectedOption).where(ResponseSelectedOption.response_id.in_(resp_ids))
        ):
            opt = option_by_id.get(sel.option_id)
            if opt is not None:
                selected_by_resp.setdefault(sel.response_id, []).append(opt)

    # Load consent dispositions & electors
    consent_by_asg: dict[UUID, ConsentDisposition] = {}
    if assignment_ids:
        for cd in db.scalars(
            select(ConsentDisposition)
            .where(ConsentDisposition.assignment_id.in_(assignment_ids))
            .order_by(ConsentDisposition.recorded_at.desc())
        ):
            consent_by_asg.setdefault(cd.assignment_id, cd)

    elector_ids = {a.elector_id for _, a, *_ in rows if a.elector_id is not None}
    elector_by_id: dict[UUID, BoothElector] = {}
    if elector_ids:
        for el in db.scalars(select(BoothElector).where(BoothElector.id.in_(elector_ids))):
            elector_by_id[el.id] = el

    wb = Workbook()

    # 1. Survey Summary
    ws_sum = wb.active
    ws_sum.title = "Survey Summary"
    _style_header(ws_sum, ["Metric", "Value"])

    submitted_cnt = sum(1 for v, *_ in rows if v.status == "submitted")
    draft_cnt = sum(1 for v, *_ in rows if v.status == "draft")
    distinct_surveyors = len({u.id for _, _, _, _, u, _, _ in rows})
    distinct_booths = len({b.id for _, _, b, _, _, _, _ in rows})
    distinct_consts = len({c.id for _, _, _, c, _, _, _ in rows})

    summary_rows = [
        ("Survey Date (IST)", target_date.isoformat()),
        ("Export Timestamp (IST)", _fmt_ist(datetime.now(UTC))),
        ("Timezone", "Asia/Kolkata (IST)"),
        ("Environment", environment_name),
        ("Total Saved Visits / Responses", len(rows)),
        ("Completed / Submitted", submitted_cnt),
        ("Partial / Draft", draft_cnt),
        ("Distinct Surveyors", distinct_surveyors),
        ("Distinct Booths Covered", distinct_booths),
        ("Distinct Constituencies Covered", distinct_consts),
    ]
    for k, v in summary_rows:
        ws_sum.append([safe_excel_cell(k), safe_excel_cell(v)])
    _autofit_columns(ws_sum)

    # 2. Survey Responses
    ws_resp = wb.create_sheet("Survey Responses")
    ordered_questions: list[Question] = []
    seen_q_keys: set[str] = set()
    for sv_q_list in questions_by_sv.values():
        for q in sv_q_list:
            if q.question_key not in seen_q_keys:
                seen_q_keys.add(q.question_key)
                ordered_questions.append(q)

    resp_headers = [
        "Visit ID",
        "Assignment ID",
        "Survey Date (IST)",
        "Status",
        "Surveyor",
        "Constituency",
        "Booth Code",
        "Booth Name",
        "Reference Code",
        "Respondent / Elector",
        "Consent Outcome",
        "Questionnaire Version",
        "Started At (IST)",
        "Last Saved At (IST)",
        "Submitted At (IST)",
    ] + [f"Q{q.display_order}: {q.prompt_text}" for q in ordered_questions]
    _style_header(ws_resp, resp_headers)

    for v, a, b, c, u, sv, hr in rows:
        el = elector_by_id.get(a.elector_id) if a.elector_id else None
        cd = consent_by_asg.get(a.id)
        resp_by_qkey: dict[str, str] = {}
        for r in responses_by_visit.get(v.id, []):
            q = question_by_id.get(r.question_id)
            if q is None:
                continue
            opts = selected_by_resp.get(r.id, [])
            if opts:
                val = "; ".join(o.option_label for o in opts)
            elif r.text_value is not None:
                val = r.text_value
            elif r.numeric_value is not None:
                val = str(r.numeric_value)
            elif r.yes_no_value is not None:
                val = "Yes" if r.yes_no_value else "No"
            else:
                val = ""
            resp_by_qkey[q.question_key] = val

        row_vals: list[object] = [
            str(v.id),
            str(a.id),
            target_date.isoformat(),
            v.status,
            u.display_name,
            c.code,
            b.code,
            b.display_name,
            hr.reference_code if hr else "",
            el.full_name if el else "Anonymous / Unlinked",
            cd.outcome if cd else "not_recorded",
            f"{sv.code} v{sv.version_number}",
            _fmt_ist(v.started_at),
            _fmt_ist(v.last_saved_at),
            _fmt_ist(v.submitted_at),
        ]
        for q in ordered_questions:
            row_vals.append(resp_by_qkey.get(q.question_key, ""))
        ws_resp.append([safe_excel_cell(x) for x in row_vals])
    _autofit_columns(ws_resp)

    # 3. Answer Details (preserves multi-select & repeated answers as separate rows)
    ws_det = wb.create_sheet("Answer Details")
    _style_header(
        ws_det,
        [
            "Visit ID",
            "Response ID",
            "Question ID",
            "Question Key",
            "Question Label",
            "Answer Value",
            "Answer Type",
            "Questionnaire Version",
            "Answered At (IST)",
        ],
    )
    answer_detail_count = 0
    for v, _, _, _, _, sv, _ in rows:
        for r in responses_by_visit.get(v.id, []):
            q = question_by_id.get(r.question_id)
            q_key = q.question_key if q else ""
            q_label = q.prompt_text if q else ""
            q_type = q.question_type if q else ""
            sv_label = f"{sv.code} v{sv.version_number}"
            opts = selected_by_resp.get(r.id, [])
            if opts:
                for o in opts:
                    ws_det.append(
                        [
                            safe_excel_cell(str(v.id)),
                            safe_excel_cell(str(r.id)),
                            safe_excel_cell(str(r.question_id)),
                            safe_excel_cell(q_key),
                            safe_excel_cell(q_label),
                            safe_excel_cell(o.option_label),
                            safe_excel_cell(q_type),
                            safe_excel_cell(sv_label),
                            safe_excel_cell(_fmt_ist(r.updated_at)),
                        ]
                    )
                    answer_detail_count += 1
            else:
                val: object = ""
                if r.text_value is not None:
                    val = r.text_value
                elif r.numeric_value is not None:
                    val = r.numeric_value
                elif r.yes_no_value is not None:
                    val = "Yes" if r.yes_no_value else "No"
                ws_det.append(
                    [
                        safe_excel_cell(str(v.id)),
                        safe_excel_cell(str(r.id)),
                        safe_excel_cell(str(r.question_id)),
                        safe_excel_cell(q_key),
                        safe_excel_cell(q_label),
                        safe_excel_cell(val),
                        safe_excel_cell(q_type),
                        safe_excel_cell(sv_label),
                        safe_excel_cell(_fmt_ist(r.updated_at)),
                    ]
                )
                answer_detail_count += 1
    _autofit_columns(ws_det)

    # 4. Voter Lookup Exceptions (empty until manual lookup exceptions are recorded)
    ws_exc = wb.create_sheet("Voter Lookup Exceptions")
    _style_header(
        ws_exc,
        [
            "Exception ID",
            "Assignment ID",
            "Booth Code",
            "Surveyor",
            "Search Term Used",
            "Entered Respondent Name",
            "Locality / House Details",
            "Lookup Status",
            "Reason / Notes",
            "Recorded At (IST)",
        ],
    )
    _autofit_columns(ws_exc)

    # 5. Diary Backfill Template (strictly empty template, requires manual verification)
    ws_diary = wb.create_sheet("Diary Backfill Template")
    _style_header(
        ws_diary,
        [
            "Survey Date (IST)",
            "Booth Code",
            "Surveyor Name",
            "Respondent Name (As Written in Diary)",
            "Locality / House No.",
            "Manual Verification Status (Requires Manual Verification)",
            "Diary Reference / Page",
            "Notes",
        ],
    )
    _autofit_columns(ws_diary)

    # 6. Data Dictionary
    ws_dict = wb.create_sheet("Data Dictionary")
    _style_header(ws_dict, ["Field / Sheet", "Description", "Values / Format"])
    dict_rows = [
        ("Visit ID", "Stable UUID of the survey visit record.", "UUID"),
        ("Status", "Completion state of the visit.", "submitted | draft"),
        ("Survey Date (IST)", "Calendar date in Asia/Kolkata (+05:30).", "YYYY-MM-DD"),
        ("Consent Outcome", "Voluntary respondent consent recorded before survey.", "granted | declined | not_recorded"),
        ("Answer Details", "Normalized one-row-per-answer/option table preserving multi-selects.", "Long format"),
        ("Diary Backfill Template", "Empty template for transcribing physical diary entries; requires manual verification.", "Unpopulated"),
    ]
    for d_row in dict_rows:
        ws_dict.append([safe_excel_cell(x) for x in d_row])
    _autofit_columns(ws_dict)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue(), {
        "total_visits": len(rows),
        "submitted_visits": submitted_cnt,
        "draft_visits": draft_cnt,
        "answer_detail_rows": answer_detail_count,
    }
