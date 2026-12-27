import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.command import downgrade, upgrade
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from mapu_api.modules.access_control.policy import PERMISSION_DESCRIPTIONS, ROLE_PERMISSIONS

API_DIR = Path(__file__).resolve().parents[1]
HEAD_REVISION = "f2a3b4c5d6e7"
REPAIR_REVISION = "a1b2c3d4e5f6"
HEAD_REVISION = "f8a9b0c1d2e3"
CANONICAL_ROLES = tuple(sorted(ROLE_PERMISSIONS))


def _alembic_cfg(db_url: str) -> Config:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


@contextmanager
def _alembic_env(db_url: str) -> Iterator[Config]:
    previous = os.environ.get("MAPU_DATABASE_URL")
    os.environ["MAPU_DATABASE_URL"] = db_url
    try:
        yield _alembic_cfg(db_url)
    finally:
        if previous is None:
            os.environ.pop("MAPU_DATABASE_URL", None)
        else:
            os.environ["MAPU_DATABASE_URL"] = previous


def _upgrade(db_url: str, target: str = "head") -> None:
    with _alembic_env(db_url) as cfg:
        upgrade(cfg, target)


def _downgrade(db_url: str, target: str) -> None:
    with _alembic_env(db_url) as cfg:
        downgrade(cfg, target)


def _connect(db_url: str):
    return create_engine(db_url, pool_pre_ping=True).connect()


@pytest.fixture
def postgres_db_url() -> str:
    url = os.environ.get("TEST_MAPU_DATABASE_URL") or os.environ.get("MAPU_DATABASE_URL")
    if not url:
        pytest.skip("TEST_MAPU_DATABASE_URL or MAPU_DATABASE_URL is not configured")
    return url


@pytest.fixture
def isolated_postgres_db_url(postgres_db_url: str) -> Iterator[str]:
    base = make_url(postgres_db_url)
    db_name = f"mapu_alembic_repair_{uuid4().hex[:12]}"
    admin_engine = create_engine(postgres_db_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    isolated_url = base.set(database=db_name).render_as_string(hide_password=False)
    try:
        yield isolated_url
    finally:
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def test_clean_alembic_upgrade_from_base_to_head(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        versions = conn.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
        assert versions == [HEAD_REVISION]
        assert conn.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        conn.close()


def test_all_six_canonical_roles_exist(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        rows = conn.execute(
            text("SELECT code FROM roles WHERE code = ANY(:codes) ORDER BY code"),
            {"codes": list(CANONICAL_ROLES)},
        ).fetchall()
        assert [row.code for row in rows] == list(CANONICAL_ROLES)
    finally:
        conn.close()


def test_role_permission_foreign_keys_resolve(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        missing_role_refs = conn.execute(
            text(
                "SELECT role_code FROM role_permissions rp WHERE NOT EXISTS "
                "(SELECT 1 FROM roles r WHERE r.code = rp.role_code)"
            )
        ).fetchall()
        missing_perm_refs = conn.execute(
            text(
                "SELECT permission_code FROM role_permissions rp WHERE NOT EXISTS "
                "(SELECT 1 FROM permissions p WHERE p.code = rp.permission_code)"
            )
        ).fetchall()
        assert not missing_role_refs
        assert not missing_perm_refs
    finally:
        conn.close()


def test_no_duplicate_permission_grants(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        dupes = conn.execute(
            text(
                "SELECT role_code, permission_code, count(*) AS c FROM role_permissions "
                "GROUP BY role_code, permission_code HAVING count(*) > 1"
            )
        ).fetchall()
        assert not dupes
    finally:
        conn.close()


def test_repeated_seed_execution_is_safe(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url)
    _upgrade(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        count = conn.execute(text("SELECT count(*) FROM role_permissions")).scalar_one()
        expected = sum(len(perms) for perms in ROLE_PERMISSIONS.values())
        assert count == expected
    finally:
        conn.close()


@pytest.mark.parametrize(
    "existing_revision",
    ["2899dbfff238", "3c1dee9124a3", "e1f2a3b4c5d6", "f2a3b4c5d6e7"],
)
def test_upgrade_from_existing_revision_to_head(
    isolated_postgres_db_url: str, existing_revision: str
) -> None:
    _upgrade(isolated_postgres_db_url, existing_revision)
    _upgrade(isolated_postgres_db_url, "head")
    conn = _connect(isolated_postgres_db_url)
    try:
        assert (
            conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == HEAD_REVISION
        )
        role_codes = conn.execute(text("SELECT code FROM roles ORDER BY code")).scalars().all()
        assert list(CANONICAL_ROLES) == role_codes
        expected_grants = sum(len(perms) for perms in ROLE_PERMISSIONS.values())
        assert (
            conn.execute(text("SELECT count(*) FROM role_permissions")).scalar_one()
            == expected_grants
        )
    finally:
        conn.close()


def test_upgrade_preserves_existing_user_role_assignments(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url, HEAD_REVISION)
    conn = _connect(isolated_postgres_db_url)
    try:
        user_id = uuid4()
        conn.execute(
            text(
                "INSERT INTO users (id, email, display_name, status, created_at, updated_at) "
                "VALUES (:id, :email, :name, 'active', now(), now())"
            ),
            {"id": user_id, "email": f"{user_id}@example.test", "name": "Existing User"},
        )
        conn.execute(
            text(
                "INSERT INTO user_roles (id, user_id, role_code, created_at) "
                "VALUES (:id, :user_id, 'CANDIDATE', now())"
            ),
            {"id": uuid4(), "user_id": user_id},
        )
        before = conn.execute(
            text("SELECT user_id, role_code, revoked_at FROM user_roles ORDER BY role_code")
        ).fetchall()
        conn.commit()
    finally:
        conn.close()

    _upgrade(isolated_postgres_db_url, "head")

    conn = _connect(isolated_postgres_db_url)
    try:
        after = conn.execute(
            text("SELECT user_id, role_code, revoked_at FROM user_roles ORDER BY role_code")
        ).fetchall()
        assert after == before
    finally:
        conn.close()


def test_existing_role_descriptions_remain_unchanged(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        rows = conn.execute(
            text("SELECT code, description FROM roles WHERE code = ANY(:codes)"),
            {"codes": list(CANONICAL_ROLES)},
        ).fetchall()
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


def test_downgrade_is_non_destructive(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url)
    conn = _connect(isolated_postgres_db_url)
    try:
        assert (
            conn.execute(text("SELECT count(*) FROM roles WHERE code='CANDIDATE'")).scalar_one()
            == 1
        )
        permissions_before = conn.execute(text("SELECT count(*) FROM permissions")).scalar_one()
        non_candidate_grants_before = conn.execute(
            text("SELECT count(*) FROM role_permissions WHERE role_code <> 'CANDIDATE'")
        ).scalar_one()
    finally:
        conn.close()

    _downgrade(isolated_postgres_db_url, "f2a3b4c5d6e7")

    conn = _connect(isolated_postgres_db_url)
    try:
        assert (
            conn.execute(text("SELECT count(*) FROM roles WHERE code='CANDIDATE'")).scalar_one()
            == 0
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM role_permissions WHERE role_code='CANDIDATE'")
            ).scalar_one()
            == 0
        )
        assert conn.execute(text("SELECT count(*) FROM permissions")).scalar_one() == (
            permissions_before
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM role_permissions WHERE role_code <> 'CANDIDATE'")
            ).scalar_one()
            == non_candidate_grants_before
        )
    finally:
        conn.close()


def test_downgrade_preserves_referenced_candidate_role(isolated_postgres_db_url: str) -> None:
    _upgrade(isolated_postgres_db_url, HEAD_REVISION)
    conn = _connect(isolated_postgres_db_url)
    try:
        user_id = uuid4()
        conn.execute(
            text(
                "INSERT INTO users (id, email, display_name, status, created_at, updated_at) "
                "VALUES (:id, :email, :name, 'active', now(), now())"
            ),
            {"id": user_id, "email": f"{user_id}@example.test", "name": "Candidate User"},
        )
        conn.execute(
            text(
                "INSERT INTO user_roles (id, user_id, role_code, created_at) "
                "VALUES (:id, :user_id, 'CANDIDATE', now())"
            ),
            {"id": uuid4(), "user_id": user_id},
        )
        conn.commit()
    finally:
        conn.close()

    _upgrade(isolated_postgres_db_url, "head")
    _downgrade(isolated_postgres_db_url, "f2a3b4c5d6e7")

    conn = _connect(isolated_postgres_db_url)
    try:
        assert (
            conn.execute(text("SELECT count(*) FROM roles WHERE code='CANDIDATE'")).scalar_one()
            == 1
        )
        assert (
            conn.execute(
                text("SELECT count(*) FROM user_roles WHERE role_code='CANDIDATE'")
            ).scalar_one()
            == 1
        )
    finally:
        conn.close()


def test_single_alembic_head_and_drift_check(isolated_postgres_db_url: str) -> None:
    cfg = _alembic_cfg(isolated_postgres_db_url)
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == [HEAD_REVISION]

    _upgrade(isolated_postgres_db_url, "head")
    conn = _connect(isolated_postgres_db_url)
    try:
        applied = conn.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
        assert applied == [HEAD_REVISION]
        assert PERMISSION_DESCRIPTIONS
    finally:
        conn.close()
