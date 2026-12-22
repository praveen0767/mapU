"""Idempotent synthetic development data seeder for local testing only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.database import SessionLocal
from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)

SYNTHETIC_DEV_PASSWORD = "MapuSynthetic!2026"


def seed_synthetic_dev(db: Session) -> dict[str, str]:
    if settings.environment != "development":
        raise RuntimeError("Synthetic seeder can only run in development environment.")

    constituency = db.scalar(select(Constituency).where(Constituency.code == "SYN-PILOT-01"))
    if constituency is None:
        constituency = Constituency(
            code="SYN-PILOT-01",
            name="Synthetic Pilot Constituency 01",
            status="active",
            source_reference="synthetic-dev-fixture",
        )
        db.add(constituency)
        db.flush()

    booth_01 = db.scalar(
        select(Booth).where(
            Booth.constituency_id == constituency.id,
            Booth.code == "SYN-B01",
        )
    )
    if booth_01 is None:
        booth_01 = Booth(
            constituency_id=constituency.id,
            code="SYN-B01",
            display_name="Synthetic Booth 01",
            status="active",
            source_reference="synthetic-dev-fixture",
        )
        db.add(booth_01)
        db.flush()

    accounts = [
        ("admin@mapu.synthetic.invalid", "Synthetic Admin", ROLE_ADMIN, None),
        ("researcher@mapu.synthetic.invalid", "Synthetic Researcher", ROLE_RESEARCHER, None),
        (
            "coordinator@mapu.synthetic.invalid",
            "Synthetic Coordinator",
            ROLE_COORDINATOR,
            booth_01.id,
        ),
        (
            "fieldworker@mapu.synthetic.invalid",
            "Synthetic Field Worker",
            ROLE_FIELD_WORKER,
            booth_01.id,
        ),
        ("auditor@mapu.synthetic.invalid", "Synthetic Auditor", ROLE_AUDITOR, None),
    ]

    pw_hash = hash_password(SYNTHETIC_DEV_PASSWORD)
    for email, display_name, role_code, booth_id in accounts:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                display_name=display_name,
                password_hash=pw_hash,
                status="active",
            )
            db.add(user)
            db.flush()
        has_role = db.scalar(
            select(UserRole.id).where(
                UserRole.user_id == user.id,
                UserRole.role_code == role_code,
                UserRole.revoked_at.is_(None),
            )
        )
        if has_role is None:
            db.add(UserRole(user_id=user.id, role_code=role_code))
        has_scope = db.scalar(
            select(UserGeographicScope.id).where(
                UserGeographicScope.user_id == user.id,
                UserGeographicScope.constituency_id == constituency.id,
                UserGeographicScope.booth_id == booth_id
                if booth_id is not None
                else UserGeographicScope.booth_id.is_(None),
            )
        )
        if has_scope is None:
            db.add(
                UserGeographicScope(
                    user_id=user.id,
                    constituency_id=constituency.id,
                    booth_id=booth_id,
                )
            )

    db.commit()
    return {
        "constituency_code": constituency.code,
        "booth_code": booth_01.code,
        "accounts": ", ".join(email for email, _, _, _ in accounts),
    }


if __name__ == "__main__":
    if SessionLocal is None:
        raise RuntimeError("MAPU_DATABASE_URL must be configured")
    with SessionLocal() as session:
        summary = seed_synthetic_dev(session)
        print("Seeded synthetic development fixtures:", summary)
