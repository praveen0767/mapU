from fastapi.testclient import TestClient

from mapu_api.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_database_unconfigured() -> None:
    from mapu_api.core import database

    previous = database.engine
    database.engine = None
    try:
        response = client.get("/api/ready")
        assert response.status_code == 503
        assert response.json()["detail"]["dependency"] == "database"
    finally:
        database.engine = previous
