from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.organisation.models import Booth, Constituency


def create_constituency(
    db: Session,
    *,
    actor_user_id: UUID,
    code: str,
    name: str,
    status: str,
    source_reference: str | None,
    request_id: str,
) -> Constituency:
    norm_code = code.strip().upper()
    existing = db.scalar(select(Constituency).where(Constituency.code == norm_code))
    if existing is not None:
        raise AppError(409, "DUPLICATE_CONSTITUENCY_CODE", "Constituency code already exists.")
    item = Constituency(
        code=norm_code,
        name=name.strip(),
        status=status,
        source_reference=source_reference,
    )
    db.add(item)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="organisation.constituency_created",
        target_type="constituency",
        target_id=item.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(item)
    return item


def create_booth(
    db: Session,
    *,
    actor_user_id: UUID,
    constituency_id: UUID,
    code: str,
    display_name: str,
    status: str,
    source_reference: str | None,
    request_id: str,
) -> Booth:
    constituency = db.get(Constituency, constituency_id)
    if constituency is None:
        raise AppError(404, "CONSTITUENCY_NOT_FOUND", "Constituency not found.")
    norm_code = code.strip().upper()
    existing = db.scalar(
        select(Booth).where(
            Booth.constituency_id == constituency_id,
            Booth.code == norm_code,
        )
    )
    if existing is not None:
        raise AppError(409, "DUPLICATE_BOOTH_CODE", "Booth code already exists in constituency.")
    booth = Booth(
        constituency_id=constituency_id,
        code=norm_code,
        display_name=display_name.strip(),
        status=status,
        source_reference=source_reference,
    )
    db.add(booth)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="organisation.booth_created",
        target_type="booth",
        target_id=booth.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(booth)
    return booth
