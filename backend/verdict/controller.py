"""Controller layer for M11 Verdict Engine translating validated DTOs into ApiResponse."""

from __future__ import annotations

from fastapi.responses import JSONResponse

from backend.shared.responses import BadRequestError, ok
from backend.shared.schemas import DimensionName
from backend.verdict.engine import DeterministicVerdictEngine
from backend.verdict.schemas import VerdictRequest, WhatIfRequest


class VerdictController:
    """Validates verdict requests and formats deterministic responses."""

    def __init__(self, engine: DeterministicVerdictEngine | None = None) -> None:
        self._engine = engine or DeterministicVerdictEngine()

    def compute_verdict(self, payload: VerdictRequest) -> JSONResponse:
        try:
            result = self._engine.evaluate(payload)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        return ok(data=result.model_dump(mode="json"), message="Verdict computed deterministically")

    def compute_whatif(self, payload: WhatIfRequest) -> JSONResponse:
        base_result = self._engine.evaluate(payload.verdict_input)
        applied_result = None

        if payload.apply_target_dimension is not None and payload.apply_new_score is not None:
            modified = payload.verdict_input.model_copy(deep=True)
            modified.version = payload.verdict_input.version + 1
            for s in modified.scores:
                if s.dimension == DimensionName(payload.apply_target_dimension):
                    s.score = payload.apply_new_score
                    break
            applied_result = self._engine.evaluate(modified).model_dump(mode="json")

        return ok(
            data={
                "baseline_verdict": base_result.verdict.value,
                "baseline_score": base_result.score,
                "proposals": [p.model_dump(mode="json") for p in base_result.what_would_make_go],
                "applied_simulation": applied_result,
            },
            message="What-if proposals computed",
        )
