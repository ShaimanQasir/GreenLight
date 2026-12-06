"""Entrypoint for M11 Deterministic Verdict Engine microservice."""

from __future__ import annotations

from backend.shared.app_factory import create_service_app
from backend.verdict.routes import router
from backend.verdict.rules_loader import load_verdict_rules


async def _check_rules_ready() -> dict[str, bool]:
    try:
        load_verdict_rules()
        return {"rules_config": True}
    except Exception:
        return {"rules_config": False}


app = create_service_app(
    title="Greenlight Verdict Engine (M11)",
    version="1.0.0",
    readiness_check=_check_rules_ready,
)
app.include_router(router)
