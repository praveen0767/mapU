import csv
import io
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.core.errors import AppError, get_request_id
from mapu_api.modules.access_control.dependencies import (
    assert_booth_in_scope,
    get_authorized_booth_ids,
    get_authorized_constituency_ids,
    require_permission,
)
from mapu_api.modules.access_control.policy import (
    PERM_GEOGRAPHY_MANAGE,
    PERM_GEOGRAPHY_READ,
    ROLE_ADMIN,
    ROLE_CANDIDATE,
    ROLE_RESEARCHER,
)
from mapu_api.modules.assignments.formatting import format_short_booth_address, format_voter_name
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.dependencies import AuthContext, get_current_auth
from mapu_api.modules.organisation.models import Booth, CadreMember, Constituency
from mapu_api.modules.organisation.schemas import (
    BoothCreateRequest,
    BoothOut,
    BoothUpdateRequest,
    CadreDirectoryOut,
    CadreMemberOut,
    ConstituencyCreateRequest,
    ConstituencyOut,
    ConstituencyUpdateRequest,
)
from mapu_api.modules.organisation.service import create_booth, create_constituency

router = APIRouter(tags=["Organisation"])


@router.get("/constituencies", response_model=list[ConstituencyOut])
def list_constituencies(
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> list[ConstituencyOut]:
    stmt = select(Constituency).order_by(Constituency.code)
    if PERM_GEOGRAPHY_MANAGE not in auth.permissions:
        allowed_ids = get_authorized_constituency_ids(auth)
        if not allowed_ids:
            return []
        stmt = stmt.where(Constituency.id.in_(allowed_ids))
    rows = list(db.scalars(stmt))
    return [ConstituencyOut.model_validate(r) for r in rows]


@router.post("/constituencies", response_model=ConstituencyOut, status_code=201)
def add_constituency(
    payload: ConstituencyCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    db: Session = Depends(get_db),
) -> ConstituencyOut:
    item = create_constituency(
        db,
        actor_user_id=auth.user.id,
        code=payload.code,
        name=payload.name,
        status=payload.status,
        source_reference=payload.source_reference,
        request_id=get_request_id(request),
    )
    return ConstituencyOut.model_validate(item)


@router.patch("/constituencies/{constituency_id}", response_model=ConstituencyOut)
def update_constituency(
    constituency_id: UUID,
    payload: ConstituencyUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    db: Session = Depends(get_db),
) -> ConstituencyOut:
    item = db.get(Constituency, constituency_id)
    if item is None:
        raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Constituency not found.")
    if payload.name is not None:
        item.name = payload.name.strip()
    if payload.status is not None:
        item.status = payload.status
    if payload.source_reference is not None:
        item.source_reference = payload.source_reference
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="organisation.constituency_updated",
        target_type="constituency",
        target_id=item.id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    db.refresh(item)
    return ConstituencyOut.model_validate(item)


@router.get("/booths", response_model=list[BoothOut])
def list_booths(
    constituency_id: UUID | None = Query(default=None),
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> list[BoothOut]:
    stmt = select(Booth).order_by(Booth.code)
    if constituency_id is not None:
        stmt = stmt.where(Booth.constituency_id == constituency_id)
    if PERM_GEOGRAPHY_MANAGE not in auth.permissions:
        allowed_booths = get_authorized_booth_ids(db, auth)
        if not allowed_booths:
            return []
        stmt = stmt.where(Booth.id.in_(allowed_booths))
    rows = list(db.scalars(stmt))
    return [BoothOut.model_validate(r) for r in rows]


@router.post("/booths", response_model=BoothOut, status_code=201)
def add_booth(
    payload: BoothCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    db: Session = Depends(get_db),
) -> BoothOut:
    booth = create_booth(
        db,
        actor_user_id=auth.user.id,
        constituency_id=payload.constituency_id,
        code=payload.code,
        display_name=payload.display_name,
        status=payload.status,
        source_reference=payload.source_reference,
        request_id=get_request_id(request),
    )
    return BoothOut.model_validate(booth)


@router.get("/booths/{booth_id}", response_model=BoothOut)
def get_booth(
    booth_id: UUID,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_READ)),
    db: Session = Depends(get_db),
) -> BoothOut:
    if PERM_GEOGRAPHY_MANAGE not in auth.permissions:
        assert_booth_in_scope(db, auth, booth_id)
    booth = db.get(Booth, booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")
    return BoothOut.model_validate(booth)


@router.patch("/booths/{booth_id}", response_model=BoothOut)
def update_booth(
    booth_id: UUID,
    payload: BoothUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission(PERM_GEOGRAPHY_MANAGE)),
    db: Session = Depends(get_db),
) -> BoothOut:
    booth = db.get(Booth, booth_id)
    if booth is None:
        raise AppError(404, "BOOTH_NOT_FOUND", "Booth not found.")
    if payload.display_name is not None:
        booth.display_name = payload.display_name.strip()
    if payload.status is not None:
        booth.status = payload.status
    if payload.source_reference is not None:
        booth.source_reference = payload.source_reference
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="organisation.booth_updated",
        target_type="booth",
        target_id=booth.id,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()
    db.refresh(booth)
    return BoothOut.model_validate(booth)


def _require_cadre_directory_access(auth: AuthContext) -> None:
    if not (auth.roles & {ROLE_ADMIN, ROLE_RESEARCHER, ROLE_CANDIDATE}):
        raise AppError(
            403,
            "CADRE_ACCESS_DENIED",
            "Cadre directory is restricted to Administrators, Political Researchers, and Candidate accounts.",
        )


def _query_cadres(
    db: Session,
    *,
    auth: AuthContext,
    q: str | None = None,
    village: str | None = None,
    booth_id: UUID | None = None,
) -> tuple[list[CadreMemberOut], list[str], list[dict[str, str]]]:
    stmt = (
        select(CadreMember, Booth, Constituency.code)
        .join(Booth, Booth.id == CadreMember.booth_id)
        .join(Constituency, Constituency.id == CadreMember.constituency_id)
        .order_by(CadreMember.booth_number.asc(), CadreMember.serial_number.asc())
    )
    if ROLE_ADMIN not in auth.roles:
        allowed_booths = get_authorized_booth_ids(db, auth)
        if not allowed_booths:
            return [], [], []
        stmt = stmt.where(CadreMember.booth_id.in_(allowed_booths))

    all_rows = db.execute(stmt).all()
    villages = sorted({cm.village for cm, _, _ in all_rows})
    booth_map: dict[str, str] = {}
    items: list[CadreMemberOut] = []

    for cm, b, c_code in all_rows:
        b_short = format_short_booth_address(b.code, b.display_name)
        booth_map[str(b.id)] = b_short
        items.append(
            CadreMemberOut(
                id=cm.id,
                constituency_id=cm.constituency_id,
                constituency_code=c_code,
                booth_id=cm.booth_id,
                booth_code=b.code,
                booth_number=cm.booth_number,
                booth_name=b.display_name,
                booth_short=b_short,
                serial_number=cm.serial_number,
                full_name=format_voter_name(cm.full_name) or cm.full_name,
                village=cm.village,
                phone_number=cm.phone_number,
                source_reference=cm.source_reference,
                updated_at=cm.updated_at,
            )
        )

    filtered = items
    if village and village.strip().lower() != "all":
        v_target = village.strip().lower()
        filtered = [x for x in filtered if x.village.lower() == v_target]
    if booth_id is not None:
        filtered = [x for x in filtered if x.booth_id == booth_id]
    if q and q.strip():
        needle = q.strip().lower()
        filtered = [
            x
            for x in filtered
            if needle in x.full_name.lower()
            or needle in x.village.lower()
            or needle in x.phone_number.lower()
            or needle in x.booth_code.lower()
            or needle in x.booth_short.lower()
            or needle in str(x.booth_number)
        ]

    booths_meta = [
        {"id": k, "label": v} for k, v in sorted(booth_map.items(), key=lambda kv: kv[1])
    ]
    return filtered, villages, booths_meta


@router.get("/cadres", response_model=CadreDirectoryOut)
def list_cadres(
    q: str | None = Query(default=None, max_length=120),
    village: str | None = Query(default=None, max_length=80),
    booth_id: UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> CadreDirectoryOut:
    _require_cadre_directory_access(auth)
    filtered, villages, booths_meta = _query_cadres(
        db, auth=auth, q=q, village=village, booth_id=booth_id
    )
    return CadreDirectoryOut(
        items=filtered[offset : offset + limit],
        total=len(filtered),
        limit=limit,
        offset=offset,
        villages=villages,
        booths=booths_meta,
    )


@router.get("/cadres/export.csv")
def export_cadres_csv(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    village: str | None = Query(default=None, max_length=80),
    booth_id: UUID | None = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    _require_cadre_directory_access(auth)
    filtered, _, _ = _query_cadres(db, auth=auth, q=q, village=village, booth_id=booth_id)

    def _safe(v: object) -> str:
        s = "" if v is None else str(v)
        return ("'" + s) if s and s[0] in ("=", "+", "-", "@", "\t", "\r") else s

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Sr No", "Name", "Village", "Phone Number", "Booth", "Full Booth Name"])
    for item in filtered:
        writer.writerow(
            [
                _safe(item.serial_number),
                _safe(item.full_name),
                _safe(item.village),
                _safe(item.phone_number),
                _safe(item.booth_short),
                _safe(item.booth_name),
            ]
        )

    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action="organisation.cadres_exported",
        target_type="cadre_directory",
        target_id=None,
        outcome="success",
        request_id=get_request_id(request),
    )
    db.commit()

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="mapu_cadre_directory.csv"'},
    )
