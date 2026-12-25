"""Audited read-only & XLSX export endpoints for Phase 4C reporting."""

from contextlib import contextmanager
from datetime import date
from threading import BoundedSemaphore
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.database import get_db
from mapu_api.core.errors import get_request_id
from mapu_api.modules.access_control.dependencies import (
    require_any_role,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_GEOGRAPHY_READ,
    ROLE_ADMIN,
    ROLE_RESEARCHER,
)
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.dependencies import AuthContext
from mapu_api.modules.intelligence.router import _scope_booths, _validate_period
from mapu_api.modules.reports.daily_export import build_daily_survey_workbook
from mapu_api.modules.reports.schemas import (
    DriveIntegrationStatusOut,
    ReportPreviewOut,
    ReportRequest,
)
from mapu_api.modules.reports.service import (
    assemble_constituency_report,
    get_drive_integration_status,
    to_report_preview,
)
from mapu_api.modules.reports.xlsx_generator import (
    build_safe_filename,
    generate_report_xlsx,
)

XLSX_MIME_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_export_slots = BoundedSemaphore(settings.report_export_max_concurrent)


@contextmanager
def _report_export_slot():
    if not _export_slots.acquire(blocking=False):
        raise HTTPException(
            status_code=503,
            detail="A report export is already running. Retry shortly.",
            headers={"Retry-After": "5"},
        )
    try:
        yield
    finally:
        _export_slots.release()


router = APIRouter(prefix="/reports", tags=["Reports"])

_auth_dependencies = [
    Depends(require_permission(PERM_GEOGRAPHY_READ)),
    Depends(require_any_role(ROLE_ADMIN, ROLE_RESEARCHER)),
]


@router.get(
    "/drive-status",
    response_model=DriveIntegrationStatusOut,
    dependencies=_auth_dependencies,
)
def drive_status() -> DriveIntegrationStatusOut:
    return get_drive_integration_status()


@router.get(
    "/preview",
    response_model=ReportPreviewOut,
    dependencies=_auth_dependencies,
)
def preview_report(
    request: Request,
    constituency_id: UUID | None = None,
    booth_id: UUID | None = None,
    survey_version_id: UUID | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> ReportPreviewOut:
    _validate_period(period_start, period_end, "period")
    allowed, scoped = _scope_booths(db, auth, constituency_id, booth_id)
    assembled = assemble_constituency_report(
        db,
        authorized_booth_ids=allowed,
        scoped_booth_ids=scoped,
        constituency_id=constituency_id,
        booth_id=booth_id,
        survey_version_id=survey_version_id,
        period_start=period_start,
        period_end=period_end,
    )
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="report.previewed",
        target_type="constituency" if constituency_id else "scope",
        target_id=constituency_id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    return to_report_preview(assembled)


@router.post(
    "/export.xlsx",
    dependencies=_auth_dependencies,
)
def export_report_xlsx(
    payload: ReportRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> Response:
    with _report_export_slot():
        _validate_period(payload.period_start, payload.period_end, "period")
        allowed, scoped = _scope_booths(db, auth, payload.constituency_id, payload.booth_id)
        assembled = assemble_constituency_report(
            db,
            authorized_booth_ids=allowed,
            scoped_booth_ids=scoped,
            constituency_id=payload.constituency_id,
            booth_id=payload.booth_id,
            survey_version_id=payload.survey_version_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
        )
        xlsx_bytes = generate_report_xlsx(assembled)
    filename = build_safe_filename(
        assembled.constituency_code, assembled.generated_at.strftime("%Y%m%d")
    )

    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="report.xlsx_exported",
        target_type="constituency" if payload.constituency_id else "scope",
        target_id=payload.constituency_id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()

    return Response(
        content=xlsx_bytes,
        media_type=XLSX_MIME_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.get("/daily-survey-export", dependencies=_auth_dependencies)
def export_daily_survey_xlsx(
    request: Request,
    target_date: date | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    status: Literal["all", "draft", "submitted"] | None = None,
    booth_id: UUID | None = None,
    surveyor_id: UUID | None = None,
    visit_number: int | None = Query(default=None, ge=1, le=2),
    survey_version_id: UUID | None = None,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> Response:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from mapu_api.core.config import settings
    from mapu_api.modules.access_control.dependencies import get_authorized_booth_ids

    resolved_date = target_date or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    _validate_period(period_start, period_end, "period")
    allowed_booths = None if ROLE_ADMIN in auth.roles else get_authorized_booth_ids(db, auth)
    if booth_id is not None and allowed_booths is not None and booth_id not in allowed_booths:
        raise HTTPException(status_code=403, detail="Booth is outside your authorised scope.")
    with _report_export_slot():
        xlsx_bytes, _counts = build_daily_survey_workbook(
            db,
            target_date=resolved_date,
            period_start=period_start,
            period_end=period_end,
            status=status,
            booth_id=booth_id,
            surveyor_id=surveyor_id,
            visit_number=visit_number,
            survey_version_id=survey_version_id,
            authorized_booth_ids=allowed_booths,
            environment_name=settings.environment,
        )
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="report.daily_survey_exported",
        target_type="daily_survey_export",
        target_id=None,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    export_date = period_start or period_end or resolved_date
    filename = f"mapU_Master_Survey_Responses_{export_date.isoformat()}.xlsx"
    return Response(
        content=xlsx_bytes,
        media_type=XLSX_MIME_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
