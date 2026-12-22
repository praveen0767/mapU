import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    Constituency,
    Role,
    User,
    UserGeographicScope,
    UserRole,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def postgres_session():
    url = os.environ.get("MAPU_DATABASE_URL")
    if not url:
        pytest.skip("MAPU_DATABASE_URL is not configured")
    engine = create_engine(url, pool_pre_ping=True)
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


def test_constituency_booths_and_duplicate_code(postgres_session: Session) -> None:
    constituency = Constituency(code=f"SYN-{uuid4()}", name="Synthetic area", status="active")
    postgres_session.add(constituency)
    postgres_session.flush()
    booth = Booth(
        constituency_id=constituency.id,
        code="SYN-01",
        display_name="Synthetic booth",
        status="active",
    )
    postgres_session.add(booth)
    postgres_session.flush()
    assert booth.constituency_id == constituency.id
    with pytest.raises(IntegrityError), postgres_session.begin_nested():
        postgres_session.add(
            Booth(
                constituency_id=constituency.id,
                code="SYN-01",
                display_name="Duplicate",
                status="active",
            )
        )
        postgres_session.flush()


def test_role_assignment_and_geographic_scope_foreign_keys(postgres_session: Session) -> None:
    user = User(email=f"{uuid4()}@example.invalid", display_name="Synthetic user", status="active")
    constituency = Constituency(code=f"SYN-{uuid4()}", name="Synthetic area", status="active")
    postgres_session.add_all([user, constituency])
    postgres_session.flush()
    role = postgres_session.execute(select(Role.code).where(Role.code == "ADMIN")).first()
    assert role is not None
    assignment = UserRole(user_id=user.id, role_code="ADMIN")
    postgres_session.add(assignment)
    postgres_session.flush()
    with pytest.raises(IntegrityError), postgres_session.begin_nested():
        postgres_session.add(UserGeographicScope(user_id=user.id, constituency_id=uuid4()))
        postgres_session.flush()


def test_deactivated_account_and_metadata_only_audit(postgres_session: Session) -> None:
    user = User(
        email=f"{uuid4()}@example.invalid",
        display_name="Synthetic deactivated",
        status="deactivated",
    )
    postgres_session.add(user)
    postgres_session.flush()
    event = AuditEvent(
        actor_user_id=user.id,
        action="user.deactivated",
        target_type="user",
        target_id=user.id,
        outcome="success",
    )
    postgres_session.add(event)
    postgres_session.flush()
    assert postgres_session.get(User, user.id).status == "deactivated"
    assert postgres_session.get(AuditEvent, event.id).action == "user.deactivated"
