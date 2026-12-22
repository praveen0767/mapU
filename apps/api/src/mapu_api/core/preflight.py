"""Startup configuration preflight checks for mapU API.

Validates required runtime configuration without ever logging secrets or credentials.
"""

from __future__ import annotations

import sys

from cryptography.fernet import Fernet

from mapu_api.core.config import settings

ALLOWED_ENVIRONMENTS = {"development", "local_deploy", "staging", "production"}


def validate_runtime_configuration() -> list[str]:
    """Return a list of configuration validation errors (empty when valid)."""
    errors: list[str] = []

    if settings.environment not in ALLOWED_ENVIRONMENTS:
        errors.append(
            f"MAPU_ENVIRONMENT must be one of {sorted(ALLOWED_ENVIRONMENTS)} "
            f"(observed: '{settings.environment}')."
        )

    if not settings.database_url or not settings.database_url.strip():
        errors.append("MAPU_DATABASE_URL must be configured.")
    elif "REPLACE_WITH_" in settings.database_url:
        errors.append("MAPU_DATABASE_URL contains an unreplaced placeholder value.")

    if settings.environment != "development":
        if not settings.mfa_encryption_key or "REPLACE_WITH_" in settings.mfa_encryption_key:
            errors.append(
                "MAPU_MFA_ENCRYPTION_KEY must be explicitly configured outside development."
            )
        else:
            try:
                Fernet(settings.mfa_encryption_key.encode("ascii"))
            except (ValueError, TypeError):
                errors.append("MAPU_MFA_ENCRYPTION_KEY is not a valid Fernet key.")

    if settings.environment in {"staging", "production"} and not settings.is_cookie_secure:
        errors.append("MAPU_COOKIE_SECURE must be enabled in staging and production.")

    if settings.cors_origin.strip() == "*":
        errors.append("MAPU_CORS_ORIGIN must not use wildcard '*'.")

    return errors


def main() -> int:
    errors = validate_runtime_configuration()
    if errors:
        for err in errors:
            print(f"CONFIG ERROR: {err}", file=sys.stderr)
        return 1
    print(f"mapU preflight OK (environment={settings.environment})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
