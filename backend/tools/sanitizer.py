"""Prompt-injection and HTML sanitization module (re-exports shared sanitizer cleanly)."""

from __future__ import annotations

from backend.shared.sanitizer import (
    BLOCKED_INJECTIONS_COUNTER,
    SanitizeResult,
    sanitize_untrusted_text,
)

__all__ = [
    "BLOCKED_INJECTIONS_COUNTER",
    "SanitizeResult",
    "sanitize_untrusted_text",
]
