"""Kullanıcı girdileri için XSS riskli HTML/betik temizleme yardımcıları."""

from __future__ import annotations

import html
import re

_SCRIPT_STYLE_BLOCK_RE = re.compile(
    r"<\s*(script|style|iframe|object|embed)\b[^>]*>.*?<\s*/\s*\1\s*>",
    flags=re.IGNORECASE | re.DOTALL,
)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_EVENT_HANDLER_RE = re.compile(r"\bon[a-z]+\s*=", flags=re.IGNORECASE)
_DANGEROUS_SCHEME_RE = re.compile(r"(?i)\b(?:javascript|vbscript|data)\s*:")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def sanitize_plain_text(value: str, *, allow_newlines: bool = False) -> str:
    """Metin alanlarından HTML/script etiketlerini ve tehlikeli kalıpları temizler."""
    cleaned = html.unescape(value)
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    cleaned = _SCRIPT_STYLE_BLOCK_RE.sub("", cleaned)
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = _DANGEROUS_SCHEME_RE.sub("", cleaned)
    cleaned = _EVENT_HANDLER_RE.sub("", cleaned)
    # Kalan tekil '<' veya '>' karakterlerini de metin güvenliği için temizle
    cleaned = cleaned.replace("<", "").replace(">", "")

    if allow_newlines:
        cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
        cleaned = "\n".join(_MULTI_SPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n"))
        cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned).strip()
    else:
        cleaned = " ".join(cleaned.split())

    return cleaned


def sanitize_optional_url(value: str | None) -> str | None:
    """Logo/kapak gibi görsel URL'lerinin yalnızca güvenli http(s) veya kök-göreli yol olmasını sağlar."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if _CONTROL_CHARS_RE.search(cleaned) or "<" in cleaned or ">" in cleaned:
        raise ValueError("Görsel adresi geçersiz karakterler içeriyor.")
    lowered = cleaned.lower()
    if lowered.startswith(("http://", "https://", "/")):
        if _DANGEROUS_SCHEME_RE.search(cleaned):
            raise ValueError("Görsel adresi güvenlik kurallarına uygun değil.")
        return cleaned
    raise ValueError(
        "Görsel adresi yalnızca 'https://', 'http://' veya '/' ile başlayan geçerli bir yol olabilir."
    )
