from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="MAPU_", extra="ignore")
    environment: str = "development"
    database_url: str | None = None
    cors_origin: str = "http://localhost:5173"

    session_cookie_name: str = "mapu_session"
    csrf_cookie_name: str = "mapu_csrf"
    session_ttl_minutes: int = 480
    mfa_pending_ttl_minutes: int = 10
    cookie_secure: bool | None = None
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # Runtime limits can be tightened for small single-host production deployments.
    api_thread_tokens: int = 40
    api_limit_concurrency: int = 1000
    argon2_max_concurrent: int = 4
    # Maximum concurrent XLSX report exports (reports router uses a non-blocking semaphore).
    report_export_max_concurrent: int = Field(default=4, ge=1)

    login_rate_limit_attempts: int = 5
    login_rate_limit_window_minutes: int = 15

    # Fernet key (base64 urlsafe 32-byte key) for TOTP secret protection at rest.
    # In non-development environments, this must be explicitly configured.
    mfa_encryption_key: str | None = None

    # Configurable suppression threshold for Candidate-facing aggregates (provisional pending privacy-owner sign-off).
    candidate_suppression_threshold: int = 10

    # Private local directory for optional issue photo evidence (never publicly served).
    evidence_storage_dir: str = "data/private_evidence"
    evidence_uploads_enabled: bool = True

    @property
    def is_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment != "development"


settings = Settings()
