"""Tests: booth registry, constituency overview, governance endpoints and GAPPA structured tools."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import (
    ROLE_ADMIN,
    ROLE_AUDITOR,
    ROLE_FIELD_WORKER,
    ROLE_RESEARCHER,
)
from mapu_api.modules.gappa.orchestrator import classify_tools
from mapu_api.modules.organisation.models import (
    AuditEvent,
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)

pytestmark = pytest.mark.integration

PWD = "Test!Password#2026"


def _user(db: Session, role: str, c: Constituency, b: Booth | None) -> User:
    u = User(
        email=f"reg-{uuid4().hex[:8]}@mapu.synthetic.invalid",
        display_name="Registry Test",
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


@pytest.fixture()
def world(db_session: Session):
    c1 = Constituency(code=f"RG1-{uuid4().hex[:6]}", name="Registry One", status="active")
    c2 = Constituency(code=f"RG2-{uuid4().hex[:6]}", name="Registry Two", status="active")
    db_session.add_all([c1, c2])
    db_session.flush()
    booths = [
        Booth(
            constituency_id=c1.id,
            code="R-001",
            display_name="Alpha School",
            status="active",
            source_reference="https://ceo.goa.gov.in/x (sha256:" + "a" * 64 + ")",
        ),
        Booth(
            constituency_id=c1.id,
            code="R-002",
            display_name="Beta_School 100%",
            status="active",
            source_reference="https://ceo.goa.gov.in/x (sha256:" + "a" * 64 + ")",
        ),
        Booth(constituency_id=c1.id, code="R-003", display_name="Gamma Hall", status="active"),
    ]
    other = Booth(constituency_id=c2.id, code="Z-001", display_name="Outside", status="active")
    db_session.add_all([*booths, other])
    db_session.flush()
    researcher = _user(db_session, ROLE_RESEARCHER, c1, None)
    admin = _user(db_session, ROLE_ADMIN, c1, None)
    auditor = _user(db_session, ROLE_AUDITOR, c1, None)
    worker = _user(db_session, ROLE_FIELD_WORKER, c1, booths[0])
    db_session.commit()
    return {
        "c1": c1,
        "c2": c2,
        "researcher": researcher,
        "admin": admin,
        "auditor": auditor,
        "worker": worker,
    }


def test_booth_registry_search_pagination_summary_and_scope(
    api_client: TestClient, world: dict
) -> None:
    c1, c2 = world["c1"], world["c2"]
    _login(api_client, world["researcher"].email)

    r = api_client.get(f"/api/v1/intelligence/booth-registry?constituency_id={c1.id}&limit=2")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3 and len(body["items"]) == 2
    assert [i["code"] for i in body["items"]] == ["R-001", "R-002"]  # stable sort
    assert body["summary"]["with_source_reference"] == 2
    assert body["summary"]["without_source_reference"] == 1
    assert body["summary"]["with_verified_coordinates"] == 0
    assert body["summary"]["without_verified_coordinates"] == 3
    assert all(i["coordinate_status"] == "unavailable" for i in body["items"])
    assert "booth_coordinates" in body["unavailable_fields"]

    page2 = api_client.get(
        f"/api/v1/intelligence/booth-registry?constituency_id={c1.id}&limit=2&offset=2"
    ).json()
    assert [i["code"] for i in page2["items"]] == ["R-003"]
    assert page2["items"][0]["verification_status"] == "unreferenced"

    # LIKE metacharacters are literals, not wildcards
    pct = api_client.get(
        f"/api/v1/intelligence/booth-registry?constituency_id={c1.id}&q=100%25"
    ).json()
    assert pct["total"] == 1 and pct["items"][0]["code"] == "R-002"
    wildcard = api_client.get(
        f"/api/v1/intelligence/booth-registry?constituency_id={c1.id}&q=%25"
    ).json()
    assert wildcard["total"] == 1  # only the booth whose name literally contains '%'

    # verification filter
    unref = api_client.get(
        f"/api/v1/intelligence/booth-registry?constituency_id={c1.id}&verification=unreferenced"
    ).json()
    assert unref["total"] == 1

    # Geographic scope: other constituency is denied, not silently empty
    assert (
        api_client.get(f"/api/v1/intelligence/booth-registry?constituency_id={c2.id}").status_code
        == 403
    )
    # Validation
    assert api_client.get("/api/v1/intelligence/booth-registry?limit=0").status_code == 422


def test_registry_and_overview_denied_for_field_worker(api_client: TestClient, world: dict) -> None:
    _login(api_client, world["worker"].email)
    assert api_client.get("/api/v1/intelligence/booth-registry").status_code == 403
    assert api_client.get("/api/v1/intelligence/constituency-overview").status_code == 403


def test_constituency_overview_marks_missing_data_as_unavailable(
    api_client: TestClient, world: dict
) -> None:
    c1 = world["c1"]
    _login(api_client, world["researcher"].email)
    r = api_client.get(f"/api/v1/intelligence/constituency-overview?constituency_id={c1.id}")
    assert r.status_code == 200
    item = r.json()["items"][0]
    assert item["booth_count"] == 3 and item["booths_with_source_reference"] == 2
    assert item["coordinate_status"] == "unavailable"
    assert item["elector_summary"] is None
    assert "constituency_elector_summary" in item["unavailable_fields"]
    assert item["booth_level_elector_status"] == "unavailable"
    assert item["operational"]["activity_status"] == "no_records"
    assert item["historical_event_years"] == []


def test_governance_endpoints_rbac_provenance_and_audit(
    api_client: TestClient, db_session: Session, world: dict
) -> None:
    # Researcher: data sources yes, governance summary no
    _login(api_client, world["researcher"].email)
    ds = api_client.get("/api/v1/governance/data-sources")
    assert ds.status_code == 200
    datasets = {d["dataset_id"]: d for d in ds.json()["datasets"]}
    assert datasets["booth_registry"]["record_count"] == 3
    assert datasets["booth_registry"]["status"] == "partial"  # one booth lacks a source
    assert datasets["booth_registry"]["provenance"]["source_sha256"] == ["a" * 64]
    assert datasets["booth_election_results"]["status"] == "no_records"
    assert any("46-booth" in w for w in datasets["booth_election_results"]["warnings"])
    expected_ops_status = (
        "available" if datasets["operational_records"]["record_count"] > 0 else "no_records"
    )
    assert datasets["operational_records"]["status"] == expected_ops_status
    assert api_client.get("/api/v1/governance/summary").status_code == 403
    api_client.post("/api/v1/auth/logout")

    # Field worker: denied everywhere
    _login(api_client, world["worker"].email)
    assert api_client.get("/api/v1/governance/data-sources").status_code == 403
    api_client.post("/api/v1/auth/logout")

    # Admin: summary available, policy remains provisional, access is audited
    _login(api_client, world["admin"].email)
    gs = api_client.get("/api/v1/governance/summary")
    assert gs.status_code == 200
    body = gs.json()
    pol = body["policies"][0]
    assert pol["approved"] is False and "provisional" in pol["status"]
    assert body["audit"]["audit_log_mutation_endpoints"] == "none"
    assert body["access"]["users_active"] >= 4
    assert any("Privacy Owner" in i for i in body["open_items"])
    logged = db_session.scalars(
        select(AuditEvent).where(AuditEvent.action == "governance.summary_viewed")
    ).all()
    assert logged


def test_gappa_routes_questions_to_structured_tools() -> None:
    assert "get_booth_registry" in classify_tools("How many booths are registered in Mandrem?")
    assert "get_booth_registry" in classify_tools("Show the booth registry for Mandrem")
    assert "get_elector_summary" in classify_tools(
        "What is the aggregate elector total for Mandrem?"
    )
    assert "get_constituency_overview" in classify_tools(
        "Does the database contain booth-level aggregate elector totals?"
    )
    assert "get_data_source_status" in classify_tools("Which data imports are failing validation?")
    assert "get_data_source_status" in classify_tools("What data is provisional?")
    assert "get_data_source_status" in classify_tools("When was the booth registry last updated?")
    assert "get_governance_summary" in classify_tools("Show the governance and audit summary")
    # exact registry questions do not drag in operational coverage
    assert "get_operational_overview" not in classify_tools("How many booths are registered?")


def test_gappa_registry_tool_executes_against_postgresql_and_traces_it(
    api_client: TestClient, world: dict
) -> None:
    c1 = world["c1"]
    csrf = _login(api_client, world["researcher"].email)
    r = api_client.post(
        "/api/v1/gappa/chat",
        headers={"X-CSRF-Token": csrf},
        json={
            "message": "How many booths are registered in this constituency?",
            "language": "en",
            "context": {"route": "/geospatial", "constituency_id": str(c1.id)},
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    traces = {t["tool"]: t for t in body["tool_trace"]}
    assert "get_booth_registry" in traces
    assert traces["get_booth_registry"]["source"] == "postgresql"
    assert traces["get_booth_registry"]["records_returned"] == 3
    assert body["answer_basis"] == "postgresql"
    metrics = {m["metric_id"]: m for m in body["supporting_metrics"]}
    assert metrics["registered_polling_stations"]["value"] == 3
    # missing coordinates are explicitly unavailable, never zero
    coords = metrics["booths_with_verified_coordinates"]
    assert coords["status"] == "unavailable" and coords["value"] is None
    assert any(e["source_type"] == "database_registry" for e in body["evidence"])
    assert "3" in body["answer"]


def test_gappa_refuses_booth_ranking_without_valid_denominator(
    api_client: TestClient, world: dict
) -> None:
    c1 = world["c1"]
    csrf = _login(api_client, world["researcher"].email)
    r = api_client.post(
        "/api/v1/gappa/chat",
        headers={"X-CSRF-Token": csrf},
        json={
            "message": "Which booths have the lowest completion?",
            "language": "en",
            "context": {"route": "/geospatial", "constituency_id": str(c1.id)},
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert any("ranking cannot be calculated" in lim for lim in body["limitations"])


def test_gappa_governance_tool_is_admin_only(api_client: TestClient, world: dict) -> None:
    c1 = world["c1"]
    csrf = _login(api_client, world["researcher"].email)
    r = api_client.post(
        "/api/v1/gappa/chat",
        headers={"X-CSRF-Token": csrf},
        json={
            "message": "Show the governance summary",
            "language": "en",
            "context": {"route": "/governance", "constituency_id": str(c1.id)},
        },
    )
    assert r.status_code == 200, r.text
    trace = {t["tool"]: t for t in r.json()["tool_trace"]}
    assert trace["get_governance_summary"]["status"] == "denied"
