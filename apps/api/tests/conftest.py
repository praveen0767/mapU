import os
from collections.abc import Callable, Generator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from mapu_api.core.database import get_db
from mapu_api.main import app
from mapu_api.modules.assignments.models import BoothElector
from mapu_api.modules.consent.models import ConsentVersion
from mapu_api.modules.organisation.models import Booth, Constituency, User
from mapu_api.modules.questionnaires.models import SurveyVersion


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    url = os.environ.get("MAPU_DATABASE_URL")
    if not url:
        pytest.skip("MAPU_DATABASE_URL is not configured")
    connect_args = {"prepare_threshold": None} if url.startswith("postgresql+psycopg") else {}
    engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()


@pytest.fixture
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def seed_family_fixture(db_session: Session) -> Callable[..., tuple]:
    """Reusable fixture factory seeding Booths 37/38/99, surveyor, consent, and electors."""

    def _seed(elector_count: int = 12):
        now = datetime.now(UTC)
        const = Constituency(
            code=f"AC-{uuid4().hex[:6]}",
            name="Mandrem Test",
            status="active",
        )
        db_session.add(const)
        db_session.flush()

        booth_37 = Booth(
            constituency_id=const.id,
            code=f"AC01-037-{uuid4().hex[:4]}",
            display_name="Government Primary School, Chonsai (North)",
            status="active",
        )
        booth_38 = Booth(
            constituency_id=const.id,
            code=f"AC01-038-{uuid4().hex[:4]}",
            display_name="Government Primary School, Chonsai (South)",
            status="active",
        )
        booth_99 = Booth(
            constituency_id=const.id,
            code=f"AC01-099-{uuid4().hex[:4]}",
            display_name="Unauthorised Booth 99",
            status="active",
        )
        db_session.add_all([booth_37, booth_38, booth_99])
        db_session.flush()

        surveyor = User(
            username=f"surveyor-{uuid4().hex[:6]}",
            display_name="Aditya Test",
            status="active",
        )
        db_session.add(surveyor)
        db_session.flush()

        consent = (
            db_session.query(ConsentVersion).filter(ConsentVersion.is_active.is_(True)).first()
        )
        if consent is None:
            consent = ConsentVersion(
                version=f"v-{uuid4().hex[:6]}",
                locale="en",
                title="Test Consent",
                notice_text="Consent text",
                content_hash=uuid4().hex,
                is_active=True,
                approved_at=now,
            )
            db_session.add(consent)

        sv = db_session.query(SurveyVersion).filter(SurveyVersion.status == "published").first()
        if sv is None:
            sv = SurveyVersion(
                code=f"FAM-TEST-{uuid4().hex[:4]}",
                version_number=1,
                title="Family Test",
                status="published",
                created_by=surveyor.id,
                published_by=surveyor.id,
                published_at=now,
            )
            db_session.add(sv)

        electors_37 = []
        for i in range(1, elector_count + 1):
            electors_37.append(
                BoothElector(
                    booth_id=booth_37.id,
                    serial_number=i,
                    full_name=f"VOTER MEMBER {i:02d}",
                    relative_name="FATHER NAME",
                    house_no=f"H-{i}",
                    address="Chonsai Parcem",
                    availability_status="available",
                    is_synthetic=True,
                )
            )

        e38 = BoothElector(
            booth_id=booth_38.id,
            serial_number=101,
            full_name="CROSS BOOTH MEMBER",
            address="Chonsai South",
            availability_status="available",
            is_synthetic=True,
        )
        e99 = BoothElector(
            booth_id=booth_99.id,
            serial_number=201,
            full_name="UNAUTHORISED BOOTH VOTER",
            address="Other Booth",
            availability_status="available",
            is_synthetic=True,
        )
        db_session.add_all([*electors_37, e38, e99])
        db_session.flush()
        return booth_37, booth_38, booth_99, surveyor, electors_37, e38, e99

    return _seed
