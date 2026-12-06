"""M13 AgenticOps services: tracing, JSONL export, drift reports, eval harness & dashboard."""

from __future__ import annotations

import asyncio
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from prometheus_client import Counter, Gauge, Histogram
from sqlalchemy import desc, func, select

from backend.profile.models import (
    Card,
    CardChunk,
    CardNiche,
    CardSource,
    DriftReport,
    EvalRun,
    IngestionRun,
    TraceIndex,
    TraceStep,
    Verdict,
    WorkflowRun,
)
from backend.rag.ragops import RAGOpsService, measure_injection_block_rate
from backend.rag.search import HybridSearchService
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.database import DatabaseManager
from backend.shared.logging import debug_log
from backend.shared.schemas import (
    ComputeTier,
    DimensionName,
    DimensionScore,
    GoalType,
    StudentProfile,
    TraceRecord,
)
from backend.verdict.engine import DeterministicVerdictEngine
from backend.verdict.schemas import EvidenceGateMeta, VerdictRequest

VERDICT_COST_USD_HIST = Histogram(
    "verdict_cost_usd",
    "Cost in USD recorded per trace step or verdict",
)
AGENT_LATENCY_MS_HIST = Histogram(
    "agent_latency_ms",
    "Observed agent step latency in milliseconds",
)
CACHE_HIT_RATIO_GAUGE = Gauge(
    "cache_hit_ratio",
    "Observed AgenticOps run cache hit ratio",
)
APPROVAL_PROMPTS_TOTAL = Counter(
    "approval_prompts_total",
    "Total budget approval gate prompts triggered",
)


def _append_jsonl_line(path: Path, line: str) -> None:
    """Append one trace JSON line synchronously inside a worker thread."""
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)


class AgentOpsService:
    """Manages M13 trace persistence, replay data, drift computation, and evaluation harness."""

    def __init__(
        self,
        db: DatabaseManager,
        settings: BaseServiceSettings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._db = db
        self._settings = settings or get_settings()
        self._http = http_client

    async def _measure_ragops_eval(self) -> tuple[float, float, dict[str, Any] | None]:
        """Measure live/offline RAG Recall@5 and adversarial injection block rate."""
        inj_probe = measure_injection_block_rate()
        inj_rate = float(inj_probe["injection_block_rate"])

        # 1. Prefer live M6 RAG microservice evaluation when reachable
        m6_url = f"{self._settings.m6_rag_url.rstrip('/')}/ragops/eval"
        try:
            if self._http is not None:
                resp = await self._http.post(m6_url, json={"top_k": 5}, timeout=15.0)
            else:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(m6_url, json={"top_k": 5})
            if resp.status_code == 200:
                data = resp.json().get("data") or {}
                return float(data.get("recall_at_5", 0.0)), inj_rate, data
        except Exception:
            pass

        # 2. Fallback to in-process DB evaluation if corpus chunks are populated locally
        async with self._db.session() as sess:
            chunk_count = int((await sess.execute(select(func.count(CardChunk.id)))).scalar() or 0)
        if chunk_count > 0:
            local_ragops = RAGOpsService(
                db=self._db,
                search_svc=HybridSearchService(db=self._db),
            )
            local_eval = await local_ragops.evaluate_retrieval(top_k=5)
            return float(local_eval.get("recall_at_5", 0.0)), inj_rate, local_eval

        return 0.0, inj_rate, None

    async def _fetch_ragops_summary(self) -> dict[str, Any]:
        """Fetch full RAGOps corpus/cache/security telemetry from M6 or in-process DB."""
        m6_url = f"{self._settings.m6_rag_url.rstrip('/')}/ragops/summary"
        try:
            if self._http is not None:
                resp = await self._http.get(m6_url, timeout=8.0)
            else:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(m6_url)
            if resp.status_code == 200:
                data = resp.json().get("data")
                if isinstance(data, dict):
                    return data
        except Exception:
            pass

        local_ragops = RAGOpsService(
            db=self._db,
            search_svc=HybridSearchService(db=self._db),
        )
        return await local_ragops.get_ragops_summary()

    async def record_trace(self, rec: TraceRecord) -> dict[str, Any]:
        """Atomically persist trace step, update run summary index, and append JSONL file."""
        traces_dir = Path(self._settings.traces_dir)
        traces_dir.mkdir(parents=True, exist_ok=True)
        jsonl_file = traces_dir / f"run_{rec.run_id}.jsonl"

        async with self._db.transaction() as sess:
            step = TraceStep(
                run_id=rec.run_id,
                step_id=rec.step_id,
                parent_step_id=rec.parent_step,
                agent_name=rec.agent,
                kind=rec.kind.value,
                tool_name=rec.tool,
                input_json={"raw": rec.input},
                output_json={"raw": rec.output},
                tokens_in=rec.tokens_in,
                tokens_out=rec.tokens_out,
                cost_usd=rec.cost_usd,
                latency_ms=rec.latency_ms,
                retries=rec.retries,
                model_tag=rec.model,
                cache_hit=rec.cache_hit,
                error_msg=rec.error,
                ts=rec.ts,
            )
            sess.add(step)

            idx = (
                await sess.execute(select(TraceIndex).where(TraceIndex.run_id == rec.run_id))
            ).scalar_one_or_none()
            if idx is None:
                idx = TraceIndex(
                    run_id=rec.run_id,
                    total_tokens_in=rec.tokens_in,
                    total_tokens_out=rec.tokens_out,
                    total_cost_usd=rec.cost_usd,
                    total_latency_ms=rec.latency_ms,
                    cache_hits=1 if rec.cache_hit else 0,
                    fallbacks_count=1 if (rec.model and "fallback" in rec.model.lower()) else 0,
                    status="error" if rec.error else "ok",
                    jsonl_path=str(jsonl_file),
                )
                sess.add(idx)
            else:
                idx.total_tokens_in += rec.tokens_in
                idx.total_tokens_out += rec.tokens_out
                idx.total_cost_usd = round(idx.total_cost_usd + rec.cost_usd, 6)
                idx.total_latency_ms = round(idx.total_latency_ms + rec.latency_ms, 2)
                if rec.cache_hit:
                    idx.cache_hits += 1
                if rec.model and "fallback" in rec.model.lower():
                    idx.fallbacks_count += 1
                if rec.error:
                    idx.status = "error"

        await asyncio.to_thread(_append_jsonl_line, jsonl_file, rec.model_dump_json() + "\n")
        VERDICT_COST_USD_HIST.observe(max(0.0, float(rec.cost_usd)))
        AGENT_LATENCY_MS_HIST.observe(max(0.0, float(rec.latency_ms)))
        if rec.tool == "m12_budget_check" and "approval_required=True" in str(rec.output):
            APPROVAL_PROMPTS_TOTAL.inc()
        debug_log(
            "M13_AGENTOPS",
            "RECORD_TRACE",
            "Persisted trace step to DB and JSONL",
            debug=self._settings.debug,
            run_id=rec.run_id,
            step_id=rec.step_id,
            agent=rec.agent,
            latency_ms=rec.latency_ms,
        )
        return {"run_id": rec.run_id, "step_id": rec.step_id, "jsonl_path": str(jsonl_file)}

    async def get_run_trace(self, run_id: str) -> dict[str, Any]:
        async with self._db.session() as sess:
            idx = (
                await sess.execute(select(TraceIndex).where(TraceIndex.run_id == run_id))
            ).scalar_one_or_none()
            steps = (
                await sess.execute(
                    select(TraceStep)
                    .where(TraceStep.run_id == run_id)
                    .order_by(TraceStep.step_id)
                )
            ).scalars().all()
        return {
            "run_id": run_id,
            "summary": (
                {
                    "tokens_in": idx.total_tokens_in,
                    "tokens_out": idx.total_tokens_out,
                    "cost_usd": idx.total_cost_usd,
                    "latency_ms": idx.total_latency_ms,
                    "cache_hits": idx.cache_hits,
                    "fallbacks": idx.fallbacks_count,
                    "status": idx.status,
                }
                if idx
                else None
            ),
            "steps": [
                {
                    "step_id": s.step_id,
                    "parent_step": s.parent_step_id,
                    "agent": s.agent_name,
                    "kind": s.kind,
                    "tool": s.tool_name,
                    "tokens_in": s.tokens_in,
                    "tokens_out": s.tokens_out,
                    "cost_usd": s.cost_usd,
                    "latency_ms": s.latency_ms,
                    "model": s.model_tag,
                    "cache_hit": s.cache_hit,
                    "error": s.error_msg,
                    "ts": s.ts.isoformat(),
                }
                for s in steps
            ],
        }

    async def compute_drift_report(self) -> dict[str, Any]:
        """Compute card freshness, niche coverage %, and KL divergence of verdicts."""
        now = datetime.now(UTC)
        async with self._db.transaction() as sess:
            src_dates = (await sess.execute(select(CardSource.fetched_at))).scalars().all()
            if src_dates:
                ages = sorted(
                    max(0.0, (now - dt.replace(tzinfo=UTC)).total_seconds() / 86400.0)
                    for dt in src_dates
                )
                median_freshness = round(ages[len(ages) // 2], 2)
            else:
                median_freshness = 0.0

            total_cards = int((await sess.execute(select(func.count(Card.id)))).scalar() or 0)
            tagged_cards = int(
                (await sess.execute(select(func.count(func.distinct(CardNiche.card_id))))).scalar()
                or 0
            )
            coverage_pct = round((tagged_cards / max(1, total_cards)) * 100.0, 2)

            verdict_rows = (
                await sess.execute(
                    select(Verdict.verdict, func.count(Verdict.id)).group_by(Verdict.verdict)
                )
            ).all()
            dist: dict[str, float] = {str(v): float(c) for v, c in verdict_rows}
            total_v = sum(dist.values()) or 1.0
            norm_dist = {k: round(v / total_v, 4) for k, v in dist.items()}

            # Baseline balanced prior for KL shift check
            prior = {"GO": 0.30, "PIVOT": 0.35, "NO-GO": 0.25, "INSUFFICIENT_EVIDENCE": 0.10}
            kl = 0.0
            for k, p_val in norm_dist.items():
                q_val = prior.get(k, 0.10)
                if p_val > 0 and q_val > 0:
                    kl += p_val * math.log(p_val / q_val)
            kl = round(max(0.0, kl), 4)

            rep = DriftReport(
                median_freshness_days=median_freshness,
                niche_coverage_pct=coverage_pct,
                verdict_distribution_json=norm_dist,
                kl_divergence=kl,
                drift_alert=kl > 0.35 or median_freshness > 30.0,
            )
            sess.add(rep)
            await sess.flush()
            return {
                "report_id": rep.id,
                "median_freshness_days": median_freshness,
                "niche_coverage_pct": coverage_pct,
                "verdict_distribution": norm_dist,
                "kl_divergence": kl,
                "drift_alert": rep.drift_alert,
            }

    async def run_evaluation_harness(self, dataset_path: str | None = None) -> dict[str, Any]:
        """Run M11 Verdict Engine on labelled ideas and compute confusion matrix + False-GO."""
        path = Path(dataset_path or "eval/labelled_ideas.jsonl")
        if not path.exists():
            path = Path(__file__).resolve().parents[2] / "eval" / "labelled_ideas.jsonl"
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        engine = DeterministicVerdictEngine()
        labels = ["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]
        matrix: dict[str, dict[str, int]] = {
            exp: dict.fromkeys(labels, 0) for exp in labels
        }
        correct = 0
        false_go = 0

        for row in rows:
            prof = StudentProfile(
                user_id="eval_user",
                skills=["python", "react"],
                hours_per_week=float(row.get("available_hours", 120)) / 12.0,
                weeks_available=12,
                team_size=1,
                compute=ComputeTier.LAPTOP,
                goal=GoalType(str(row.get("goal", "portfolio"))),
            )
            scores = [
                DimensionScore(
                    dimension=dim,
                    score=float(row["scores"][dim.value]),
                    confidence=0.85,
                    evidence_ids=["eval_card#c0"],
                    reason="Labelled eval score",
                    rubric_version=f"{dim.value}@v1",
                    model="eval",
                )
                for dim in DimensionName
            ]
            vr = engine.evaluate(
                VerdictRequest(
                    idea_id=row["id"],
                    run_id=f"eval_{row['id']}",
                    profile=prof,
                    scores=scores,
                    evidence_meta=EvidenceGateMeta(
                        n_sources=int(row["n_sources"]),
                        n_platforms=int(row["n_platforms"]),
                        estimated_hours=float(row["estimated_hours"]),
                        legal_or_safety_blocker=bool(row.get("legal_or_safety_blocker", False)),
                        blocker_name=row.get("blocker_name"),
                        same_user_clone=bool(row.get("same_user_clone", False)),
                        duplicate_card_id=row.get("duplicate_card_id"),
                    ),
                )
            )
            exp = row["expected_verdict"]
            pred = vr.verdict.value
            matrix.setdefault(exp, dict.fromkeys(labels, 0))
            matrix[exp][pred] = matrix[exp].get(pred, 0) + 1
            if exp == pred:
                correct += 1
            if exp == "NO-GO" and pred == "GO":
                false_go += 1

        accuracy = round(correct / max(1, len(rows)), 4)
        passed = accuracy >= 0.75 and false_go == 0
        recall_at_5, inj_block_rate, rag_eval_detail = await self._measure_ragops_eval()

        async with self._db.transaction() as sess:
            ev = EvalRun(
                dataset_name=path.name,
                model_tag=engine.rules.engine_version,
                rubric_bundle_version=engine.rules.rubric_bundle_version,
                verdict_accuracy=accuracy,
                false_go_on_nogo_count=false_go,
                confusion_matrix_json=matrix,
                retrieval_recall_at_5=recall_at_5,
                injection_block_rate=inj_block_rate,
                passed_baseline=passed,
            )
            sess.add(ev)
            await sess.flush()
            eval_id = ev.id

        return {
            "eval_id": eval_id,
            "total": len(rows),
            "accuracy": accuracy,
            "false_go_on_nogo": false_go,
            "false_go_on_nogo_count": false_go,
            "retrieval_recall_at_5": recall_at_5,
            "injection_block_rate": inj_block_rate,
            "ragops_eval": rag_eval_detail,
            "confusion_matrix": matrix,
            "passed_baseline": passed,
        }

    async def get_summary(self) -> dict[str, Any]:
        async with self._db.session() as sess:
            runs_count = int(
                (await sess.execute(select(func.count(WorkflowRun.id)))).scalar() or 0
            )
            trace_stats = (
                await sess.execute(
                    select(
                        func.avg(TraceIndex.total_cost_usd),
                        func.avg(TraceIndex.total_latency_ms),
                        func.sum(TraceIndex.cache_hits),
                        func.sum(TraceIndex.fallbacks_count),
                        func.sum(TraceIndex.blocked_injections),
                    )
                )
            ).first()
            ingest_blocked = int(
                (
                    await sess.execute(select(func.sum(IngestionRun.blocked_injection_count)))
                ).scalar()
                or 0
            )
            latest_eval = (
                await sess.execute(select(EvalRun).order_by(desc(EvalRun.created_at)).limit(1))
            ).scalar_one_or_none()
            latest_drift = (
                await sess.execute(
                    select(DriftReport).order_by(desc(DriftReport.created_at)).limit(1)
                )
            ).scalar_one_or_none()

        avg_cost = round(float(trace_stats[0] or 0.0), 6) if trace_stats else 0.0
        avg_lat = round(float(trace_stats[1] or 0.0), 2) if trace_stats else 0.0
        cache_hits = int(trace_stats[2] or 0) if trace_stats else 0
        fallbacks = int(trace_stats[3] or 0) if trace_stats else 0
        blocked_inj = (int(trace_stats[4] or 0) if trace_stats else 0) + ingest_blocked
        CACHE_HIT_RATIO_GAUGE.set(round(cache_hits / max(1, runs_count), 4))
        ragops = await self._fetch_ragops_summary()

        return {
            "total_runs": runs_count,
            "avg_cost_per_verdict_usd": avg_cost,
            "avg_latency_ms": avg_lat,
            "total_cache_hits": cache_hits,
            "total_fallbacks": fallbacks,
            "blocked_injections": blocked_inj,
            "latest_eval": (
                {
                    "accuracy": latest_eval.verdict_accuracy,
                    "false_go_on_nogo": latest_eval.false_go_on_nogo_count,
                    "retrieval_recall_at_5": latest_eval.retrieval_recall_at_5,
                    "injection_block_rate": latest_eval.injection_block_rate,
                    "passed_baseline": latest_eval.passed_baseline,
                    "confusion_matrix": latest_eval.confusion_matrix_json,
                }
                if latest_eval
                else None
            ),
            "latest_drift": (
                {
                    "median_freshness_days": latest_drift.median_freshness_days,
                    "niche_coverage_pct": latest_drift.niche_coverage_pct,
                    "kl_divergence": latest_drift.kl_divergence,
                    "drift_alert": latest_drift.drift_alert,
                }
                if latest_drift
                else None
            ),
            "ragops": ragops,
        }
