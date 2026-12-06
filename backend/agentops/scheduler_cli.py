"""Automated periodic maintenance runner for live ingestion, trend refresh, drift & evals."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from typing import Any

import httpx

from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.logging import debug_log

_DEFAULT_SOURCES = ["hn", "github", "reddit", "yc", "producthunt"]


async def _wait_for_services(
    client: httpx.AsyncClient,
    urls: list[str],
    *,
    debug: bool,
    max_attempts: int = 30,
) -> None:
    """Block until dependent microservices respond 200 on /health."""
    pending = set(urls)
    for attempt in range(1, max_attempts + 1):
        for url in list(pending):
            try:
                resp = await client.get(f"{url.rstrip('/')}/health", timeout=5.0)
                if resp.status_code == 200:
                    pending.discard(url)
            except httpx.HTTPError:
                pass
        if not pending:
            return
        if attempt == 1 or attempt % 5 == 0:
            debug_log(
                "SCHEDULER",
                "WAIT_DEPS",
                "Waiting for scheduler dependencies",
                debug=debug,
                pending_count=len(pending),
                attempt=attempt,
            )
        await asyncio.sleep(2.0)


async def run_maintenance_cycle(
    *,
    settings: BaseServiceSettings | None = None,
    http_client: httpx.AsyncClient | None = None,
    limit_per_source: int = 25,
) -> dict[str, Any]:
    """Execute one full maintenance pipeline: live scout -> ingest -> refresh -> drift -> eval."""
    cfg = settings or get_settings()
    dbg = cfg.debug
    owned = http_client is None
    client = http_client or httpx.AsyncClient(timeout=60.0)
    summary: dict[str, Any] = {
        "scout": {"fetched": 0, "errors": {}},
        "ingest": {"added_cards": 0, "indexed_chunks": 0},
        "analyst_refresh": None,
        "drift": None,
        "eval": None,
    }

    try:
        # 1. Live multi-source scout fetch via M4 (HN, GitHub, Reddit, YC, Product Hunt)
        items: list[dict[str, Any]] = []
        try:
            scout_resp = await client.post(
                f"{cfg.m4_scouts_url.rstrip('/')}/scout",
                json={
                    "query": "",
                    "sources": _DEFAULT_SOURCES,
                    "limit_per_source": limit_per_source,
                },
            )
            scout_resp.raise_for_status()
            s_data = scout_resp.json()["data"]
            items = s_data.get("items", [])
            summary["scout"] = {
                "fetched": len(items),
                "counts": s_data.get("counts", {}),
                "errors": s_data.get("errors", {}),
            }
            debug_log(
                "SCHEDULER",
                "LIVE_SCOUT",
                "Completed scheduled multi-source live scout",
                debug=dbg,
                fetched=len(items),
                errors=len(s_data.get("errors", {})),
            )
        except Exception as exc:
            summary["scout"] = {"fetched": 0, "errors": {"scout": str(exc)}}
            debug_log(
                "SCHEDULER",
                "SCOUT_ERR",
                "Live scout failed cleanly; continuing cycle",
                debug=dbg,
                error=str(exc),
            )

        # 2. Ingest live items into M6 RAG KB
        if items:
            try:
                ing_resp = await client.post(
                    f"{cfg.m6_rag_url.rstrip('/')}/ingest",
                    json={"source_platform": "live_cron", "items": items},
                )
                ing_resp.raise_for_status()
                ing_data = ing_resp.json()["data"]
                summary["ingest"] = ing_data
                debug_log(
                    "SCHEDULER",
                    "LIVE_INGEST",
                    "Ingested live cards into M6 KB",
                    debug=dbg,
                    added=ing_data.get("added_cards", 0),
                    deduped=ing_data.get("deduped", 0),
                    chunks=ing_data.get("indexed_chunks", 0),
                )
            except Exception as exc:
                summary["ingest"] = {"error": str(exc)}
                debug_log(
                    "SCHEDULER", "INGEST_ERR", "Live ingest step failed", debug=dbg, error=str(exc)
                )

        # 3. Evaluate RAGOps retrieval quality (Recall@5 / MRR@5 / latency) against fresh KB
        try:
            ragops_resp = await client.post(
                f"{cfg.m6_rag_url.rstrip('/')}/ragops/eval", json={"top_k": 5}
            )
            ragops_resp.raise_for_status()
            summary["ragops_eval"] = ragops_resp.json()["data"]
            debug_log(
                "SCHEDULER",
                "RAGOPS_EVAL",
                "Evaluated live RAG retrieval quality",
                debug=dbg,
                recall_at_5=summary["ragops_eval"].get("recall_at_5"),
                mrr_at_5=summary["ragops_eval"].get("mrr_at_5"),
                passed_gate=summary["ragops_eval"].get("passed_gate"),
            )
        except Exception as exc:
            summary["ragops_eval"] = {"error": str(exc)}
            debug_log(
                "SCHEDULER", "RAGOPS_ERR", "RAGOps eval step failed", debug=dbg, error=str(exc)
            )

        # 4. Refresh M7 Niche trends & pain gaps
        try:
            ref_resp = await client.post(f"{cfg.m7_analyst_url.rstrip('/')}/refresh")
            ref_resp.raise_for_status()
            summary["analyst_refresh"] = ref_resp.json()["data"]
            debug_log(
                "SCHEDULER",
                "ANALYST_REFRESH",
                "Refreshed niche trends and gaps",
                debug=dbg,
                niches=summary["analyst_refresh"].get("niches_updated"),
                gaps=summary["analyst_refresh"].get("gaps_created"),
            )
        except Exception as exc:
            summary["analyst_refresh"] = {"error": str(exc)}
            debug_log(
                "SCHEDULER", "ANALYST_ERR", "Analyst refresh failed", debug=dbg, error=str(exc)
            )

        # 5. Compute monthly/latest drift snapshot via M13 AgenticOps
        try:
            drift_resp = await client.post(f"{cfg.m13_agentops_url.rstrip('/')}/drift/compute")
            drift_resp.raise_for_status()
            summary["drift"] = drift_resp.json()["data"]
            debug_log(
                "SCHEDULER",
                "DRIFT_COMPUTE",
                "Computed AgenticOps drift snapshot",
                debug=dbg,
                median_freshness_days=summary["drift"].get("median_freshness_days"),
                drift_alert=summary["drift"].get("drift_alert"),
            )
        except Exception as exc:
            summary["drift"] = {"error": str(exc)}
            debug_log(
                "SCHEDULER", "DRIFT_ERR", "Drift computation failed", debug=dbg, error=str(exc)
            )

        # 6. Run regression evaluation suite via M13 AgenticOps
        try:
            eval_resp = await client.post(f"{cfg.m13_agentops_url.rstrip('/')}/eval/run")
            eval_resp.raise_for_status()
            summary["eval"] = eval_resp.json()["data"]
            debug_log(
                "SCHEDULER",
                "EVAL_RUN",
                "Completed AgenticOps benchmark suite",
                debug=dbg,
                accuracy=summary["eval"].get("accuracy"),
                passed_baseline=summary["eval"].get("passed_baseline"),
            )
        except Exception as exc:
            summary["eval"] = {"error": str(exc)}
            debug_log(
                "SCHEDULER", "EVAL_ERR", "Eval harness step failed", debug=dbg, error=str(exc)
            )

        return summary
    finally:
        if owned:
            await client.aclose()


async def _run_loop(once: bool, interval_seconds: int, limit_per_source: int) -> None:
    cfg = get_settings()
    async with httpx.AsyncClient(timeout=60.0) as client:
        await _wait_for_services(
            client,
            [cfg.m4_scouts_url, cfg.m6_rag_url, cfg.m7_analyst_url, cfg.m13_agentops_url],
            debug=cfg.debug,
        )
        while True:
            result = await run_maintenance_cycle(
                settings=cfg,
                http_client=client,
                limit_per_source=limit_per_source,
            )
            print(json.dumps(result), flush=True)
            if once:
                return
            await asyncio.sleep(interval_seconds)


def main() -> None:
    default_interval = int(os.getenv("SCHEDULER_INTERVAL_SECONDS", "21600"))
    parser = argparse.ArgumentParser(description="Greenlight Live Ingestion & Ops Scheduler")
    parser.add_argument("--once", action="store_true", help="Run one maintenance cycle and exit")
    parser.add_argument("--interval-seconds", type=int, default=default_interval)
    parser.add_argument("--limit-per-source", type=int, default=25)
    args = parser.parse_args()
    asyncio.run(_run_loop(args.once, max(60, args.interval_seconds), args.limit_per_source))


if __name__ == "__main__":
    main()
