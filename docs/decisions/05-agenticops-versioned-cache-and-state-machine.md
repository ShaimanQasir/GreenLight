# DDR-05: Stateful Orchestration (`M3`), Versioned Cache Keys & AgenticOps (`M13`)

- **Status:** Accepted
- **Date:** 2026-12-06
- **Modules Affected:** `M2` (`backend/profile/`), `M3` (`backend/orchestrator/`), `M11` (`backend/verdict/`), `M13` (`backend/agentops/`), `config/budgets.yaml`, `eval/`

## Context

Multi-step validation and discovery workflows invoke multiple agents, external scouts (`+$0.08` cost gate), human-in-the-loop inputs (Scope Clarifier), and repeated concept checks. Stateless fire-and-forget requests would lose progress on reloads, stall or blow token/cost budgets without gating, or serve stale cached verdicts after a user edits their Builder Profile (`hours`, `goal`), rubric rules change, or live Scouts ingest fresher market data.

## Options Considered

1. **Single monolithic LLM call with prompt caching:** Violates budget/human-approval isolation, mixes LLM reasoning with verdict math, and caches stale scores across profile edits.
2. **In-memory Python workflow state + idea-only cache keys:** Breaks multi-worker resilience and returns outdated `v1` verdicts after Builder Profile revisions or KB refreshes.
3. **Redis-backed state machine (`M3`) + 5-part versioned cache key (`M2`) + decoupled AgenticOps (`M13`):** Persist intermediate pause states (`awaiting_input`, `awaiting_approval`) in Redis + Postgres `workflow_runs`, embed version dimensions in every cache key, and record structured JSONL + Postgres traces with offline replay and §10 threshold calibration.

## Decision

Adopted **Option 3**:
- **Resumable State Machines (`M3`):** `Validate` pauses cleanly on missing scope (`clarify` -> `POST /runs/{id}/answer`) and deep-web budget checks (`approve_budget` -> `POST /runs/{id}/approve`), returning both initial KB evidence and normalized `scout_evidence` via SSE (`run:events:{id}`) + response payloads. `Challenge` (`U8`) re-evaluates only Skeptic/Critic + `M11` rules without re-running RAG/M9; `What-If` (`U7`) forks `v2` and re-scores with updated scope/hours.
- **Version-Bound Cache Keys (`backend/shared/redis_client.py`):** `build_verdict_cache_key` hashes `idea_text` + **`profile_version` + `rubric_bundle_version` + `engine_version` + `kb_snapshot_version`**, preventing stale hits whenever profiles update or M6i ingestion bumps `kb:snapshot:version`.
- **AgenticOps & Behavior Fault Testing (`M13`):** Enforces `config/budgets.yaml` caps, logs every step to `traces/*.jsonl` + Postgres (`replay_run_jsonl`), runs 36-case §10 verdict tuning (`80.6% -> 100.0%` accuracy, `0` False-GO), computes drift metrics, and replays 4 fault fixtures (`invalid_json_scorer`, `tool_timeout`, `empty_source`, `poisoned_injection`).

## Cost & Trade-off

- Requires Redis availability for run pause state, rate limiting, and SSE pub/sub (`WorkflowRun` in Postgres preserves durable audit history), plus keeping `verdict_rules.yaml` / ConfigMap versions synchronized with cache tags.

## AI Use

State-machine endpoints, versioned Redis helper, replay test fixtures, and frontend live workflow graph (`NODE 01–NODE 09`) were drafted with AI assistance; human verified `build_verdict_cache_key` invalidation, §10 threshold grid search results (`T_go=70`, `T_no=50`, `floor=1.5`), all 4 replay fault tests, and budget gate pause/resume flows.
