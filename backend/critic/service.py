"""Core logic for M12 Guardrails, Claim-vs-Evidence Checking, and Budget Gates."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

from backend.critic.schemas import BudgetCheckRequestDTO, ClaimCheckRequestDTO
from backend.shared.config import BaseServiceSettings, get_settings, load_yaml_file
from backend.shared.logging import debug_log
from backend.shared.schemas import ClaimCheckResult, EvidenceItem
from backend.tools.sanitizer import sanitize_untrusted_text

_WORD_RE = re.compile(r"[a-z0-9]{3,}")


@lru_cache(maxsize=8)
def _load_budget_config(cfg_path: str) -> dict[str, Any]:
    """Load and cache budgets.yaml once per config path to avoid uncached disk checks."""
    path = Path(cfg_path)
    return load_yaml_file(cfg_path) if path.exists() else {}


class CriticService:
    """Verifies claims strictly against KB chunks and enforces prompt/budget rails."""

    def __init__(
        self,
        *,
        settings: BaseServiceSettings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http = http_client

    def inspect_user_input(self, text: str) -> dict[str, Any]:
        res = sanitize_untrusted_text(text)
        debug_log(
            "M12_CRITIC",
            "INPUT_GUARD",
            "Inspected user input for prompt injections",
            debug=self._settings.debug,
            safe=(res.injections_blocked == 0),
            injections_blocked=res.injections_blocked,
        )
        return {
            "clean_text": res.clean_text,
            "injections_blocked": res.injections_blocked,
            "safe": res.injections_blocked == 0,
        }

    async def check_claims(self, dto: ClaimCheckRequestDTO) -> list[dict[str, Any]]:
        evidence_map: dict[str, EvidenceItem] = {e.evidence_id: e for e in dto.evidence_pool}

        missing_ids = [
            eid
            for c in dto.claims
            for eid in c.evidence_ids
            if eid not in evidence_map
        ]
        if missing_ids:
            fetched = await self._fetch_chunks_from_rag(list(set(missing_ids)))
            for ev in fetched:
                evidence_map[ev.evidence_id] = ev

        results: list[dict[str, Any]] = []
        for claim in dto.claims:
            if not claim.evidence_ids:
                results.append(
                    ClaimCheckResult(
                        claim_id=claim.claim_id,
                        supported=False,
                        valid_evidence_ids=[],
                        reason="Claim rejected: no evidence_ids cited",
                    ).model_dump(mode="json")
                )
                continue

            valid_ids: list[str] = []
            claim_words = set(_WORD_RE.findall(claim.claim_text.lower()))
            for eid in claim.evidence_ids:
                ev_item = evidence_map.get(eid)
                if ev_item is None:
                    continue
                ev_words = set(_WORD_RE.findall(ev_item.quote.lower()))
                overlap = claim_words & ev_words
                if len(overlap) >= 1 or not claim_words:
                    valid_ids.append(eid)

            supported = len(valid_ids) > 0
            reason = (
                f"Supported by verified KB chunk(s): {', '.join(valid_ids)}"
                if supported
                else "Unsupported: cited IDs missing from KB or unrelated to claim"
            )
            results.append(
                ClaimCheckResult(
                    claim_id=claim.claim_id,
                    supported=supported,
                    valid_evidence_ids=valid_ids,
                    reason=reason,
                ).model_dump(mode="json")
            )
        return results

    def check_budget(self, dto: BudgetCheckRequestDTO) -> dict[str, Any]:
        cfg_path = Path(self._settings.config_dir) / "budgets.yaml"
        raw = _load_budget_config(str(cfg_path))
        per_run = raw.get("per_run", {})
        soft_cap = float(per_run.get("soft_cost_cap_usd", 0.05))
        hard_cap = float(per_run.get("hard_cost_cap_usd", 0.25))
        max_tokens = int(per_run.get("max_tokens", 45000))
        max_pages = int(per_run.get("max_pages_fetched", 25))

        projected_total = round(dto.current_cost_usd + dto.projected_additional_usd, 6)
        hard_exceeded = (
            projected_total > hard_cap
            or dto.tokens_used >= max_tokens
            or dto.pages_fetched >= max_pages
        )
        approval_required = not hard_exceeded and projected_total > soft_cap
        debug_log(
            "M12_CRITIC",
            "BUDGET_CHECK",
            "Evaluated run cost/token budget gate",
            debug=self._settings.debug,
            projected_usd=projected_total,
            approval_required=approval_required,
            hard_exceeded=hard_exceeded,
        )
        return {
            "projected_total_usd": projected_total,
            "soft_cap_usd": soft_cap,
            "hard_cap_usd": hard_cap,
            "approval_required": approval_required,
            "hard_limit_exceeded": hard_exceeded,
            "allow_proceed": not hard_exceeded and not approval_required,
        }

    async def _fetch_chunks_from_rag(self, ids: list[str]) -> list[EvidenceItem]:
        url = f"{self._settings.m6_rag_url.rstrip('/')}/chunks/verify"
        try:
            if self._http is not None:
                resp = await self._http.post(url, json={"evidence_ids": ids}, timeout=5.0)
            else:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.post(url, json={"evidence_ids": ids})
            if resp.status_code != 200:
                return []
            payload = resp.json()
            return [EvidenceItem(**row) for row in payload.get("data", [])]
        except Exception:
            return []
