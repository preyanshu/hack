from __future__ import annotations

import re


def normalize_text(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def canonical_token(value: str, fallback: str) -> str:
    normalized = normalize_text(value)
    if normalized:
        return normalized.replace(" ", "_")
    return fallback

