from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict


class GappaSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.gappa", extra="ignore")

    gappa_enabled: bool = True

    # Primary reasoning provider: Sarvam Token Factory (OpenAI-compatible)
    sarvam_api_key: str | None = None
    sarvam_base_url: str = "https://api.sarvam.ai/v2"
    gappa_model: str = "glm5.3-flash"
    gappa_fallback_model: str = "deepseek-v4.1-flash"

    # Optional Anthropic provider
    anthropic_api_key: str | None = None
    anthropic_model: str | None = None

    # Translation & Embeddings
    sarvam_translate_model: str = "sarvam-translate:v1"
    sarvam_embedding_model: str = "embeddinggemma-2"
    sarvam_embedding_dimensions: int = 768
    openai_api_key: str | None = None
    openai_embedding_model: str = "text-embedding-3-large"
    openai_embedding_dimensions: int = 1536

    # Vector retrieval (Qdrant — localhost only)
    qdrant_url: str | None = None
    qdrant_api_key: str | None = None
    qdrant_collection: str = "mapu_approved_docs"

    # Budget & token guardrails (INR pre-tax)
    gappa_monthly_limit_inr: Decimal = Decimal("420.00")
    gappa_soft_alert_inr: Decimal = Decimal("350.00")
    gappa_monthly_translation_chars: int = 75000
    gappa_monthly_audio_hours: Decimal = Decimal("5.0")

    gappa_max_input_tokens: int = 2500
    gappa_max_output_tokens: int = 600
    gappa_max_tool_rounds: int = 3
    gappa_rate_limit: int = 30
    gappa_retrieval_limit: int = 4
    gappa_timeout_seconds: float = 20.0

    @property
    def has_sarvam_key(self) -> bool:
        return bool(
            self.sarvam_api_key
            and self.sarvam_api_key.strip()
            and not self.sarvam_api_key.startswith("REPLACE_")
        )

    @property
    def has_anthropic_key(self) -> bool:
        return bool(
            self.anthropic_api_key
            and self.anthropic_api_key.strip()
            and not self.anthropic_api_key.startswith("REPLACE_")
        )

    @property
    def has_openai_key(self) -> bool:
        return bool(
            self.openai_api_key
            and self.openai_api_key.strip()
            and not self.openai_api_key.startswith("REPLACE_")
        )

    @property
    def has_embedding_key(self) -> bool:
        return self.has_sarvam_key or self.has_openai_key

    @property
    def active_embedding_provider(self) -> str:
        if self.has_sarvam_key:
            return "sarvam"
        if self.has_openai_key:
            return "openai"
        return "unconfigured"

    @property
    def active_embedding_model(self) -> str:
        if self.has_sarvam_key:
            return self.sarvam_embedding_model
        if self.has_openai_key:
            return self.openai_embedding_model
        return self.sarvam_embedding_model

    @property
    def active_embedding_dimensions(self) -> int:
        if self.has_sarvam_key:
            return self.sarvam_embedding_dimensions
        if self.has_openai_key:
            return self.openai_embedding_dimensions
        return self.sarvam_embedding_dimensions

    @property
    def active_provider_name(self) -> str:
        if self.has_sarvam_key:
            return "sarvam_token_factory"
        if self.has_anthropic_key:
            return "anthropic"
        return "unconfigured"


gappa_settings = GappaSettings()
