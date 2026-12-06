# DDR-01: Hybrid RAG Architecture (`pgvector`) & RAGOps Lifecycle (`backend/rag/`)

- **Status:** Accepted
- **Date:** 2026-12-03
- **Modules Affected:** `M4` (`backend/scouts/`), `M5` (`backend/tools/`), `M6`, `M6i` & `RAGOps` (`backend/rag/`), `M13` (`backend/agentops/`), `eval/retrieval/`

## Context

Idea validation requires grounded, non-duplicative evidence across independent signals (Hacker News, GitHub, Reddit, YC Directory, Product Hunt) rather than free-form LLM recall. Pure dense vectors miss exact identifiers, while pure keyword matching misses paraphrased pain points. Additionally, production RAG requires operational guarantees: ingestion sanitization, automatic cache invalidation on new snapshots, card diversity so one startup does not monopolize evidence slots, and continuous offline/live evaluation.

## Decision

1. **Dedicated Retrieval & Ingestion Boundary (`backend/rag/`):** Normalized 3NF tables (`cards`, `card_sources`, `card_niches`, `card_chunks`, `ingestion_runs`) in **PostgreSQL 16 with `pgvector`** (`HNSW` index on `VECTOR(384)`) paired with GIN `tsvector` full-text indexes (`idx_card_chunks_tsv`, `idx_cards_name_tsv`).
2. **Pluggable 384-d Embeddings + Ingestion Sanitization Firewall:** `EmbeddingProvider` supports deterministic local subword/concept-bridged 384-d vectors (`bge-small-compat-384`) or Gemini `text-embedding-004` (`384-d`) with automatic fallback, stamping exact `embedding_model` provenance per chunk. Every ingested card passes through `sanitize_untrusted_text()` (`backend/shared/sanitizer.py`) before chunking, recording `blocked_injection_count` and `CardChunk.sanitized_clean`.
3. **Bounded Hybrid Retrieval, Reciprocal Rank Fusion & Diversity Reranking:** `HybridSearchService` fuses bounded dense HNSW hits and bounded Postgres `websearch_to_tsquery` GIN candidates via RRF (`k=60`), cross-signal phrase/recency scoring, and per-card diversity selection (`diversify_cards=True`) so `top_k` results span independent sources.
4. **Dynamic Versioned Snapshots & Live RAGOps (`RAGOpsService`):** Successful ingestions atomically increment `kb:snapshot:version` in Redis, invalidating stale KB search and M2 verdict caches without `KEYS *` scans. `RAGOpsService` (`/ragops/summary`, `/ragops/eval`, `/ragops/grounding`) continuously measures `Recall@5`, `Hit@1`, `MRR@5`, `nDCG@5`, source diversity, p50/p95 latency, cache hit rate, median source age, injection defense rate, and citation groundedness.

## Consequences

- **Positive:** Eliminates full-table chunk scans, blocks poisoned external content prior to indexing, prevents stale Redis hits after live cron/on-demand ingestion, exposes live Prometheus/JSON RAGOps telemetry to M13 AgenticOps & the `/ops` UI, and passes `eval/retrieval/test_retrieval_gate.py` (`Recall@5 >= 0.85`).
- **Trade-off:** Vector similarity index and GIN full-text maintenance share PostgreSQL memory/CPU with transactional workloads.
