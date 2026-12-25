import os
from uuid import UUID

import pytest
from alembic.command import upgrade
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

from mapu_api.modules.access_control.policy import ROLE_PERMISSIONS


def _alembic_cfg(db_url: str) -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


def _upgrade_to_head(db_url: str) -> None:
    cfg = _alembic_cfg(db_url)
    upgrade(cfg, "head")


@pytest.fixture
def postgres_db_url() -> str:
    url = os.environ.get("TEST_MAPU_DATABASE_URL") or os.environ.get("MAPU_DATABASE_URL")
    if not url:
        pytest.skip("TEST_MAPU_DATABASE_URL or MAPU_DATABASE_URL is not configured")
    return url


@pytest.fixture
def isolated_postgres_db_url(postgres_db_url: str) -> str:
    base = make_url(postgres_db_url)
    db_name = f"mapu_alembic_repair_{UUID(int=1234567890)}"
    with base.engine.connect() as conn:
        conn.execute(text(f"CREATE DATABASE {db_name}"))
    isolated_url = base.set(database=db_name)
    yield isolated_url
    with base.engine.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {db_name}"))


def _connect(db_url: str):
    return _alembic_cfg(db_url).get_engine().connect()


def test_clean_alembic_upgrade_from_base_to_head(isolated_postgres_db_url: str) -> None:
    _upgrade_to_head(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        assert conn.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        conn.close()


def test_all_six_canonical_roles_exist(isolated_postgres_db_url: str) -> None:
    _upgrade_to_head(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        rows = conn.execute(
            text("SELECT code FROM roles WHERE code IN :codes ORDER BY code"),
            {"codes": tuple(ROLE_PERMISSIONS.keys())},
        ).fetchall()
        assert [row.code for row in rows] == sorted(ROLE_PERMISSIONS)
    finally:
        conn.close()


def test_role_permission_foreign_keys_resolve(isolated_postgres_db_url: str) -> None:
    _upgrade_to_head(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        missing_role_refs = conn.execute(text(
            "SELECT role_code FROM role_permissions rp WHERE NOT EXISTS "
            "(SELECT 1 FROM roles r WHERE r.code = rp.role_code)"
        )).fetchall()
        missing_perm_refs = conn.execute(text(
            "SELECT permission_code FROM role_permissions rp WHERE NOT EXISTS "
            "(SELECT 1 FROM permissions p WHERE p.code = rp.permission_code)"
        )).fetchall()
        assert not missing_role_refs
        assert not missing_perm_refs
    finally:
        conn.close()


def test_no_duplicate_permission_grants(isolated_postgres_db_url: str) -> None:
    _upgrade_to_head(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        dupes = conn.execute(text(
            "SELECT role_code, permission_code, count(*) AS c FROM role_permissions GROUP BY role_code, permission_code "
            "HAVING count(*) > 1"
        )).fetchall()
        assert not dupes
    finally:
        conn.close()


def test_repeated_seed_execution_is_safe(isolated_postgres_db_url: str) -> None:
    _upgrade_to_head(isolated_postgres_db_url)
    _upgrade_to_head(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        count = conn.execute(text("SELECT count(*) FROM role_permissions")).scalar_one()
        expected = sum(len(perms) for perms in ROLE_PERMISSIONS.values())
        assert count == expected
    finally:
        conn.close()


def test_existing_role_descriptions_remain_unchanged(isolated_postgres_db_url: str) -> None:
    _upgrade_to_head(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        rows = conn.execute(text("SELECT code, description FROM roles WHERE code IN :codes"),
                            {"codes": tuple(ROLE_PERMISSIONS.keys())}).fetchall()
        row_map = {row.code: row.description for row in rows}
        expected_descriptions = {
            "ADMIN": "Platform administration",
            "RESEARCHER": "Research definitions and authorized aggregates",
            "COORDINATOR": "Assigned field coordination",
            "FIELD_WORKER": "Assigned field activity",
            "AUDITOR": "Read-only audit oversight",
            "CANDIDATE": "Candidate read-only geospatial and published research view",
        }
        assert row_map == expected_descriptions
    finally:
        conn.close()


def test_existing_user_role_associations_remain_unchanged(isolated_postgres_db_url: str) -> None:
    _upgrade_to_head(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        user_roles_count = conn.execute(text("SELECT count(*) FROM user_roles")).scalar_one()
        assert user_roles_count == 0
    finally:
        conn.close()


def test_downgrade_safety_isolated(isolated_postgres_db_url: str) -> None:
    cfg = _alembic_cfg(isolated_postgres_db_url)
    _upgrade_to_head(isolated_postgres_db_url)
    conn = cfg.get_engine().connect()
    try:
        candidate_role_id = conn.execute(
            text("SELECT id FROM roles WHERE code='CANDIDATE'")).scalar_one_or_none()
        assert candidate_role_id is not None
    finally:
        conn.close()

    from alembic.command import downgrade

    downgrade(cfg, "3c1dee9124a3")
    conn = cfg.get_engine().connect()
    try:
        assert conn.execute(text("SELECT count(*) FROM roles WHERE code='CANDIDATE'")).scalar_one() == 0
    finally:
        conn.close()


def test_migration_drift_check_isolation(postgres_db_url: str) -> None:
    cfg = _alembic_cfg(postgres_db_url)
    _upgrade_to_head(postgres_db_url)
    conn = cfg.get_engine().connect()
    try:
        from alembic.script import ScriptDirectory

        script = ScriptDirectory.from_config(cfg)
        current_head = script.get_current_head()
        applied = conn.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
        assert current_head in applied
    finally:
        conn.close()
