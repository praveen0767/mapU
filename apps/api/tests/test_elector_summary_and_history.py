"""Integration & unit tests for ConstituencyElectorSummary, historical events, and GAPPA."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import ROLE_FIELD_WORKER, ROLE_RESEARCHER
from mapu_api.modules.gappa.orchestrator import classify_tools
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    ConstituencyElectorSummary,
    ElectionEvent,
    User,
    UserGeographicScope,
    UserRole,
)

pytestmark = pytest.mark.integration


def _create_scoped_user(
    db: Session, *, role_code: str, constituency: Constituency, booth: Booth
) -> tuple[User, str]:
    pwd = "Test!Password#2026"
    user = User(
        email=f"test-{uuid4().hex[:8]}@mapu.synthetic.invalid",
        display_name="Test User",
        password_hash=hash_password(pwd),
        status="active",
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_code=role_code))
    db.add(UserGeographicScope(user_id=user.id, constituency_id=constituency.id, booth_id=booth.id))
    db.flush()
    return user, pwd


def _login(client: TestClient, email: str, password: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return client.cookies.get("mapu_csrf", "")


def test_elector_summary_arithmetic_constraint(db_session: Session) -> None:
    c = Constituency(code=f"SYN-EL-{uuid4().hex[:6]}", name="Synthetic AC", status="active")
    db_session.add(c)
    db_session.flush()

    bad = ConstituencyElectorSummary(
        constituency_id=c.id,
        roll_year=2027,
        roll_type="draft",
        publication_date="Draft Roll 2027",
        total_electors=999,
        male_electors=100,
        female_electors=200,
        third_gender_electors=0,
        publisher="Chief Electoral Officer, Goa",
        source_url="https://ceo.goa.gov.in/polling-station-voter-count/",
        source_sha256="a" * 64,
        retrieval_date=datetime.now(UTC),
        verification_status="verified",
    )
    db_session.add(bad)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_elector_summary_snapshots_rbac_and_historical_events(
    api_client: TestClient, db_session: Session
) -> None:
    c1 = Constituency(code=f"SYN-M1-{uuid4().hex[:6]}", name="1 - Mandrem Test", status="active")
    c2 = Constituency(code=f"SYN-M2-{uuid4().hex[:6]}", name="2 - Pernem Test", status="active")
    db_session.add_all([c1, c2])
    db_session.flush()

    b1 = Booth(constituency_id=c1.id, code="T01-001", display_name="Tiracol Test", status="active")
    b2 = Booth(constituency_id=c2.id, code="T02-001", display_name="Pernem Test", status="active")
    db_session.add_all([b1, b2])
    db_session.flush()

    # Preserve multiple snapshots (Final 2026 + Draft 2027)
    s_2026 = ConstituencyElectorSummary(
        constituency_id=c1.id,
        roll_year=2026,
        roll_type="final",
        publication_date="Final Roll 2026",
        total_electors=32100,
        male_electors=16000,
        female_electors=16100,
        third_gender_electors=0,
        publisher="Chief Electoral Officer, Goa",
        source_url="https://ceo.goa.gov.in/polling-station-voter-count/",
        source_sha256="1" * 64,
        retrieval_date=datetime.now(UTC),
        verification_status="verified",
    )
    s_2027 = ConstituencyElectorSummary(
        constituency_id=c1.id,
        roll_year=2027,
        roll_type="draft",
        publication_date="Draft Roll 2027",
        total_electors=32922,
        male_electors=16256,
        female_electors=16666,
        third_gender_electors=0,
        publisher="Chief Electoral Officer, Goa",
        source_url="https://ceo.goa.gov.in/polling-station-voter-count/",
        source_sha256="2" * 64,
        retrieval_date=datetime.now(UTC),
        verification_status="verified",
    )
    db_session.add_all([s_2026, s_2027])

    # Historical events (2017 complete constituency aggregate, 2022 votes polled unavailable)
    e_2017 = ElectionEvent(
        constituency_id=c1.id,
        election_year=2017,
        election_type="general_assembly",
        title="2017 Assembly",
        source_reference="https://ceo.goa.gov.in/2017.pdf",
        source_sha256="3" * 64,
        total_electors=31369,
        total_votes_polled=28071,
    )
    e_2022 = ElectionEvent(
        constituency_id=c1.id,
        election_year=2022,
        election_type="general_assembly",
        title="2022 Assembly",
        source_reference="https://ceo.goa.gov.in/2022.pdf",
        source_sha256="4" * 64,
        total_electors=32723,
        total_votes_polled=None,
    )
    db_session.add_all([e_2017, e_2022])

    researcher, r_pwd = _create_scoped_user(
        db_session, role_code=ROLE_RESEARCHER, constituency=c1, booth=b1
    )
    fw, fw_pwd = _create_scoped_user(
        db_session, role_code=ROLE_FIELD_WORKER, constituency=c1, booth=b1
    )
    db_session.commit()

    # Field worker denied
    _login(api_client, fw.email, fw_pwd)
    assert (
        api_client.get(f"/api/v1/intelligence/elector-summary?constituency_id={c1.id}").status_code
        == 403
    )

    # Researcher allowed for c1, denied for c2
    csrf = _login(api_client, researcher.email, r_pwd)
    assert (
        api_client.get(f"/api/v1/intelligence/elector-summary?constituency_id={c2.id}").status_code
        == 403
    )

    res_all = api_client.get(f"/api/v1/intelligence/elector-summary?constituency_id={c1.id}")
    assert res_all.status_code == 200
    body = res_all.json()
    assert body["status"] == "available"
    assert len(body["snapshots"]) == 2
    assert body["latest"]["roll_year"] == 2027
    assert body["latest"]["total_electors"] == 32922
    assert body["latest"]["male_electors"] == 16256
    assert body["latest"]["female_electors"] == 16666
    assert body["latest"]["third_gender_electors"] == 0
    assert body["latest"]["source_sha256"] == "2" * 64

    # Filter by roll_year=2026 and roll_type=final
    res_2026 = api_client.get(
        f"/api/v1/intelligence/elector-summary?constituency_id={c1.id}&roll_year=2026&roll_type=final"
    )
    assert res_2026.status_code == 200
    assert res_2026.json()["latest"]["total_electors"] == 32100

    # Historical context separates constituency aggregates vs unavailable booth-level results
    hc_res = api_client.get(f"/api/v1/intelligence/historical-context?constituency_id={c1.id}")
    assert hc_res.status_code == 200
    hc = hc_res.json()
    assert hc["status"] == "unavailable"
    assert hc["booth_level_status"] == "unavailable"
    assert hc["constituency_aggregate_status"] == "available"
    by_year = {ev["election_year"]: ev for ev in hc["historical_events"]}
    assert by_year[2017]["total_electors"] == 31369
    assert by_year[2017]["total_votes_polled"] == 28071
    assert by_year[2022]["total_electors"] == 32723
    assert by_year[2022]["total_votes_polled"] is None
    assert "scanned" in by_year[2022]["booth_level_reason"].lower()

    # GAPPA tool routing & execution (deterministic fallback path)
    assert "get_elector_summary" in classify_tools(
        "How many registered electors are there in Mandrem?"
    )
    assert "get_historical_context_status" in classify_tools("How many people voted in 2022?")
    assert "get_historical_context_status" in classify_tools(
        "Show historical election performance by booth."
    )

    gappa_elector = api_client.post(
        "/api/v1/gappa/chat",
        headers={"X-CSRF-Token": csrf},
        json={
            "message": "How many registered electors are there in Mandrem?",
            "language": "en",
            "context": {"route": "/geospatial", "constituency_id": str(c1.id)},
        },
    )
    assert gappa_elector.status_code == 200
    g_body = gappa_elector.json()
    assert "32,922" in g_body["answer"]
    assert "Draft Roll 2027" in g_body["answer"]
    assert any(c["evidence_id"].startswith("elector_summary:") for c in g_body["evidence"])

    gappa_2022 = api_client.post(
        "/api/v1/gappa/chat",
        headers={"X-CSRF-Token": csrf},
        json={
            "message": "How many people voted in 2022?",
            "language": "en",
            "context": {"route": "/geospatial", "constituency_id": str(c1.id)},
        },
    )
    assert gappa_2022.status_code == 200
    g22 = gappa_2022.json()
    assert "votes polled unavailable" in g22["answer"].lower()
    assert "32,723" in g22["answer"]
