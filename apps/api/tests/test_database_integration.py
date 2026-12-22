import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from mapu_api.core import database
from mapu_api.main import app

pytestmark = pytest.mark.integration


def test_postgres_select_one_and_readiness() -> None:
    url = os.environ.get("MAPU_DATABASE_URL")
    if not url:
        pytest.skip("MAPU_DATABASE_URL is not configured")
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
        previous = database.engine
        previous_factory = database.SessionLocal
        database.engine = engine
        database.SessionLocal = None
        try:
            response = TestClient(app).get("/api/ready")
            assert response.status_code == 200
            body = response.json()
            assert body["status"] == "ready"
            assert body["database"] == "ok"
            assert body["dependencies"]["database"]["status"] == "ok"
        finally:
            database.engine = previous
            database.SessionLocal = previous_factory
    finally:
        engine.dispose()
