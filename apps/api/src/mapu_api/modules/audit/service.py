from uuid import UUID

from sqlalchemy.orm import Session

from mapu_api.modules.organisation.models import AuditEvent


def record_audit_event(
    db: Session,
    *,
    actor_user_id: UUID | None,
    action: str,
    target_type: str,
    target_id: UUID | None = None,
    outcome: str = "success",
    request_id: str | None = None,
) -> AuditEvent:
    """Append-only metadata-only audit event. Never stores secrets or survey answers."""
    event = AuditEvent(
        actor_user_id=actor_user_id,
        action=action[:100],
        target_type=target_type[:80],
        target_id=target_id,
        outcome=outcome[:32],
        request_id=request_id[:100] if request_id else None,
    )
    db.add(event)
    db.flush()
    return event
