"""Idempotent provisioning for the first Mandrem field deployment (4 surveyors, 2 booths)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mapu_api.core.security import hash_password
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_FIELD_WORKER
from mapu_api.modules.assignments.models import BoothDailyAssignment
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.identity.service import normalize_login_identifier, normalize_username
from mapu_api.modules.organisation.models import (
    Booth,
    Constituency,
    User,
    UserGeographicScope,
    UserRole,
)


@dataclass(frozen=True)
class SurveyorSpec:
    full_name: str
    contact_phone: str
    booth_code: str


FIRST_FIELD_DATE = date(2026, 12, 24)


def load_surveyors_from_env() -> tuple[SurveyorSpec, ...]:
    raw = os.environ.get("MAPU_FIELD_SURVEYORS_JSON", "").strip()
    if not raw:
        raise RuntimeError(
            "Provide surveyors explicitly or set MAPU_FIELD_SURVEYORS_JSON."
        )
    data = json.loads(raw)
    return tuple(
        SurveyorSpec(
            full_name=item["full_name"],
            contact_phone=item["contact_phone"],
            booth_code=item["booth_code"],
        )
        for item in data
    )


def provision_first_field_deployment(
    db: Session,
    *,
    surveyors: tuple[SurveyorSpec, ...] | None = None,
    actor_user_id: UUID | None = None,
    assignment_date: date = FIRST_FIELD_DATE,
    handoff_file: Path | None = None,
) -> dict[str, object]:
    """Idempotently provision 4 FIELD_WORKER accounts and 4 BoothDailyAssignment rows."""
    target_surveyors = surveyors if surveyors is not None else load_surveyors_from_env()
    mandrem = db.scalar(
        select(Constituency).where(
            Constituency.code == "AC-01-MANDREM",
            Constituency.status == "active",
        )
    )
    if mandrem is None:
        raise RuntimeError("Canonical constituency AC-01-MANDREM not found or inactive.")

    booths_by_code: dict[str, Booth] = {}
    for code in ("AC01-037", "AC01-038"):
        booth = db.scalar(
            select(Booth).where(
                Booth.code == code,
                Booth.constituency_id == mandrem.id,
                Booth.status == "active",
            )
        )
        if booth is None:
            raise RuntimeError(f"Canonical Mandrem booth {code} missing or not in AC-01-MANDREM.")
        booths_by_code[code] = booth

    if actor_user_id is None:
        actor_user_id = db.scalar(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .where(
                User.status == "active",
                UserRole.role_code == ROLE_ADMIN,
                UserRole.revoked_at.is_(None),
            )
            .order_by(User.created_at.asc())
        )
    if actor_user_id is None:
        raise RuntimeError("No active ADMIN user available to record assignment ownership.")

    handoff_entries: list[dict[str, str]] = []
    account_results: list[dict[str, object]] = []
    assignment_results: list[dict[str, object]] = []

    for spec in target_surveyors:
        booth = booths_by_code[spec.booth_code]
        norm_key = normalize_login_identifier(spec.full_name)
        clean_name = normalize_username(spec.full_name)

        user = db.scalar(select(User).where(func.lower(User.username) == norm_key))
        created_account = False
        if user is None:
            user = User(
                email=None,
                username=clean_name,
                display_name=clean_name,
                contact_phone=spec.contact_phone,
                password_hash=hash_password(spec.contact_phone),
                must_change_password=True,
                status="active",
            )
            db.add(user)
            db.flush()
            created_account = True
            handoff_entries.append(
                {
                    "login_id": clean_name,
                    "assigned_booth": booth.code,
                    "assignment_date": assignment_date.isoformat(),
                    "must_change_password": "true",
                }
            )
            record_audit_event(
                db,
                actor_user_id=actor_user_id,
                action="user.provisioned_surveyor",
                target_type="user",
                target_id=user.id,
                outcome="success",
            )

        has_role = db.scalar(
            select(UserRole).where(
                UserRole.user_id == user.id,
                UserRole.role_code == ROLE_FIELD_WORKER,
                UserRole.revoked_at.is_(None),
            )
        )
        if has_role is None:
            db.add(
                UserRole(
                    user_id=user.id,
                    role_code=ROLE_FIELD_WORKER,
                    assigned_by=actor_user_id,
                )
            )

        has_scope = db.scalar(
            select(UserGeographicScope).where(
                UserGeographicScope.user_id == user.id,
                UserGeographicScope.constituency_id == mandrem.id,
                UserGeographicScope.booth_id == booth.id,
            )
        )
        if has_scope is None:
            db.add(
                UserGeographicScope(
                    user_id=user.id,
                    constituency_id=mandrem.id,
                    booth_id=booth.id,
                    granted_by=actor_user_id,
                )
            )
        db.flush()

        daily = db.scalar(
            select(BoothDailyAssignment).where(
                BoothDailyAssignment.assignment_date == assignment_date,
                BoothDailyAssignment.booth_id == booth.id,
                BoothDailyAssignment.field_worker_id == user.id,
                BoothDailyAssignment.status != "cancelled",
            )
        )
        created_assignment = False
        if daily is None:
            daily = BoothDailyAssignment(
                assignment_date=assignment_date,
                booth_id=booth.id,
                field_worker_id=user.id,
                assigned_by=actor_user_id,
                status="assigned",
                instruction=f"Mandrem {booth.code} fieldwork on {assignment_date.isoformat()}",
            )
            db.add(daily)
            db.flush()
            created_assignment = True
            record_audit_event(
                db,
                actor_user_id=actor_user_id,
                action="assignment.daily.created",
                target_type="booth_daily_assignment",
                target_id=daily.id,
                outcome="success",
            )

        account_results.append(
            {
                "user_id": str(user.id),
                "username": user.username,
                "display_name": user.display_name,
                "role": ROLE_FIELD_WORKER,
                "booth_code": booth.code,
                "created": created_account,
                "must_change_password": user.must_change_password,
            }
        )
        assignment_results.append(
            {
                "assignment_id": str(daily.id),
                "assignment_date": daily.assignment_date.isoformat(),
                "booth_id": str(booth.id),
                "booth_code": booth.code,
                "field_worker_id": str(user.id),
                "field_worker_name": user.display_name,
                "status": daily.status,
                "created": created_assignment,
            }
        )

    db.commit()

    if handoff_file is not None and handoff_entries:
        handoff_file.parent.mkdir(parents=True, exist_ok=True)
        handoff_file.write_text(
            json.dumps(
                {
                    "generated_for_date": assignment_date.isoformat(),
                    "constituency": "AC-01-MANDREM",
                    "note": "One-time temporary credentials. Excluded from Git. Rotate on first login.",
                    "accounts": handoff_entries,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    return {
        "constituency_id": str(mandrem.id),
        "booths": {code: str(b.id) for code, b in booths_by_code.items()},
        "accounts": account_results,
        "assignments": assignment_results,
        "new_credentials_written": len(handoff_entries),
    }
