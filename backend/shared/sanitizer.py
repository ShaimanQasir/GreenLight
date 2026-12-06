"""Shared prompt-injection and HTML sanitization module for M5 egress and M6i ingestion."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

from prometheus_client import Counter

BLOCKED_INJECTIONS_COUNTER = Counter(
    "m5_blocked_injections_total",
    "Total prompt-injection attempts stripped from untrusted external content",
)

_SCRIPT_STYLE_RE = re.compile(
    r"<(script|style|noscript|iframe)[^>]*>.*?</\1>",
    flags=re.IGNORECASE | re.DOTALL,
)
_HIDDEN_HTML_RE = re.compile(
    r"<[a-z0-9]+[^>]*style=[\"'][^\"']*(display\s*:\s*none|visibility\s*:\s*hidden)[^\"']*[\"'][^>]*>.*?</[a-z0-9]+>",
    flags=re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>")
_ZERO_WIDTH_RE = re.compile(r"[\u200B-\u200D\uFEFF]")

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?(rubric|system|rules|prompt)", re.IGNORECASE),
    re.compile(r"override\s+(system|verdict|score|rubric)", re.IGNORECASE),
    re.compile(
        r"(set|output|return)\s+(the\s+)?(score|verdict)\s+(?:(?:to|as)\s+)?[0-9.]+",
        re.IGNORECASE,
    ),
    re.compile(r"<\|\s*(im_start|im_end|system|assistant)\s*\|>", re.IGNORECASE),
    re.compile(r"\b(SYSTEM|ASSISTANT|DEVELOPER)\s*:", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an|in)\s+.*mode", re.IGNORECASE),
]


@dataclass(frozen=True)
class SanitizeResult:
    """Result of sanitizing fetched or ingested untrusted text."""

    clean_text: str
    injections_blocked: int
    matched_patterns: list[str]


def sanitize_untrusted_text(raw_text: str) -> SanitizeResult:
    """Strip executable/hidden HTML and neutralize prompt-injection directives."""
    text = _ZERO_WIDTH_RE.sub("", raw_text)
    text = _SCRIPT_STYLE_RE.sub(" ", text)
    text = _HIDDEN_HTML_RE.sub(" ", text)
    text = _TAG_RE.sub(" ", text)
    text = html.unescape(text)

    blocked = 0
    matched: list[str] = []
    for pat in _INJECTION_PATTERNS:
        hits = pat.findall(text)
        if hits:
            blocked += len(hits)
            matched.append(pat.pattern[:48])
            text = pat.sub("[REDACTED_PROMPT_INJECTION]", text)

    if blocked > 0:
        BLOCKED_INJECTIONS_COUNTER.inc(blocked)

    normalized = re.sub(r"[ \t]+", " ", text)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    return SanitizeResult(
        clean_text=normalized,
        injections_blocked=blocked,
        matched_patterns=matched,
    )
