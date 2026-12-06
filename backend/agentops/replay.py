"""Deterministic M13 Replay CLI replaying recorded tool/model steps & fixtures offline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from backend.verdict.engine import DeterministicVerdictEngine
from backend.verdict.schemas import VerdictRequest


def replay_run_jsonl(jsonl_path: Path) -> dict[str, Any]:
    """Load recorded trace JSONL and replay M11/workflow decisions without network calls."""
    if not jsonl_path.exists():
        raise FileNotFoundError(f"Trace file not found: {jsonl_path}")

    steps = [
        json.loads(line)
        for line in jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    total_cost = round(sum(float(s.get("cost_usd", 0.0)) for s in steps), 6)
    total_tokens = sum(int(s.get("tokens_in", 0)) + int(s.get("tokens_out", 0)) for s in steps)
    tools_used = [s["tool"] for s in steps if s.get("tool")]
    errors = [s["error"] for s in steps if s.get("error")]

    # Re-execute any recorded deterministic M11 payload present inside the trace
    replayed_verdicts: list[dict[str, Any]] = []
    engine = DeterministicVerdictEngine()
    for step in steps:
        raw_in = step.get("input")
        if step.get("tool") == "m11_verdict" and isinstance(raw_in, str) and raw_in.startswith("{"):
            try:
                req = VerdictRequest.model_validate_json(raw_in)
                vr = engine.evaluate(req)
                replayed_verdicts.append(
                    {
                        "step_id": step.get("step_id"),
                        "verdict": vr.verdict.value,
                        "score": vr.score,
                        "stability": vr.stability.value,
                    }
                )
            except Exception as exc:
                errors.append(f"replay_m11_error: {exc}")

    return {
        "run_id": steps[0]["run_id"] if steps else None,
        "steps_replayed": len(steps),
        "tools_used": tools_used,
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost,
        "errors": errors,
        "replayed_verdicts": replayed_verdicts,
        "deterministic_replay": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay a recorded Greenlight run trace offline")
    parser.add_argument("trace_file", help="Path to traces/run_<id>.jsonl")
    args = parser.parse_args()
    print(json.dumps(replay_run_jsonl(Path(args.trace_file)), indent=2))


if __name__ == "__main__":
    main()
