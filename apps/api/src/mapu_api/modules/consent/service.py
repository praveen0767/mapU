from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.models import Assignment, HouseholdReference
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.consent.models import ConsentDisposition, ConsentVersion


def get_active_consent_version(db: Session) -> ConsentVersion:
    cv = db.scalar(
        select(ConsentVersion)
        .where(ConsentVersion.is_active.is_(True))
        .order_by(ConsentVersion.approved_at.desc())
    )
    if cv is None:
        raise AppError(404, "NO_ACTIVE_CONSENT", "No active consent notice is configured.")
    return cv


def record_consent_disposition(
    db: Session,
    *,
    field_worker_id: UUID,
    authorized_booths: set[UUID],
    assignment_id: UUID,
    consent_version_id: UUID,
    outcome: str,
    request_id: str,
) -> ConsentDisposition:
    assignment = db.get(Assignment, assignment_id)
    if (
        assignment is None
        or assignment.field_worker_id != field_worker_id
        or assignment.booth_id not in authorized_booths
    ):
        raise AppError(404, "ASSIGNMENT_NOT_FOUND", "Assignment not found.")

    if assignment.status not in ("assigned", "pending") or assignment.valid_to is not None:
        raise AppError(
            409,
            "CONSENT_STATE_INVALID",
            f"Consent cannot be recorded for assignment in '{assignment.status}' status.",
        )

    existing = db.scalar(
        select(ConsentDisposition).where(ConsentDisposition.assignment_id == assignment.id)
    )
    if existing is not None:
        raise AppError(
            409,
            "CONSENT_ALREADY_RECORDED",
            "Consent disposition has already been recorded for this assignment.",
        )

    cv = db.get(ConsentVersion, consent_version_id)
    if cv is None or not cv.is_active:
        raise AppError(400, "INVALID_CONSENT_VERSION", "Consent version is invalid or inactive.")

    ref = db.get(HouseholdReference, assignment.household_reference_id)
    if ref is None:
        raise AppError(404, "REFERENCE_NOT_FOUND", "Household reference not found.")

    now = datetime.now(UTC)
    disposition = ConsentDisposition(
        assignment_id=assignment.id,
        household_reference_id=assignment.household_reference_id,
        consent_version_id=cv.id,
        field_worker_id=field_worker_id,
        outcome=outcome,
        recorded_at=now,
    )
    db.add(disposition)

    if outcome == "declined":
        assignment.status = "declined"
        assignment.valid_to = now
        ref.status = "declined"
        action = "consent.declined"
    else:
        assignment.status = "pending"
        action = "consent.granted"

    db.flush()
    record_audit_event(
        db,
        actor_user_id=field_worker_id,
        action=action,
        target_type="assignment",
        target_id=assignment.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(disposition)
    return disposition
