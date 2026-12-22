"""Idempotent local helper to create a DRAFT Mandrem 5-question community research instrument.

Preserves all existing published questionnaires untouched; requires explicit Researcher/Admin review
and publication before field deployment.
"""

from sqlalchemy import select

from mapu_api.core.database import SessionLocal
from mapu_api.modules.access_control.policy import ROLE_ADMIN, ROLE_RESEARCHER
from mapu_api.modules.organisation.models import User, UserRole
from mapu_api.modules.questionnaires.models import SurveyVersion
from mapu_api.modules.questionnaires.service import create_draft_version
from mapu_api.modules.questionnaires.templates import (
    MANDREM_TEMPLATE_CODE,
    build_mandrem_community_research_template,
)


def main() -> None:
    if SessionLocal is None:
        raise RuntimeError("MAPU_DATABASE_URL is not configured.")
    db = SessionLocal()
    try:
        existing = db.scalar(
            select(SurveyVersion)
            .where(SurveyVersion.code == MANDREM_TEMPLATE_CODE)
            .order_by(SurveyVersion.version_number.desc())
        )
        if existing is not None:
            print(
                f"Existing instrument preserved: {existing.code} v{existing.version_number} "
                f"(status={existing.status}, id={existing.id})."
            )
            return

        actor = db.scalar(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .where(User.status == "active", UserRole.role_code.in_((ROLE_RESEARCHER, ROLE_ADMIN)))
            .limit(1)
        )
        if actor is None:
            print("No active Researcher or Admin user exists yet; skipping draft seed.")
            return

        tpl = build_mandrem_community_research_template()
        sv = create_draft_version(
            db,
            actor_user_id=actor.id,
            code=tpl.code,
            title=tpl.title,
            description=tpl.description,
            questions=tpl.questions,
            request_id="seed-mandrem-community-research-draft",
        )
        print(
            f"Created draft instrument: {sv.code} v{sv.version_number} "
            f"(status={sv.status}, questions={len(sv.questions)}, id={sv.id})."
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
