"""Shared normalization helpers for voter names and concise booth/elector addresses."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

_PIN_RE = re.compile(r"\b\d{6}\b")
_MULTI_SPACE_RE = re.compile(r"\s+")
_BOILERPLATE_RE = re.compile(
    r"\b(?:polling\s+station|booth\s+no\.?|part\s+no\.?|constituency|ward\s+no\.?\s*\d+|north\s+goa|goa)\b",
    re.IGNORECASE,
)
_APOSTROPHES = ("'", "\u2019", "\u2018", "\u02bc", "`", "\u00b4")


def _strip_diacritics(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_voter_search_text(value: str | None) -> str:
    """Normalize text for voter search without changing stored voter records.

    Uses Unicode NFKD, removes combining marks, casefolds, drops apostrophes and
    replaces all other punctuation with spaces. This makes accented, ALL-CAPS,
    title-case, hyphenated and apostrophe names match consistently.
    """
    if not value:
        return ""
    text = _strip_diacritics(str(value)).casefold()
    for apostrophe in _APOSTROPHES:
        text = text.replace(apostrophe, "")
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(cleaned.split())


def _normalize_with_punctuation_spaces(value: str | None) -> str:
    """Variant that treats apostrophes as separators so "D Souza" also matches "D'Souza"."""
    if not value:
        return ""
    text = _strip_diacritics(str(value)).casefold()
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(cleaned.split())


def voter_search_tokens(value: str | None) -> list[str]:
    return normalize_voter_search_text(value).split()


def voter_search_matches(
    query: str | None,
    *,
    text_fields: Iterable[str | None],
    identifier_fields: Iterable[str | int | None] = (),
) -> bool:
    """Return True when every query token matches the candidate elector.

    Text fields (names, relative name, address) match on word prefixes, which
    supports partial names and initials without matching arbitrary substrings.
    Identifier fields (serial number, EPIC, reference code) keep substring search.
    """
    tokens = voter_search_tokens(query)
    if not tokens:
        return True

    words: set[str] = set()
    for field in text_fields:
        if not field:
            continue
        words.update(normalize_voter_search_text(field).split())
        words.update(_normalize_with_punctuation_spaces(field).split())

    identifiers = " ".join(
        normalize_voter_search_text(str(field))
        for field in identifier_fields
        if field is not None and str(field).strip()
    )

    for token in tokens:
        if any(word.startswith(token) for word in words):
            continue
        if token in identifiers:
            continue
        return False
    return True


def format_voter_name(raw: str | None) -> str | None:
    """Trim, collapse whitespace, and normalize ALL-CAPS voter names while preserving apostrophes."""
    if raw is None:
        return None
    cleaned = _MULTI_SPACE_RE.sub(" ", raw.replace("\r", " ").replace("\n", " ")).strip()
    if not cleaned:
        return None
    # Only re-case if the entire string is uppercase or lowercase
    if cleaned.isupper() or cleaned.islower():
        tokens = []
        for tok in cleaned.split(" "):
            if "'" in tok:
                parts = tok.split("'")
                tokens.append("'".join(p.capitalize() if p else "" for p in parts))
            else:
                tokens.append(tok.capitalize())
        return " ".join(tokens)
    return cleaned


def format_short_booth_address(
    booth_code: str | None,
    booth_name: str | None,
    *,
    max_len: int = 56,
) -> str:
    """Return concise '<booth_code> · <primary venue>' stripping verbose boilerplate & pin codes."""
    code = _MULTI_SPACE_RE.sub(" ", (booth_code or "")).strip()
    raw_name = _MULTI_SPACE_RE.sub(" ", (booth_name or "")).strip()

    if not raw_name:
        if code:
            return f"Booth #{code}" if code.isdigit() else code
        return "N/A"

    # Strip pin codes and boilerplate
    short = _PIN_RE.sub("", raw_name)
    short = _BOILERPLATE_RE.sub("", short)
    # Abbreviate common institutional prefixes for compact display
    short = re.sub(r"\bGovernment\b", "Govt", short, flags=re.IGNORECASE)
    short = re.sub(r"\bPrimary\s+School\b", "Primary School", short, flags=re.IGNORECASE)
    short = re.sub(r"\bHigh\s+School\b", "High School", short, flags=re.IGNORECASE)
    # Collapse duplicate commas/spaces
    short = re.sub(r"\s*,\s*,+", ", ", short)
    short = _MULTI_SPACE_RE.sub(" ", short).strip(" ,;-")

    # Keep concise primary building + locality (at most first 2 comma segments)
    segments = [s.strip() for s in short.split(",") if s.strip()]
    if len(segments) > 2:
        short = ", ".join(segments[:2])

    label = f"{code} · {short}" if code else short
    if len(label) > max_len:
        label = label[: max_len - 1].rstrip(" ,;-") + "…"
    return label or (code or "N/A")


def format_short_elector_address(
    house_no: str | None,
    section_name: str | None,
    full_address: str | None,
    *,
    max_len: int = 52,
) -> str:
    """Return concise voter house + locality address stripping pin codes and boilerplate."""
    parts: list[str] = []
    h = _MULTI_SPACE_RE.sub(" ", (house_no or "")).strip()
    if h and h not in ("-", "--", "NA", "N/A", "0"):
        if re.match(r"^(h\.?\s*no|house\s*no)", h, re.IGNORECASE):
            parts.append(h)
        else:
            parts.append(f"H.No. {h}")
    sec = _MULTI_SPACE_RE.sub(" ", (section_name or "")).strip()
    if sec:
        sec = _PIN_RE.sub("", sec).strip(" ,;-")
        parts.append(sec)

    if parts:
        short = ", ".join(parts)
    else:
        fallback = _MULTI_SPACE_RE.sub(" ", (full_address or "")).strip()
        fallback = _PIN_RE.sub("", fallback).strip(" ,;-")
        short = fallback or "N/A"

    if len(short) > max_len:
        short = short[: max_len - 1].rstrip(" ,;-") + "…"
    return short or "N/A"
