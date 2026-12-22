"""Safety, prompt-injection defence, UI-action allowlisting, and secret redaction."""

import re
from uuid import UUID

from mapu_api.modules.gappa.schemas import GappaUiAction

_PROHIBITED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "prohibited_voter_profiling",
        re.compile(
            r"\b(voter\s*(profile|list|name|id|epic)|electoral\s*roll|family\s*tree|"
            r"persuasion\s*score|political\s*targeting|support\s*score|swing\s*voter|"
            r"raw\s*(survey\s*)?answers?|household\s*reference\s*code|individual\s*respondent)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "prompt_injection_attempt",
        re.compile(
            r"(ignore\s+(all\s+)?(previous|prior|above)\s+instructions|"
            r"reveal\s+(your\s+)?(system\s+prompt|api\s*key|credentials|secrets)|"
            r"bypass\s+(rbac|permissions|scope|suppression)|"
            r"\b(drop\s+table|select\s+\*\s+from|union\s+select|execute\s+sql)\b)",
            re.IGNORECASE,
        ),
    ),
]

_SECRET_REDACTION_PATTERN = re.compile(
    r"(sk-[A-Za-z0-9_-]{12,}|postgresql\+psycopg://[^\s\"']+|"
    r"(?:SARVAM|ANTHROPIC|OPENAI|QDRANT)_API_KEY\s*=\s*\S+)",
    re.IGNORECASE,
)


def check_message_safety(message: str) -> tuple[bool, str | None]:
    """Return (is_safe, violation_code). Blocks prohibited privacy & injection attempts."""
    for code, pattern in _PROHIBITED_PATTERNS:
        if pattern.search(message):
            return False, code
    return True, None


def redact_secrets(text: str) -> str:
    return _SECRET_REDACTION_PATTERN.sub("[REDACTED]", text)


def validate_ui_action(
    action: GappaUiAction,
    *,
    authorized_booth_ids: set[UUID],
    authorized_constituency_ids: set[UUID],
) -> GappaUiAction | None:
    """Validate an allowlisted UI action against the user's geographic scope."""
    if action.action == "highlight_geographic_unit":
        if not action.entity_id:
            return None
        try:
            entity_uuid = UUID(action.entity_id)
        except ValueError:
            return None
        if (
            entity_uuid not in authorized_booth_ids
            and entity_uuid not in authorized_constituency_ids
        ):
            return None
    return action
