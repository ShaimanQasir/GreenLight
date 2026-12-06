"""Niche trend slope analytics, gap discovery, and quantitative evidence features."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import delete, select

from backend.analyst.schemas import ComputeFeaturesRequestDTO
from backend.profile.models import (
    Card,
    CardChunk,
    CardNiche,
    CardSource,
    Niche,
    NicheGap,
    NicheGapEvidence,
    NicheStat,
)
from backend.shared.database import DatabaseManager
from backend.shared.logging import debug_log

_COMPLAINT_WORDS = ("slow", "pain", "broken", "manual", "hard", "expensive", "missing", "bug")


def compute_linear_slope(values: list[float]) -> float:
    """Compute least-squares slope over ordered monthly series."""
    n = len(values)
    if n < 2:
        return round(0.15 if n == 1 and values[0] > 0 else 0.0, 4)
    x_mean = (n - 1) / 2.0
    y_mean = sum(values) / n
    num = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(values))
    den = sum((i - x_mean) ** 2 for i in range(n))
    if den == 0:
        return 0.0
    return round(num / den / max(1.0, y_mean), 4)


class AnalystService:
    """Computes monthly niche time series, trend classification, gaps, and M9 features."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def refresh_niches_and_gaps(self) -> dict[str, Any]:
        """Aggregate KB cards into monthly niche_stats, trend slopes, and gaps atomically."""
        async with self._db.transaction() as sess:
            niches = (await sess.execute(select(Niche))).scalars().all()
            updated = 0
            gaps_created = 0

            for niche in niches:
                rows = (
                    await sess.execute(
                        select(Card, CardSource, CardChunk)
                        .join(CardNiche, CardNiche.card_id == Card.id)
                        .outerjoin(CardSource, CardSource.card_id == Card.id)
                        .outerjoin(CardChunk, CardChunk.card_id == Card.id)
                        .where(CardNiche.niche_id == niche.id)
                    )
                ).all()

                card_ids: set[str] = set()
                monthly: dict[date, dict[str, int]] = defaultdict(
                    lambda: {"launches": 0, "mentions": 0, "complaints": 0}
                )
                complaint_chunks: list[tuple[str, str]] = []

                for card, src, chunk in rows:
                    card_ids.add(card.id)
                    pub_dt = src.published_at if src and src.published_at else card.created_at
                    month_key = date(pub_dt.year, pub_dt.month, 1)
                    monthly[month_key]["mentions"] += 1
                    if card.stage == "launched":
                        monthly[month_key]["launches"] += 1
                    txt_low = (chunk.chunk_text if chunk else card.summary).lower()
                    if any(w in txt_low for w in _COMPLAINT_WORDS):
                        monthly[month_key]["complaints"] += 1
                        if chunk is not None:
                            complaint_chunks.append((chunk.id, chunk.chunk_text))

                await sess.execute(delete(NicheStat).where(NicheStat.niche_id == niche.id))
                ordered_months = sorted(monthly.keys())
                series: list[float] = []
                for m in ordered_months:
                    counts = monthly[m]
                    momentum = float(counts["mentions"] + counts["complaints"] * 1.5)
                    series.append(momentum)
                    sess.add(
                        NicheStat(
                            niche_id=niche.id,
                            month=m,
                            launches=counts["launches"],
                            mentions=counts["mentions"],
                            complaint_count=counts["complaints"],
                            momentum_score=momentum,
                        )
                    )

                slope = compute_linear_slope(series)
                niche.size = len(card_ids)
                niche.trend_slope = slope
                if slope >= 0.08:
                    niche.lifecycle_stage = "rising"
                elif niche.size >= 40 and slope <= 0.0:
                    niche.lifecycle_stage = "saturated"
                else:
                    niche.lifecycle_stage = "flat"
                niche.updated_at = datetime.now(UTC)
                updated += 1

                # Refresh primary gap for niche
                await sess.execute(delete(NicheGap).where(NicheGap.niche_id == niche.id))
                if complaint_chunks:
                    gap = NicheGap(
                        niche_id=niche.id,
                        title=f"Workflow bottleneck in {niche.name}",
                        problem_summary=complaint_chunks[0][1][:240],
                        missing_feature_summary=f"Automated lightweight tooling for {niche.name}",
                        severity_score=round(min(1.0, len(complaint_chunks) / 10.0), 2),
                    )
                    sess.add(gap)
                    await sess.flush()
                    seen_cids: set[str] = set()
                    for cid, _txt in complaint_chunks[:3]:
                        if cid not in seen_cids:
                            seen_cids.add(cid)
                            sess.add(NicheGapEvidence(gap_id=gap.id, chunk_id=cid))
                    gaps_created += 1

        return {"niches_updated": updated, "gaps_created": gaps_created}

    async def list_niches(self) -> list[dict[str, Any]]:
        async with self._db.session() as sess:
            res = await sess.execute(select(Niche).order_by(Niche.trend_slope.desc()))
            niches = res.scalars().all()
            niche_ids = [n.id for n in niches]
            stats_by_niche: dict[str, list[NicheStat]] = defaultdict(list)
            gaps_by_niche: dict[str, list[NicheGap]] = defaultdict(list)

            if niche_ids:
                all_stats = (
                    await sess.execute(
                        select(NicheStat)
                        .where(NicheStat.niche_id.in_(niche_ids))
                        .order_by(NicheStat.month)
                    )
                ).scalars().all()
                for stat in all_stats:
                    stats_by_niche[stat.niche_id].append(stat)

                all_gaps = (
                    await sess.execute(select(NicheGap).where(NicheGap.niche_id.in_(niche_ids)))
                ).scalars().all()
                for gap in all_gaps:
                    gaps_by_niche[gap.niche_id].append(gap)

            out: list[dict[str, Any]] = []
            for n in niches:
                stats = stats_by_niche[n.id]
                gaps = gaps_by_niche[n.id]
                out.append(
                    {
                        "id": n.id,
                        "slug": n.slug,
                        "name": n.name,
                        "size": n.size,
                        "trend_slope": n.trend_slope,
                        "lifecycle_stage": n.lifecycle_stage,
                        "monthly_series": [
                            {
                                "month": s.month.isoformat(),
                                "launches": s.launches,
                                "mentions": s.mentions,
                                "complaints": s.complaint_count,
                            }
                            for s in stats
                        ],
                        "gaps": [
                            {
                                "gap_id": g.id,
                                "title": g.title,
                                "problem_summary": g.problem_summary,
                                "severity": g.severity_score,
                            }
                            for g in gaps
                        ],
                    }
                )
            debug_log(
                "M7_ANALYST",
                "LIST_NICHES",
                "Loaded niches cleanly in 3 bulk queries",
                niches=len(out),
            )
            return out

    async def compute_features(self, dto: ComputeFeaturesRequestDTO) -> dict[str, Any]:
        """Compute quantitative evidence features feeding M9 scorers & M11 gates."""
        unique_cards = {e.card_id for e in dto.evidence}
        unique_platforms = {e.source for e in dto.evidence if e.source and e.source != "unknown"}
        complaint_hits = sum(
            1 for e in dto.evidence if any(w in e.quote.lower() for w in _COMPLAINT_WORDS)
        )

        # Check niche trend growth if available
        trend_growth = 0.0
        async with self._db.session() as sess:
            if dto.niche_slug:
                n = (
                    await sess.execute(select(Niche).where(Niche.slug == dto.niche_slug))
                ).scalar_one_or_none()
                if n is not None:
                    trend_growth = n.trend_slope
            elif unique_cards:
                rows = (
                    await sess.execute(
                        select(Niche.trend_slope)
                        .join(CardNiche, CardNiche.niche_id == Niche.id)
                        .where(CardNiche.card_id.in_(list(unique_cards)))
                    )
                ).scalars().all()
                if rows:
                    trend_growth = round(sum(rows) / len(rows), 4)

        # Heuristic same-user clone check from exact name overlap
        idea_tokens = {w for w in dto.idea_text.lower().split() if len(w) > 3}
        clone_candidate = None
        for ev in dto.evidence:
            q_tokens = set(ev.quote.lower().split())
            if len(idea_tokens & q_tokens) >= max(4, int(len(idea_tokens) * 0.7)):
                clone_candidate = ev.card_id
                break

        return {
            "n_sources": len(unique_cards) if unique_cards else len(dto.evidence),
            "n_platforms": len(unique_platforms),
            "complaint_count": complaint_hits,
            "competitor_count": len(unique_cards),
            "trend_growth": trend_growth,
            "same_user_clone_candidate": clone_candidate,
        }
