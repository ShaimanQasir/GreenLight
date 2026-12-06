"""Structured JSON-line stdout logger for Kubernetes observability."""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import UTC, datetime
from typing import Any


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON for stdout collection."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


_DEBUG_TRUTHY = {"1", "true", "yes", "on"}
_ALLOWED_TELEMETRY_KEYS = {"tokens_in", "tokens_out", "total_tokens", "budget_cap_tokens"}
_SENSITIVE_FIELD_TOKENS = ("secret", "password", "token", "api_key", "authorization", "jwt")


def is_debug_enabled(debug: bool | None = None) -> bool:
    """Return whether formatted terminal debug logging is active."""
    if debug is not None:
        return bool(debug)
    return os.getenv("DEBUG", "").strip().lower() in _DEBUG_TRUTHY


def _format_debug_value(key: str, value: Any) -> str:
    """Format a debug field value concisely while redacting secrets."""
    lowered_key = key.lower()
    if lowered_key not in _ALLOWED_TELEMETRY_KEYS and any(
        tok in lowered_key for tok in _SENSITIVE_FIELD_TOKENS
    ):
        return "***"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.2f}"
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    if len(text) > 140:
        text = text[:137] + "..."
    if " " in text and not (text.startswith("[") or text.startswith("{")):
        return f'"{text}"'
    return text


def debug_log(
    service: str,
    stage: str,
    message: str,
    *,
    debug: bool | None = None,
    **fields: Any,
) -> None:
    """Emit a formatted single-line debug print statement when DEBUG is enabled."""
    if not is_debug_enabled(debug):
        return
    now = datetime.now(UTC)
    ts = f"{now:%H:%M:%S}.{now.microsecond // 1000:03d}"
    svc = service.upper().strip()[:14]
    stg = stage.upper().strip()[:18]
    line = f"[{ts}] [DEBUG] [{svc:<14}] [{stg:<18}] {message}"
    pairs = [
        f"{k}={_format_debug_value(k, v)}"
        for k, v in fields.items()
        if v is not None
    ]
    if pairs:
        line = f"{line} | {' '.join(pairs)}"
    print(line, flush=True)


def configure_logging(level: str = "INFO", *, debug: bool | None = None) -> None:
    """Configure root logger with JSON stdout output once."""
    if debug is True:
        os.environ["DEBUG"] = "true"
    elif debug is False and "DEBUG" not in os.environ:
        os.environ["DEBUG"] = "false"
    root = logging.getLogger()
    root.setLevel(level.upper())
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]
