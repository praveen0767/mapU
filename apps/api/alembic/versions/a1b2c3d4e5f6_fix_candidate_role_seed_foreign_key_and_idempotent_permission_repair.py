from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op
from mapu_api.modules.access_control.policy import PERMISSION_DESCRIPTIONS, ROLE_PERMISSIONS

revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "3c1dee9124a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


CANDIDATE_CODE = "CANDIDATE"
CANDIDATE_DESCRIPTION = "Candidate read-only geospatial and published research view"


def _seen_role_permission_codes() -> tuple[set[str], set[str]]:
    permission_codes: set[str] = set()
    role_codes: set[str] = set()
    for role_code, perms in ROLE_PERMISSIONS.items():
        role_codes.add(role_code)
        permission_codes.update(perms)
    return permission_codes, role_codes


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Ensure the CANDIDATE role exists before any FK references it.
    conn.execute(
        sa.text("INSERT INTO roles (code, description) VALUES (:code, :desc) ON CONFLICT (code) DO NOTHING"),
        {"code": CANDIDATE_CODE, "desc": CANDIDATE_DESCRIPTION},
    )

    permission_codes, _role_codes = _seen_role_permission_codes()

    # 2. Idempotently seed any missing permissions used by role-permission grants.
    for code, desc in PERMISSION_DESCRIPTIONS.items():
        if code in permission_codes:
            conn.execute(
                sa.text("INSERT INTO permissions (code, description) VALUES (:code, :desc) ON CONFLICT (code) DO NOTHING"),
                {"code": code, "desc": desc},
            )

    # 3. Idempotently seed role-permission grants without creating duplicates.
    now = datetime.now(UTC)
    rp_rows = [
        {"role_code": role_code, "permission_code": perm_code, "granted_at": now}
        for role_code, perms in ROLE_PERMISSIONS.items()
        for perm_code in perms
    ]
    rp_table = sa.table(
        "role_permissions",
        sa.column("role_code", sa.String),
        sa.column("permission_code", sa.String),
        sa.column("granted_at", sa.DateTime(timezone=True)),
    )
    conn.execute(rp_table.insert().on_conflict_do_nothing(index_elements=["role_code", "permission_code"]), rp_rows)


def downgrade() -> None:
    conn = op.get_bind()
    permission_codes, _role_codes = _seen_role_permission_codes()

    # Remove role-permission grants introduced for CANDIDATE first so the FK
    # cleanup below cannot hit a live FK reference.
    conn.execute(sa.text("DELETE FROM role_permissions WHERE role_code = 'CANDIDATE'"))

    # Remove any remaining role-permission rows for the permission codes seeded
    # by this repair. Keep it idempotent against other migrations that may have
    # added the same permission codes later.
    conn.execute(
        sa.text("DELETE FROM role_permissions WHERE permission_code = ANY(:codes)"),
        {"codes": sorted(permission_codes)},
    )

    # Remove only the permission rows seeded by this repair migration.
    # Do not remove any permissions that were already present before this repair
    # or that may have been added by later migrations.
    conn.execute(
        sa.text("DELETE FROM permissions WHERE code = ANY(:codes)"),
        {"codes": sorted(permission_codes)},
    )

    # Remove the seeded CANDIDATE role only if it has no user-role references,
    # so the downgrade cannot delete a role that has acquired assigned users.
    conn.execute(
        sa.text(
            "DELETE FROM roles WHERE code = 'CANDIDATE' "
            "AND NOT EXISTS (SELECT 1 FROM user_roles WHERE role_code = 'CANDIDATE')"
        )
    )
