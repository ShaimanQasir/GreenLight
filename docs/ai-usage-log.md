# AI Usage Log, Work Division & Engineering Verification

This document records AI tool assistance, architecture verification checkpoints, human oversight boundaries, and the 2-member work division across Greenlight (`M1`–`M14`).

## Module Ownership & Honest Work Division (2-Member Split)

| Module / Area | Assigned Scope | Primary Owner | Verification Evidence |
| --- | --- | --- | --- |
| Core Primitives & Data Layer (`backend/shared/`, `backend/profile/`, `M2`) | Unified API envelope, 3NF/pgvector Alembic schema, JWT access/refresh rotation, versioned Redis cache keys (`profile`, `rubric`, `kb_snapshot`), user/idea repos | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `ruff`, `mypy`, `pytest backend/shared backend/profile -v` |
| Gateway & Web UI (`backend/gateway/`, `frontend/`, `M1`) | FastAPI gateway, rate limiter, SSE streaming, React 19 Cosmic Obsidian UI, workflow node canvas, Evidence Pool, Compare & Insights views | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `pytest backend/gateway -v`, `npm run lint && npm run test && npm run build` |
| Orchestrator (`backend/orchestrator/`, `M3`) | Discover/Validate resumable state machines, Clarifier & Deep-Scout (`+$0.08`) pause/approval gates, Challenge & What-If v2 orchestration | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `pytest backend/orchestrator -v` |
| Fine-Tuning & Verdict Engine (`backend/scorer/`, `backend/verdict/`, `jobs/finetune/`, `M10`, `M10t`, `M11`) | Leak-free `1,080/216/216` dataset, 6-epoch QLoRA -> `Q4_K_M` GGUF, 3-way evaluation (Base vs Fine-Tuned vs Hosted Gemini), pure-Python deterministic verdict engine & §10 tuning (`36` cases) | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `pytest backend/scorer backend/verdict jobs/finetune/tests -v` |
| Web Scouts, Tool Firewall & RAG (`backend/scouts/`, `backend/tools/`, `backend/rag/`, `eval/retrieval/`, `M4`, `M5`, `M6`, `M6i`) | Multi-source collectors (HN, GitHub, Reddit, YC, PH), allow-listed `M5` SSRF/robots/rate-limit/sanitizer firewall, `pgvector` HNSW + GIN hybrid RRF search, RAGOps & 20-query `Recall@5` gate | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) *(Integrated & verified locally due to medical absence — see note below)* | `pytest backend/tools backend/scouts backend/rag eval/retrieval -v` |
| Niche Analyst, Debate, Critic & Ops (`backend/analyst/`, `backend/ideation/`, `backend/validators/`, `backend/critic/`, `backend/agentops/`, `M7`, `M8`, `M9`, `M12`, `M13`) | Monthly sector trends & gap synthesis, bounded 3-round Bull/Bear debate, 4x parallel scoring coordinator, claim citation check, injection defense, JSONL trace replay & drift reports | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) *(Integrated & verified locally due to medical absence — see note below)* | `pytest backend/analyst backend/ideation backend/validators backend/critic backend/agentops -v` |
| CI/CD & Kubernetes Platform (`docker-compose.yml`, `.github/workflows/`, `Jenkinsfile`, `k8s/`, `M14`) | 8 non-root multi-stage Docker images, GitHub Actions (`ruff`, `mypy`, `pytest`, `vitest`, `kubeconform`, Trivy), Jenkins delivery pipeline, Minikube + Calico `NetworkPolicy` manifests | **Shared (`Shaiman Qasir` & `Sohaib Akhlaq`)** | `docker compose config -q`, `kubectl apply -k k8s/base`, live Calico NetworkPolicy checks |

---

## AI Tooling Log & Human Verification Boundaries

| Date | Tool | What Was Requested | Human Verification & Boundary Applied |
| --- | --- | --- | --- |
| 2026-12-01 | Coding Assistant | System architecture, `implementation_plan.md`, `frontend_guide.md`, and `backend/` module scaffolding (`M1`–`M14`) | Locked tech stack (`FastAPI` + `React 19`), LLM fallback chain (`Gemini -> Groq`), 3NF schema, and authored DDR-01/02/03 (`docs/decisions/`). |
| 2026-12-02 | Coding Assistant | Cosmic Obsidian UI redesign, auth middleware (`RequireAuth`), Redis workflow durability, and automated scout scheduler | Verified Vitest UI suite, confirmed JWT refresh + sign-out route guards, and tested multi-container Compose workflows. |
| 2026-12-03 | Coding Assistant | Hybrid RAG (`pgvector` HNSW + GIN FTS + RRF), ingestion sanitizer, `kb:snapshot:version` invalidation, and `/kb/ragops` (`M6`) | Verified `1,500+` indexed Postgres cards across 4+ platforms, confirmed `eval/retrieval/test_retrieval_gate.py` (`Recall@5 >= 0.85`), and checked Redis cache invalidation after ingestion. |
| 2026-12-04 | Coding Assistant | `M10t` 6-epoch QLoRA (`Qwen2.5-1.5B-Instruct`), `1,080/216/216` dataset builder, `Q4_K_M` GGUF export, §10 threshold tuning (`36` cases), and behavior fault fixtures (`eval/replay_fixtures/`) | Executed Colab T4 training (`MAE 2.8935 -> 0.0185`, `99.1%` exact accuracy, `100%` JSON & citations, `96.7%` injection defense), inspected `test_0027_demand_pain` failure case, verified `0` False-GO in `eval/tune_thresholds.py`, and replayed all 4 behavior fault fixtures. |
| 2026-12-05 | Coding Assistant | Live Deep Search (`M4`) evidence surfacing inside `NODE 05` dialog and collapsible `EvidencePoolPanel`, plus What-If / Challenge verdict ordering polish | Rebuilt `orchestrator` and `frontend` Docker images and verified unit tests (`18 passed` Vitest, orchestrator `pytest` & `ruff`) and container health. |
| 2026-12-06 | Coding Assistant | 3-way hosted benchmark (`gemini-3.5-flash-lite`) with adaptive `429` pacing/checkpointing, K8s Calico `NetworkPolicy` egress fix (`allow-backend-mesh`), CI/CD hardening, DDR-04/05, and Minikube cluster testing | Completed all `216` hosted test prompts (`61.1%` exact acc, `84.7%` 1st-try valid contract, `25` `demand_pain` range misses vs `99.1%` fine-tuned), verified all `ruff` (`0` errors), `mypy` (`125` files clean), `pytest` (`40 passed`), and verified live Minikube Calico pods & NetworkPolicy isolation. |

---

## Group Contribution & Sign-Off Table (Complete Prior to Submission)

| Area | Member 1 (`Shaiman Qasir` · `24I-3074`) | Member 2 (`Sohaib Akhlaq` · `24I-3108`) |
| --- | --- | --- |
| Modules owned | `M1`, `M2`, `M3`, `M10`, `M10t`, `M11` + UI (`frontend/`) + Shared (`M14`) | `M4`, `M5`, `M6`, `M6i`, `M7`, `M8`, `M9`, `M12`, `M13` + Shared (`M14`) |
| Git commits / PRs (`main`) | Active commits on `main` (`ShaimanQasir`) | `[Note: Sohaib Akhlaq experienced a medical emergency/accident prior to final integration; attach any partner PRs/reviews or instructor solo-completion approval]` |
| Approximate hours | `~28 hrs` *(Team total: ~48 hrs)* | `~20 hrs` *(prior to medical absence; team total: ~48 hrs)* |
| Signature | `Shaiman Qasir` | `Sohaib Akhlaq` |

> **Git History Transparency Note (`Project.pdf` §1.3 & §6 item 5):** Commit history on `main` (`ShaimanQasir <shamshaiman312@gmail.com>`) reflects work integrated from Shaiman Qasir's workstation while Sohaib Akhlaq (`24I-3108`) was recovering from an accident. Attach any instructor solo-completion approval or partner review alongside this table prior to final submission.
