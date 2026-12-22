"""External reasoning, embedding & translation provider adapters (Sarvam Token Factory)."""

import math
import time
from dataclasses import dataclass
from typing import Literal, Protocol

import httpx

from mapu_api.modules.gappa.config import GappaSettings, gappa_settings

EMBEDDING_EXPECTED_DIMENSIONS = 768
EmbeddingTask = Literal["document", "query"]

# Process-level telemetry of most recent live embedding request (None = never attempted)
_last_embedding_request_ok: bool | None = None


def get_last_embedding_request_status() -> bool | None:
    return _last_embedding_request_ok


def set_last_embedding_request_status(status: bool | None) -> None:
    global _last_embedding_request_ok
    _last_embedding_request_ok = status


class ProviderUnconfiguredError(RuntimeError):
    """Raised when no external reasoning API key is configured."""


class ProviderRequestError(RuntimeError):
    """Raised on upstream timeout, rate limit, or malformed provider output."""


@dataclass(frozen=True)
class ProviderUsage:
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    model: str


@dataclass(frozen=True)
class ProviderResult:
    text: str
    usage: ProviderUsage


@dataclass(frozen=True)
class EmbeddingUsage:
    input_tokens: int
    model: str


@dataclass(frozen=True)
class EmbeddingResult:
    vectors: list[list[float]]
    dimensions: int
    usage: EmbeddingUsage


class EmbeddingProviderPort(Protocol):
    def embed(
        self,
        texts: list[str],
        *,
        task: EmbeddingTask = "document",
        titles: list[str] | None = None,
    ) -> EmbeddingResult: ...


class ReasoningProviderPort(Protocol):
    def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int,
    ) -> ProviderResult: ...


class TranslationProviderPort(Protocol):
    def translate_to_devanagari_konkani(self, text: str) -> tuple[str, int]: ...


class SarvamTokenFactoryAdapter:
    """OpenAI-compatible Sarvam Token Factory adapter (https://api.sarvam.ai/v2)."""

    def __init__(self, cfg: GappaSettings = gappa_settings) -> None:
        self._cfg = cfg

    def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int,
    ) -> ProviderResult:
        if not self._cfg.has_sarvam_key:
            raise ProviderUnconfiguredError("SARVAM_API_KEY is not configured.")

        url = f"{self._cfg.sarvam_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._cfg.sarvam_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._cfg.gappa_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": min(max_output_tokens, self._cfg.gappa_max_output_tokens),
            "temperature": 0.1,
        }
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                resp = httpx.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self._cfg.gappa_timeout_seconds,
                )
                if resp.status_code >= 500 and attempt == 0:
                    time.sleep(0.25)
                    continue
                resp.raise_for_status()
                data = resp.json()
                raw_text = data["choices"][0]["message"].get("content")
                if raw_text is None or not str(raw_text).strip():
                    raise ProviderRequestError(
                        "Sarvam reasoning response returned empty content "
                        "(reasoning tokens may have exhausted max_tokens)."
                    )
                text = str(raw_text).strip()
                usage = data.get("usage") or {}
                prompt_details = usage.get("prompt_tokens_details") or {}
                return ProviderResult(
                    text=text,
                    usage=ProviderUsage(
                        input_tokens=int(usage.get("prompt_tokens", 0)),
                        cached_tokens=int(prompt_details.get("cached_tokens", 0)),
                        output_tokens=int(usage.get("completion_tokens", 0)),
                        model=str(data.get("model", self._cfg.gappa_model)),
                    ),
                )
            except httpx.TimeoutException as exc:
                last_exc = exc
                if attempt == 0:
                    time.sleep(0.25)
                    continue
                break
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
                last_exc = exc
                break
        raise ProviderRequestError(f"Sarvam reasoning request failed: {last_exc}") from last_exc


class SarvamTranslateAdapter:
    """Formal Sarvam Translate adapter for explicit Devanagari Konkani (kok-IN)."""

    def __init__(self, cfg: GappaSettings = gappa_settings) -> None:
        self._cfg = cfg

    def translate_to_devanagari_konkani(self, text: str) -> tuple[str, int]:
        if not self._cfg.has_sarvam_key:
            raise ProviderUnconfiguredError("SARVAM_API_KEY is not configured for translation.")
        if len(text) > 2000:
            text = text[:1997] + "..."
        try:
            resp = httpx.post(
                "https://api.sarvam.ai/translate",
                headers={
                    "api-subscription-key": str(self._cfg.sarvam_api_key),
                    "Content-Type": "application/json",
                },
                json={
                    "input": text,
                    "source_language_code": "en-IN",
                    "target_language_code": "kok-IN",
                    "model": self._cfg.sarvam_translate_model,
                },
                timeout=self._cfg.gappa_timeout_seconds,
            )
            resp.raise_for_status()
            translated = str(resp.json()["translated_text"])
            return translated, len(text)
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise ProviderRequestError(f"Sarvam Translate failed: {exc}") from exc


def format_embedding_input(text: str, *, task: EmbeddingTask, title: str | None = None) -> str:
    """Apply consistent EmbeddingGemma 2 retrieval task prefixes."""
    clean = text.strip()
    if task == "query":
        return f"task: search result | query: {clean}"
    clean_title = (title or "none").strip() or "none"
    return f"title: {clean_title} | text: {clean}"


class SarvamEmbeddingAdapter:
    """OpenAI-compatible Sarvam EmbeddingGemma 2 adapter (https://api.sarvam.ai/v2/embeddings)."""

    def __init__(self, cfg: GappaSettings = gappa_settings) -> None:
        self._cfg = cfg

    def embed(
        self,
        texts: list[str],
        *,
        task: EmbeddingTask = "document",
        titles: list[str] | None = None,
    ) -> EmbeddingResult:
        if not self._cfg.has_sarvam_key:
            raise ProviderUnconfiguredError(
                "SARVAM_API_KEY is not configured; refusing to generate fabricated embeddings."
            )
        if not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
            raise ValueError("Embedding input must be a non-empty list of non-empty strings.")
        if titles is not None and len(titles) != len(texts):
            raise ValueError("titles length must match texts length.")

        formatted = [
            format_embedding_input(
                t,
                task=task,
                title=titles[idx] if titles is not None else None,
            )
            for idx, t in enumerate(texts)
        ]

        url = f"{self._cfg.sarvam_base_url.rstrip('/')}/embeddings"
        headers = {
            "Authorization": f"Bearer {self._cfg.sarvam_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._cfg.sarvam_embedding_model,
            "input": formatted,
        }
        expected_dim = self._cfg.sarvam_embedding_dimensions

        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                resp = httpx.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self._cfg.gappa_timeout_seconds,
                )
                if resp.status_code >= 500 and attempt == 0:
                    time.sleep(0.25)
                    continue
                resp.raise_for_status()
                body = resp.json()
                data = body.get("data")
                if not isinstance(data, list) or len(data) != len(texts):
                    raise ProviderRequestError(
                        f"Embedding response count mismatch: expected {len(texts)}, "
                        f"got {len(data) if isinstance(data, list) else type(data).__name__}."
                    )

                # Enforce strict response ordering matching input indices 0..N-1
                ordered = sorted(data, key=lambda item: int(item["index"]))
                indices = [int(item["index"]) for item in ordered]
                if indices != list(range(len(texts))):
                    raise ProviderRequestError(
                        f"Embedding response index ordering invalid: {indices}."
                    )

                vectors: list[list[float]] = []
                for idx, item in enumerate(ordered):
                    raw_vec = item.get("embedding")
                    if not isinstance(raw_vec, list) or len(raw_vec) != expected_dim:
                        raise ProviderRequestError(
                            f"Embedding vector {idx} dimension mismatch: expected {expected_dim}, "
                            f"got {len(raw_vec) if isinstance(raw_vec, list) else 'invalid'}."
                        )
                    vec: list[float] = []
                    for val in raw_vec:
                        if isinstance(val, bool) or not isinstance(val, (int, float)):
                            raise ProviderRequestError(
                                f"Embedding vector {idx} contains non-numeric value."
                            )
                        fval = float(val)
                        if not math.isfinite(fval):
                            raise ProviderRequestError(
                                f"Embedding vector {idx} contains non-finite value ({fval})."
                            )
                        vec.append(fval)
                    vectors.append(vec)

                usage_raw = body.get("usage") or {}
                prompt_tokens = int(
                    usage_raw.get("prompt_tokens", usage_raw.get("total_tokens", 0))
                )
                model_name = str(body.get("model", self._cfg.sarvam_embedding_model))
                set_last_embedding_request_status(True)
                return EmbeddingResult(
                    vectors=vectors,
                    dimensions=expected_dim,
                    usage=EmbeddingUsage(input_tokens=prompt_tokens, model=model_name),
                )
            except httpx.TimeoutException as exc:
                last_exc = exc
                if attempt == 0:
                    time.sleep(0.25)
                    continue
                break
            except ProviderRequestError as exc:
                last_exc = exc
                break
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
                last_exc = exc
                break

        set_last_embedding_request_status(False)
        raise ProviderRequestError(f"Sarvam embedding request failed: {last_exc}") from last_exc
