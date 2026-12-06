"""Bounded 3-round Ideator + Gap Analyst + Skeptic debate and Claim Challenge service."""

from __future__ import annotations

import json
from typing import Any

import httpx

from backend.ideation.schemas import ChallengeObjectionRequestDTO, IdeateDebateRequestDTO
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.llm_client import HostedLLMClient
from backend.shared.logging import debug_log
from backend.shared.schemas import ClaimCheckItem, EvidenceItem, resolve_target_audience


class IdeationService:
    """Runs bounded multi-agent debate and single-claim Skeptic challenges."""

    def __init__(
        self,
        *,
        settings: BaseServiceSettings | None = None,
        llm_client: HostedLLMClient | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http = http_client
        self._llm = llm_client or HostedLLMClient(self._settings, http_client=http_client)

    async def run_debate(self, dto: IdeateDebateRequestDTO) -> dict[str, Any]:
        avail_hours = (
            dto.profile.hours_per_week * dto.profile.weeks_available * dto.profile.team_size
        )
        ev_by_id = {e.evidence_id: e for e in dto.evidence_pool}

        # Step 1: Ideator proposes grounded candidates from M7 gaps & KB evidence
        candidates = await self._ideator_propose(dto, avail_hours)
        debate_log: list[dict[str, Any]] = []
        dropped: list[dict[str, Any]] = []
        tokens_total = 0
        cost_total = 0.0

        # Step 2: Bounded debate loop (Gap Analyst -> Skeptic -> M12 Critic) <= 3 rounds
        survivors = list(candidates)
        for rnd in range(1, dto.max_rounds + 1):
            next_survivors: list[dict[str, Any]] = []
            for cand in survivors:
                # Gap Analyst enriches with missing feature from evidence
                cand_ev = [
                    ev_by_id[eid] for eid in cand.get("evidence_ids", []) if eid in ev_by_id
                ]
                if not cand_ev and dto.evidence_pool:
                    cand_ev = dto.evidence_pool[:2]
                    cand["evidence_ids"] = [e.evidence_id for e in cand_ev]

                if cand_ev:
                    cand["gap_complaint"] = cand_ev[0].quote[:160]

                # Skeptic checks fatal feasibility or duplicate blocker with evidence
                fatal_claim = self._skeptic_check(cand, cand_ev, avail_hours)
                if fatal_claim is not None:
                    verified = await self._verify_with_critic([fatal_claim], dto.evidence_pool)
                    if verified and verified[0]["supported"]:
                        dropped.append(
                            {
                                "round": rnd,
                                "title": cand["title"],
                                "reason": verified[0]["reason"],
                                "evidence_ids": verified[0]["valid_evidence_ids"],
                            }
                        )
                        debate_log.append(
                            {
                                "round": rnd,
                                "agent": "skeptic+critic",
                                "idea": cand["title"],
                                "action": "dropped",
                                "detail": verified[0]["reason"],
                            }
                        )
                        continue

                debate_log.append(
                    {
                        "round": rnd,
                        "agent": "gap_analyst+critic",
                        "idea": cand["title"],
                        "action": "survived",
                        "detail": f"Cited {len(cand.get('evidence_ids', []))} KB chunk(s)",
                    }
                )
                next_survivors.append(cand)

            survivors = next_survivors
            if len(survivors) <= dto.max_candidates and rnd >= 1:
                break

        return {
            "survivors": survivors[: dto.max_candidates],
            "dropped": dropped,
            "debate_log": debate_log,
            "rounds_executed": min(dto.max_rounds, max(1, len(debate_log))),
            "tokens_used": tokens_total,
            "cost_usd": cost_total,
        }

    async def evaluate_challenge(self, dto: ChallengeObjectionRequestDTO) -> dict[str, Any]:
        """U8: Skeptic proposes counter-claim; M12 Critic accepts ONLY if KB evidence agrees."""
        ev_pool = dto.evidence_pool
        if not ev_pool:
            return {
                "claim_id": dto.claim_id,
                "critic_decision": "defended",
                "score_delta": 0.0,
                "confidence_delta": 0.0,
                "skeptic_argument": "No counter-evidence found in Knowledge Base.",
                "critic_rationale": "Unsupported objection discarded; original claim stands.",
                "evidence_ids": [],
            }

        # Pick strongest matching counter chunk sharing keywords with claim/hint
        hint_words = set((dto.counter_hint + " " + dto.claim_text).lower().split())
        best_ev = max(
            ev_pool,
            key=lambda e: len(hint_words & set(e.quote.lower().split())),
        )
        skeptic_arg = (
            f"Counter-evidence in {best_ev.source} ({best_ev.evidence_id}): {best_ev.quote[:160]}"
        )
        check = ClaimCheckItem(
            claim_id=dto.claim_id,
            dimension=dto.dimension,
            claim_text=f"{dto.counter_hint} {best_ev.quote[:120]}".strip(),
            evidence_ids=[best_ev.evidence_id],
        )
        verified = await self._verify_with_critic([check], ev_pool)
        is_supported = bool(verified and verified[0]["supported"])

        if is_supported and dto.counter_hint.strip():
            return {
                "claim_id": dto.claim_id,
                "critic_decision": "penalized",
                "score_delta": -0.5,
                "confidence_delta": -0.1,
                "skeptic_argument": skeptic_arg,
                "critic_rationale": verified[0]["reason"],
                "evidence_ids": verified[0]["valid_evidence_ids"],
            }

        return {
            "claim_id": dto.claim_id,
            "critic_decision": "defended",
            "score_delta": 0.0,
            "confidence_delta": 0.0,
            "skeptic_argument": skeptic_arg,
            "critic_rationale": "Critic verified original claim remains intact against KB.",
            "evidence_ids": [best_ev.evidence_id],
        }

    async def _ideator_propose(
        self,
        dto: IdeateDebateRequestDTO,
        avail_hours: float,
    ) -> list[dict[str, Any]]:
        ev_ids = [e.evidence_id for e in dto.evidence_pool[:3]]
        wish = dto.niche_wish.strip() or (
            dto.profile.interests[0] if dto.profile.interests else "devtools"
        )
        audience = resolve_target_audience(dto.profile.goal)
        mock_candidates = [
            {
                "title": f"Focused {wish.title()} Workflow Assistant",
                "pitch_text": (
                    f"Lightweight {', '.join(dto.profile.skills[:2] or ['Python'])} tool "
                    f"automating top bottlenecks in {wish} within {int(avail_hours * 0.7)}h."
                ),
                "target_user": f"{audience} in {wish}",
                "estimated_hours": round(avail_hours * 0.7, 1),
                "evidence_ids": ev_ids[:2],
                "is_duplicate_clone": False,
            },
            {
                "title": f"{wish.title()} Gap-First CLI & Dashboard",
                "pitch_text": (
                    f"Addresses recurring reliability complaints in {wish} with reproducible "
                    "metrics and local-first execution."
                ),
                "target_user": f"{wish} practitioners ({audience})",
                "estimated_hours": round(avail_hours * 0.8, 1),
                "evidence_ids": ev_ids[-2:] if ev_ids else [],
                "is_duplicate_clone": False,
            },
            {
                "title": "Generic Enterprise Wrapper Clone",
                "pitch_text": "Exact clone of bloated enterprise platform requiring 500h.",
                "target_user": "Enterprise IT",
                "estimated_hours": round(max(avail_hours * 2.5, 400.0), 1),
                "evidence_ids": ev_ids[:1],
                "is_duplicate_clone": True,
            },
        ]

        if not self._settings.llm_mock_mode and (
            self._settings.gemini_api_key or self._settings.grok_api_key
        ):
            try:
                sys_p = (
                    f"Propose 3 software ideas tailored for {audience} ({dto.profile.goal.value}) "
                    "as JSON key 'candidates' list with title, pitch_text, target_user, "
                    "estimated_hours, evidence_ids."
                )
                usr_p = (
                    f"PROFILE: {dto.profile.model_dump_json()} WISH: {wish} "
                    f"EVIDENCE: {[(e.evidence_id, e.quote[:80]) for e in dto.evidence_pool[:5]]}"
                )
                llm_res = await self._llm.generate(
                    system_prompt=sys_p,
                    user_prompt=usr_p,
                    mock_payload={"candidates": mock_candidates},
                )
                parsed = json.loads(llm_res.text)
                if isinstance(parsed.get("candidates"), list) and parsed["candidates"]:
                    debug_log(
                        "M8_IDEATION",
                        "PROPOSE",
                        "Generated ideation candidates via hosted LLM",
                        debug=self._settings.debug,
                        count=len(parsed["candidates"]),
                        goal=dto.profile.goal.value,
                    )
                    return parsed["candidates"]
            except Exception as exc:
                debug_log(
                    "M8_IDEATION",
                    "PROPOSE_FALLBACK",
                    "Hosted LLM ideation failed; using grounded template",
                    debug=self._settings.debug,
                    error=str(exc),
                )
        debug_log(
            "M8_IDEATION",
            "PROPOSE",
            "Generated grounded ideation candidates",
            debug=self._settings.debug,
            count=len(mock_candidates),
            audience=audience,
        )
        return mock_candidates

    @staticmethod
    def _skeptic_check(
        cand: dict[str, Any],
        cand_ev: list[EvidenceItem],
        avail_hours: float,
    ) -> ClaimCheckItem | None:
        est = float(cand.get("estimated_hours", avail_hours * 0.8))
        if (cand.get("is_duplicate_clone") or est > avail_hours) and cand_ev:
            return ClaimCheckItem(
                claim_id=f"skeptic_{cand['title'][:12]}",
                claim_text=f"{cand_ev[0].quote[:80]} infeasible {est}h exceeds {avail_hours}h",
                evidence_ids=[cand_ev[0].evidence_id],
            )
        return None

    async def _verify_with_critic(
        self,
        claims: list[ClaimCheckItem],
        evidence_pool: list[EvidenceItem],
    ) -> list[dict[str, Any]]:
        url = f"{self._settings.m12_critic_url.rstrip('/')}/check"
        body = {
            "claims": [c.model_dump(mode="json") for c in claims],
            "evidence_pool": [e.model_dump(mode="json") for e in evidence_pool],
        }
        try:
            if self._http is not None:
                resp = await self._http.post(url, json=body, timeout=10.0)
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(url, json=body)
            if resp.status_code == 200:
                return resp.json().get("data", [])
        except httpx.HTTPError:
            pass
        return [
            {
                "claim_id": c.claim_id,
                "supported": bool(c.evidence_ids),
                "valid_evidence_ids": c.evidence_ids,
                "reason": "Fallback local check",
            }
            for c in claims
        ]
