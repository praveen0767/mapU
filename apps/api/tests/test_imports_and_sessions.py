"""Integration tests for controlled import batches, PII blocking, sessions, and knowledge API."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_FIELD_WORKER, ROLE_RESEARCHER
from mapu_api.modules.gappa.orchestrator import classify_tools
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)

pytestmark = pytest.mark.integration
PWD = "Test!Password#2026"


def _mk_user(db: Session, role: str, c: Constituency, b: Booth | None = None) -> User:
    u = User(
        email=f"imp-{uuid4().hex[:8]}@mapu.synthetic.invalid",
        display_name="Import Test User",
        password_hash=hash_password(PWD),
        status="active",
    )
    db.add(u)
    db.flush()
    db.add(UserRole(user_id=u.id, role_code=role))
    db.add(UserGeographicScope(user_id=u.id, constituency_id=c.id, booth_id=b.id if b else None))
    db.flush()
    return u


def _login(client: TestClient, email: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": PWD})
    assert r.status_code == 200, r.text
    return client.cookies.get("mapu_csrf", "")


def test_import_pipeline_pii_block_validate_commit_idempotency_and_rollback(
    api_client: TestClient, db_session: Session
) -> None:
    c = Constituency(code=f"IMP-{uuid4().hex[:6]}", name="Import AC", status="active")
    db_session.add(c)
    db_session.flush()
    b0 = Booth(constituency_id=c.id, code="I-000", display_name="Seed Booth", status="active")
    db_session.add(b0)
    db_session.flush()
    admin = _mk_user(db_session, ROLE_ADMIN, c)
    researcher = _mk_user(db_session, ROLE_RESEARCHER, c)
    fw = _mk_user(db_session, ROLE_FIELD_WORKER, c, b0)
    db_session.commit()

    # Field worker denied
    _login(api_client, fw.email)
    assert api_client.get("/api/v1/imports").status_code == 403

    # Researcher can validate, cannot approve/commit
    r_csrf = _login(api_client, researcher.email)

    # 1. Forbidden PII column is rejected immediately without staging rows
    pii_csv = (
        "booth_code,polling_station_name,epic_number,voter_name\nI-001,School,ABC123,Jane Doe\n"
    )
    r_pii = api_client.post(
        "/api/v1/imports/validate",
        headers={"X-CSRF-Token": r_csrf},
        json={
            "dataset_type": "booth_registry",
            "constituency_id": str(c.id),
            "source_authority": "CEO Goa",
            "source_revision": "Test 2027",
            "filename": "bad_pii.csv",
            "file_format": "csv",
            "content": pii_csv,
        },
    )
    assert r_pii.status_code == 201
    assert r_pii.json()["status"] == "VALIDATION_FAILED"
    assert any("privacy boundary" in e.lower() for e in r_pii.json()["validation_errors"])

    # 2. Valid elector_summary CSV stages as READY_FOR_APPROVAL
    ok_csv = (
        "roll_year,roll_type,male_electors,female_electors,third_gender_electors,total_electors\n"
        "2028,draft,500,520,0,1020\n"
    )
    r_ok = api_client.post(
        "/api/v1/imports/validate",
        headers={"X-CSRF-Token": r_csrf},
        json={
            "dataset_type": "elector_summary",
            "constituency_id": str(c.id),
            "source_authority": "CEO Goa",
            "source_revision": "Draft Roll 2028",
            "filename": "electors_2028.csv",
            "file_format": "csv",
            "content": ok_csv,
        },
    )
    assert r_ok.status_code == 201
    batch_id = r_ok.json()["id"]
    assert r_ok.json()["status"] == "READY_FOR_APPROVAL"
    assert r_ok.json()["rows_accepted"] == 1

    # Researcher cannot approve/commit
    assert (
        api_client.post(
            f"/api/v1/imports/{batch_id}/approve-and-commit", headers={"X-CSRF-Token": r_csrf}
        ).status_code
        == 403
    )

    # Admin commits idempotently
    a_csrf = _login(api_client, admin.email)
    c1 = api_client.post(
        f"/api/v1/imports/{batch_id}/approve-and-commit", headers={"X-CSRF-Token": a_csrf}
    )
    assert c1.status_code == 200
    assert c1.json()["status"] == "COMPLETED"
    c2 = api_client.post(
        f"/api/v1/imports/{batch_id}/approve-and-commit", headers={"X-CSRF-Token": a_csrf}
    )
    assert c2.status_code == 200 and c2.json()["status"] == "COMPLETED"

    # Quality summary & GAPPA routing
    q = api_client.get("/api/v1/imports/quality")
    assert q.status_code == 200
    assert q.json()["completed_batches"] >= 1
    assert "get_import_quality" in classify_tools("When was the latest successful import?")

    # Rollback test on a second staged batch
    r_stage2 = api_client.post(
        "/api/v1/imports/validate",
        headers={"X-CSRF-Token": a_csrf},
        json={
            "dataset_type": "booth_registry",
            "constituency_id": str(c.id),
            "source_authority": "CEO Goa",
            "source_revision": "Test 2028",
            "filename": "booths.csv",
            "file_format": "csv",
            "content": "booth_code,polling_station_name\nI-009,Test Hall\n",
        },
    )
    b2_id = r_stage2.json()["id"]
    rb = api_client.post(f"/api/v1/imports/{b2_id}/rollback", headers={"X-CSRF-Token": a_csrf})
    assert rb.status_code == 200 and rb.json()["status"] == "ROLLED_BACK"


def test_user_sessions_management_and_knowledge_documents_api(
    api_client: TestClient, db_session: Session
) -> None:
    c = Constituency(code=f"SES-{uuid4().hex[:6]}", name="Session AC", status="active")
    db_session.add(c)
    db_session.flush()
    admin = _mk_user(db_session, ROLE_ADMIN, c)
    target = _mk_user(db_session, ROLE_RESEARCHER, c)
    db_session.commit()

    # Create a session for target, then log in as admin to inspect & revoke it
    _login(api_client, target.email)
    a_csrf = _login(api_client, admin.email)

    s_res = api_client.get(f"/api/v1/users/{target.id}/sessions")
    assert s_res.status_code == 200
    sessions = s_res.json()
    assert len(sessions) >= 1
    assert "token_hash" not in sessions[0]
    sid = sessions[0]["id"]

    rev = api_client.delete(
        f"/api/v1/users/{target.id}/sessions/{sid}", headers={"X-CSRF-Token": a_csrf}
    )
    assert rev.status_code == 200 and rev.json()["status"] == "revoked"

    # Approved knowledge documents API
    kd = api_client.get("/api/v1/gappa/knowledge-documents")
    assert kd.status_code == 200
    body = kd.json()
    assert len(body["documents"]) == 6
