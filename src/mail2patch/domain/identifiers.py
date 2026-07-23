from __future__ import annotations

import hashlib
import re


def stable_id(prefix: str, *parts: str, length: int = 16) -> str:
    payload = "\x1f".join(part.strip() for part in parts).encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()[:length]
    return f"{prefix}_{digest}"


def safe_slug(value: str, *, fallback: str = "case", max_length: int = 48) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return (slug or fallback)[:max_length].rstrip("-")
