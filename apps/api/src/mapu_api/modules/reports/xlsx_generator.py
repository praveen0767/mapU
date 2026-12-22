"""Institutional XLSX workbook generator for mapU aggregate reports."""

import re
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from mapu_api.modules.intelligence.domain.metrics import METRIC_DEFINITIONS
from mapu_api.modules.intelligence.schemas import MetricValue
from mapu_api.modules.reports.service import WORKSHEET_NAMES, AssembledReport

# mapU institutional palette (RGB hex without '#')
NAVY_FILL = PatternFill("solid", fgColor="0B1F49")
SECONDARY_NAVY_FILL = PatternFill("solid", fgColor="102A5C")
TINT_FILL = PatternFill("solid", fgColor="EAF0F8")
GOLD_FILL = PatternFill("solid", fgColor="D4B875")
SUPPRESSED_FILL = PatternFill("solid", fgColor="FEF3C7")

TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="E2E7EF")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="0B1F49")
BODY_FONT = Font(name="Calibri", size=10, color="172033")
SUPPRESSED_FONT = Font(name="Calibri", size=10, bold=True, color="76591F")
MUTED_FONT = Font(name="Calibri", size=9, italic=True, color="667085")

THIN_BORDER = Border(
    left=Side(style="thin", color="E2E7EF"),
    right=Side(style="thin", color="E2E7EF"),
    top=Side(style="thin", color="E2E7EF"),
    bottom=Side(style="thin", color="E2E7EF"),
)

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_excel_cell(value: object) -> object:
    """Prevent Excel/CSV formula injection on untrusted or source-controlled strings."""
    if not isinstance(value, str):
        return value
    stripped = value.lstrip(" ")
    if stripped and stripped[0] in _FORMULA_PREFIXES:
        return f"'{value}"
    return value


def build_safe_filename(constituency_code: str, generated_date: str) -> str:
    safe_code = re.sub(r"[^A-Za-z0-9_-]+", "-", constituency_code).strip("-").lower() or "scope"
    return f"mapu-report-{safe_code[:40]}-{generated_date}.xlsx"


def _period_str(report: AssembledReport) -> str:
    s = report.period_start.isoformat() if report.period_start else "All dates"
    e = report.period_end.isoformat() if report.period_end else "All dates"
    if not report.period_start and not report.period_end:
        return "All available dates"
    return f"{s} to {e}"


def _format_suppression(reason: str | None) -> str:
    labels = {
        "below_minimum_cell_size": "Suppressed (below provisional N=10)",
        "complementary_suppression": "Suppressed (complementary)",
        "differencing_risk": "Suppressed (differencing risk)",
    }
    return labels.get(reason or "", "Suppressed")


def _style_banner(ws: Worksheet, title: str, subtitle: str, col_count: int) -> None:
    end_col = get_column_letter(max(col_count, 4))
    ws.merge_cells(f"A1:{end_col}1")
    ws.merge_cells(f"A2:{end_col}2")
    ws["A1"] = sanitize_excel_cell(title)
    ws["A1"].font = TITLE_FONT
    ws["A1"].fill = NAVY_FILL
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 26

    ws["A2"] = sanitize_excel_cell(subtitle)
    ws["A2"].font = SUBTITLE_FONT
    ws["A2"].fill = SECONDARY_NAVY_FILL
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 18


def _write_table_header(ws: Worksheet, row_idx: int, headers: list[str]) -> None:
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=sanitize_excel_cell(text))
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[row_idx].height = 22
    ws.freeze_panes = f"A{row_idx + 1}"
    end_col = get_column_letter(len(headers))
    ws.auto_filter.ref = f"A{row_idx}:{end_col}{row_idx}"


def _autosize_columns(ws: Worksheet, min_width: int = 12, max_width: int = 48) -> None:
    for col_cells in ws.columns:
        first_cell = col_cells[0]
        col_letter = get_column_letter(first_cell.column)
        longest = min_width
        for cell in col_cells:
            if cell.row in (1, 2):
                continue
            val = "" if cell.value is None else str(cell.value)
            longest = max(longest, min(len(val) + 3, max_width))
        ws.column_dimensions[col_letter].width = longest


def _write_metric_cell(ws: Worksheet, row: int, col: int, m: MetricValue | None) -> None:
    cell = ws.cell(row=row, column=col)
    cell.border = THIN_BORDER
    if m is None:
        cell.value = "—"
        cell.font = MUTED_FONT
        return
    if m.suppressed:
        cell.value = _format_suppression(m.suppression_reason)
        cell.font = SUPPRESSED_FONT
        cell.fill = SUPPRESSED_FILL
        return
    if m.denominator == 0 or m.ratio is None:
        cell.value = f"{m.numerator or 0} / {m.denominator or 0}"
        cell.font = BODY_FONT
        return
    cell.value = m.ratio
    cell.number_format = "0.0%"
    cell.font = BODY_FONT


def _populate_executive_summary(ws: Worksheet, report: AssembledReport) -> None:
    _style_banner(
        ws,
        f"mapU Executive Summary — {report.constituency_code}",
        f"Scope: {report.scope_label} | Period: {_period_str(report)} | Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        6,
    )

    sup = report.operational.suppression
    meta_rows = [
        ("Reporting Constituency", f"{report.constituency_code} — {report.constituency_name}"),
        ("Authorised Scope", report.scope_label),
        ("Reporting Period", _period_str(report)),
        ("Generated Timestamp (UTC)", report.generated_at.strftime("%Y-%m-%d %H:%M:%S UTC")),
        ("Authorised Booths in Scope", report.operational.total_booths),
        (
            "Suppression Policy",
            f"Provisional N={sup.min_cell_size} ({sup.policy_version}, {sup.policy_status})"
            if sup
            else "Provisional N=10",
        ),
        ("Historical Election Context", report.historical_context.status.upper()),
        ("Data-Quality Limitations", report.operational.limitations),
    ]
    row = 4
    for label, val in meta_rows:
        c1 = ws.cell(row=row, column=1, value=sanitize_excel_cell(label))
        c1.font = SECTION_FONT
        c1.fill = TINT_FILL
        c1.border = THIN_BORDER
        c2 = ws.cell(row=row, column=2, value=sanitize_excel_cell(val))
        c2.font = BODY_FONT
        c2.border = THIN_BORDER
        row += 1

    row += 1
    headers = ["Metric", "Numerator", "Denominator", "Rate / Share", "Status", "Definition"]
    _write_table_header(ws, row, headers)
    row += 1

    for m in report.operational.summary_metrics:
        defn = METRIC_DEFINITIONS.get(m.metric_id)
        label = defn.label if defn else m.metric_id
        ws.cell(row=row, column=1, value=sanitize_excel_cell(label)).font = BODY_FONT
        c_num = ws.cell(row=row, column=2)
        c_den = ws.cell(row=row, column=3)
        c_rat = ws.cell(row=row, column=4)
        c_st = ws.cell(row=row, column=5)
        ws.cell(row=row, column=6, value=sanitize_excel_cell(m.definition)).font = BODY_FONT

        if m.suppressed:
            c_num.value = "Suppressed"
            c_den.value = "Suppressed" if m.denominator is None else m.denominator
            c_rat.value = "Suppressed"
            c_st.value = _format_suppression(m.suppression_reason)
            for c in (c_num, c_den, c_rat, c_st):
                c.font = SUPPRESSED_FONT
                c.fill = SUPPRESSED_FILL
        else:
            c_num.value = m.numerator
            c_num.number_format = "#,##0"
            c_den.value = m.denominator
            c_den.number_format = "#,##0"
            if m.ratio is not None and m.denominator:
                c_rat.value = m.ratio
                c_rat.number_format = "0.0%"
            else:
                c_rat.value = "N/A (0 denominator)"
            c_st.value = "Visible"
            for c in (c_num, c_den, c_rat, c_st):
                c.font = BODY_FONT

        for col_i in range(1, 7):
            ws.cell(row=row, column=col_i).border = THIN_BORDER
        row += 1

    _autosize_columns(ws)


def _populate_booth_coverage(ws: Worksheet, report: AssembledReport) -> None:
    _style_banner(
        ws,
        "Booth Coverage — Verified mapU Registry",
        f"Scope: {report.scope_label} | Period: {_period_str(report)}",
        7,
    )
    headers = [
        "Booth Code",
        "Official Polling-Station Name",
        "Assigned Share",
        "Unassigned Share",
        "Visit 1 Progress",
        "Visit 2 Progress",
        "Pending Share",
    ]
    _write_table_header(ws, 4, headers)

    row = 5
    for item in report.operational.items:
        by_id = {m.metric_id: m for m in item.metrics}
        name = report.booth_names_by_code.get(item.booth_code, "")
        ws.cell(row=row, column=1, value=sanitize_excel_cell(item.booth_code)).font = BODY_FONT
        ws.cell(row=row, column=2, value=sanitize_excel_cell(name)).font = BODY_FONT
        ws.cell(row=row, column=1).border = THIN_BORDER
        ws.cell(row=row, column=2).border = THIN_BORDER

        _write_metric_cell(ws, row, 3, by_id.get("references_assigned_share"))
        _write_metric_cell(ws, row, 4, by_id.get("unassigned_references"))
        _write_metric_cell(ws, row, 5, by_id.get("visit_1_progress"))
        _write_metric_cell(ws, row, 6, by_id.get("visit_2_progress"))
        _write_metric_cell(ws, row, 7, by_id.get("pending_assignments"))
        row += 1

    _autosize_columns(ws)


def _populate_metric_subset_sheet(
    ws: Worksheet,
    report: AssembledReport,
    *,
    title: str,
    metric_ids: tuple[str, ...],
) -> None:
    _style_banner(
        ws,
        title,
        f"Scope: {report.scope_label} | Period: {_period_str(report)}",
        6,
    )
    headers = ["Metric", "Numerator", "Denominator", "Rate", "Suppression Status", "Definition"]
    _write_table_header(ws, 4, headers)

    by_id = {m.metric_id: m for m in report.operational.summary_metrics}
    row = 5
    for mid in metric_ids:
        m = by_id.get(mid)
        if m is None:
            continue
        defn = METRIC_DEFINITIONS.get(mid)
        ws.cell(
            row=row, column=1, value=sanitize_excel_cell(defn.label if defn else mid)
        ).font = BODY_FONT
        c_num = ws.cell(row=row, column=2)
        c_den = ws.cell(row=row, column=3)
        c_rat = ws.cell(row=row, column=4)
        c_st = ws.cell(row=row, column=5)
        ws.cell(row=row, column=6, value=sanitize_excel_cell(m.definition)).font = BODY_FONT
        if m.suppressed:
            c_num.value = "Suppressed"
            c_den.value = "Suppressed" if m.denominator is None else m.denominator
            c_rat.value = "Suppressed"
            c_st.value = _format_suppression(m.suppression_reason)
            for c in (c_num, c_den, c_rat, c_st):
                c.font = SUPPRESSED_FONT
                c.fill = SUPPRESSED_FILL
        else:
            c_num.value = m.numerator
            c_num.number_format = "#,##0"
            c_den.value = m.denominator
            c_den.number_format = "#,##0"
            if m.ratio is not None and m.denominator:
                c_rat.value = m.ratio
                c_rat.number_format = "0.0%"
            else:
                c_rat.value = "N/A (0 denominator)"
            c_st.value = "Visible"
            for c in (c_num, c_den, c_rat, c_st):
                c.font = BODY_FONT
        for col_i in range(1, 7):
            ws.cell(row=row, column=col_i).border = THIN_BORDER
        row += 1

    _autosize_columns(ws)


def _populate_community_issues(ws: Worksheet, report: AssembledReport) -> None:
    _style_banner(
        ws,
        "Community Issues — Aggregate Structured Responses",
        f"Scope: {report.scope_label} | Period: {_period_str(report)} | No raw survey answers included",
        9,
    )
    headers = [
        "Survey Instrument",
        "Question Key",
        "Question Prompt",
        "Issue Category",
        "Frequency",
        "Denominator",
        "Share",
        "Suppression Status",
        "Source Reference",
    ]
    _write_table_header(ws, 4, headers)

    row = 5
    for q in report.community_issues.items:
        survey_label = f"{q.survey_code} v{q.survey_version_number}"
        source_ref = (
            q.source_reference
            or f"survey_version:{q.survey_code}:v{q.survey_version_number}:{q.question_key}"
        )
        for cat in q.categories:
            ws.cell(row=row, column=1, value=sanitize_excel_cell(survey_label)).font = BODY_FONT
            ws.cell(row=row, column=2, value=sanitize_excel_cell(q.question_key)).font = BODY_FONT
            ws.cell(row=row, column=3, value=sanitize_excel_cell(q.prompt_text)).font = BODY_FONT
            ws.cell(
                row=row, column=4, value=sanitize_excel_cell(cat.category_label)
            ).font = BODY_FONT
            c_cnt = ws.cell(row=row, column=5)
            c_den = ws.cell(row=row, column=6)
            c_shr = ws.cell(row=row, column=7)
            c_st = ws.cell(row=row, column=8)
            ws.cell(row=row, column=9, value=sanitize_excel_cell(source_ref)).font = MUTED_FONT

            if cat.suppressed or q.total_suppressed:
                reason = cat.suppression_reason or q.suppression_reason
                c_cnt.value = "Suppressed"
                c_den.value = "Suppressed" if q.total_suppressed else q.total_responses
                c_shr.value = "Suppressed"
                c_st.value = _format_suppression(reason)
                for c in (c_cnt, c_den, c_shr, c_st):
                    c.font = SUPPRESSED_FONT
                    c.fill = SUPPRESSED_FILL
            else:
                c_cnt.value = cat.count
                c_cnt.number_format = "#,##0"
                c_den.value = q.total_responses
                c_den.number_format = "#,##0"
                if cat.share is not None and q.total_responses:
                    c_shr.value = cat.share
                    c_shr.number_format = "0.0%"
                else:
                    c_shr.value = "N/A (0 denominator)"
                c_st.value = "Visible"
                for c in (c_cnt, c_den, c_shr, c_st):
                    c.font = BODY_FONT

            for col_i in range(1, 10):
                ws.cell(row=row, column=col_i).border = THIN_BORDER
            row += 1

    _autosize_columns(ws)


def _populate_insights(ws: Worksheet, report: AssembledReport) -> None:
    _style_banner(
        ws,
        "Evidence & Insights — Deterministic Backend Rules",
        f"Scope: {report.scope_label} | Period: {_period_str(report)}",
        8,
    )
    headers = [
        "Insight ID",
        "Category",
        "Explanation",
        "Numerator",
        "Denominator",
        "Supporting Metrics",
        "Evidence References",
        "Data-Quality Qualification",
    ]
    _write_table_header(ws, 4, headers)

    row = 5
    for item in report.insights.items:
        vals = [
            item.insight_id,
            item.category,
            item.description,
            item.numerator,
            item.denominator,
            ", ".join(item.metric_ids),
            ", ".join(item.evidence_refs),
            item.data_quality_note,
        ]
        for col_i, val in enumerate(vals, start=1):
            c = ws.cell(row=row, column=col_i, value=sanitize_excel_cell(val))
            c.font = BODY_FONT
            c.border = THIN_BORDER
            if col_i in (4, 5):
                c.number_format = "#,##0"
        row += 1

    _autosize_columns(ws)


def _populate_historical_context(ws: Worksheet, report: AssembledReport) -> None:
    _style_banner(
        ws,
        "Historical Election Context",
        f"Scope: {report.scope_label} | Missing values are explicitly marked Unavailable, never zero",
        4,
    )
    hc = report.historical_context
    rows = [
        ("Availability Status", "Available" if hc.status == "available" else "Unavailable"),
        ("Explanation", hc.reason),
        ("Election Year", hc.election_year if hc.election_year is not None else "Unavailable"),
        ("Election Type", hc.election_type or "Unavailable"),
        ("Observation Period", hc.observation_period or "Unavailable"),
        ("Official Source Reference", hc.source_reference or "Unavailable"),
        ("Source SHA-256 Checksum", hc.source_sha256 or "Unavailable"),
    ]
    row = 4
    for label, val in rows:
        c1 = ws.cell(row=row, column=1, value=sanitize_excel_cell(label))
        c1.font = SECTION_FONT
        c1.fill = TINT_FILL
        c1.border = THIN_BORDER
        c2 = ws.cell(row=row, column=2, value=sanitize_excel_cell(val))
        c2.font = BODY_FONT
        c2.border = THIN_BORDER
        row += 1
    _autosize_columns(ws)


def _populate_data_dictionary(ws: Worksheet, report: AssembledReport) -> None:
    _style_banner(
        ws,
        "Data Dictionary, Privacy Policy & Provenance",
        f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')} | Local Synthetic Development Build",
        6,
    )
    headers = [
        "Metric ID",
        "Domain",
        "Label",
        "Numerator Definition",
        "Denominator Definition",
        "Full Formula / Definition",
    ]
    _write_table_header(ws, 4, headers)

    row = 5
    for d in METRIC_DEFINITIONS.values():
        vals = [
            d.metric_id,
            d.domain,
            d.label,
            d.numerator_label,
            d.denominator_label,
            d.definition,
        ]
        for col_i, val in enumerate(vals, start=1):
            c = ws.cell(row=row, column=col_i, value=sanitize_excel_cell(val))
            c.font = BODY_FONT
            c.border = THIN_BORDER
        row += 1

    row += 1
    sup = report.operational.suppression
    notes = [
        (
            "Privacy Suppression Policy",
            f"{sup.policy_version} ({sup.policy_status})" if sup else "provisional-min10-v1",
        ),
        (
            "Minimum Cell Threshold",
            f"N={sup.min_cell_size} (provisional pending Privacy Owner approval)"
            if sup
            else "N=10",
        ),
        (
            "Google Drive Integration",
            f"{report.drive_status.status}: {report.drive_status.message}",
        ),
        (
            "Data Policy",
            "Aggregate metrics only. No household references, voter identities, or raw responses exported.",
        ),
    ]
    for label, val in notes:
        c1 = ws.cell(row=row, column=1, value=sanitize_excel_cell(label))
        c1.font = SECTION_FONT
        c1.fill = TINT_FILL
        c1.border = THIN_BORDER
        c2 = ws.cell(row=row, column=2, value=sanitize_excel_cell(val))
        c2.font = BODY_FONT
        c2.border = THIN_BORDER
        row += 1

    _autosize_columns(ws)


def generate_report_xlsx(report: AssembledReport) -> bytes:
    """Render an AssembledReport into a formatted, formula-safe XLSX binary payload."""
    wb = Workbook()
    # Rename default active sheet and create all 8 sheets in canonical order
    first_ws = wb.active
    assert first_ws is not None
    first_ws.title = WORKSHEET_NAMES[0]
    sheets: dict[str, Worksheet] = {WORKSHEET_NAMES[0]: first_ws}
    for name in WORKSHEET_NAMES[1:]:
        sheets[name] = wb.create_sheet(title=name)

    _populate_executive_summary(sheets["Executive Summary"], report)
    _populate_booth_coverage(sheets["Booth Coverage"], report)
    _populate_metric_subset_sheet(
        sheets["Assignment Progress"],
        report,
        title="Assignment Progress",
        metric_ids=(
            "references_assigned_share",
            "unassigned_references",
            "pending_assignments",
            "declined_consent_share",
        ),
    )
    _populate_metric_subset_sheet(
        sheets["Survey Completion"],
        report,
        title="Survey Completion",
        metric_ids=(
            "visit_1_progress",
            "visit_2_progress",
            "completed_submissions",
            "pending_assignments",
        ),
    )
    _populate_community_issues(sheets["Community Issues"], report)
    _populate_insights(sheets["Evidence & Insights"], report)
    _populate_historical_context(sheets["Historical Context"], report)
    _populate_data_dictionary(sheets["Data Dictionary & Sources"], report)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
