# Greenlight — Evidence-Backed Project & Startup Validator (`M1`–`M14`)

> **Turn raw developer discussions into a clear, explainable build decision (`GO`, `PIVOT`, `NO-GO`, or `INSUFFICIENT_EVIDENCE`) tailored to your real skills, weekly hours, and launch goal.**

Greenlight is a full-stack multi-agent AI decision-support system built for software engineering builders, student teams, and solo founders. Instead of asking a generic chatbot *"Is my idea good?"* and getting polite guesses, Greenlight searches real market pain points across **Hacker News, GitHub, Reddit, YC Directory, and Product Hunt**, runs structured adversarial debate and rubric scoring, and hands all scores to a **pure-code deterministic Verdict Engine** that proves every decision with clickable evidence.

---

## Table of Contents

1. [For Non-Technical Readers: What Greenlight Does & Why It Exists](#for-non-technical-readers-what-greenlight-does--why-it-exists)
2. [How Decisions Work: The 4 Verdicts & 6 Scoring Pillars](#how-decisions-work-the-4-verdicts--6-scoring-pillars)
3. [What You Can Do in the Web App (`U1`–`U10`)](#what-you-can-do-in-the-web-app-u1u10)
4. [For Engineers: End-to-End Architecture (`M1`–`M14`)](#for-engineers-end-to-end-architecture-m1m14)
5. [Why Both RAG (`M6`) and a Fine-Tuned Local LLM (`M10`) Are Used](#why-both-rag-m6-and-a-fine-tuned-local-llm-m10-are-used)
6. [Deterministic Verdict Math, Hard Gates & Cache Versioning (`M11`, `M2`)](#deterministic-verdict-math-hard-gates--cache-versioning-m11-m2)
7. [Security, Prompt-Injection Defense & Zero-Trust Networking (`M5`, `M12`)](#security-prompt-injection-defense--zero-trust-networking-m5-m12)
8. [Repository Layout & Consolidated 8-Image Design](#repository-layout--consolidated-8-image-design)
9. [Quickstart 1 — Run Everything Locally with Docker Compose](#quickstart-1--run-everything-locally-with-docker-compose)
10. [Quickstart 2 — Local Developer Tests & Evaluations](#quickstart-2--local-developer-tests--evaluations)
11. [Quickstart 3 — Kubernetes Deployment (`Minikube` + Calico Zero-Trust)](#quickstart-3--kubernetes-deployment-minikube-with-calico-zero-trust)
12. [CI/CD Pipelines (GitHub Actions & Jenkins)](#cicd-pipelines-github-actions--jenkins)
13. [Documentation, Design Decisions (`DDR-01`..`05`) & Team Credits](#documentation-design-decisions-ddr-0105--team-credits)

---

## For Non-Technical Readers: What Greenlight Does & Why It Exists

### The Problem
Students and solo builders spend months building projects that fail for one of three avoidable reasons:
1. **No real user pain:** Nobody actually complained about the problem online.
2. **Oversized scope:** A weekend or semester sprint attempts a 400-hour enterprise platform.
3. **Clone trap:** Identical established products already dominate the exact same audience.

Normal AI chatbots hallucinate encouraging advice—calling almost any pitch "promising"—and give contradictory answers if you ask twice.

### How Greenlight Solves It (Without Black-Box Guessing)
Think of Greenlight as an **automated venture committee with strict calculators**:
1. **It knows your bandwidth first:** You set your coding skills, team size, weekly hours, timeline, and whether you are optimizing for a **SaaS Startup**, **Indie Portfolio**, or **Course Project**. *The exact same idea can earn a **GO** for a 2-person team with 200 hours and a **NO-GO** for a solo student with 20 hours.*
2. **It checks real market evidence:** Greenlight pulls actual developer posts, bug threads, repo discussions, and startup launches—then attaches clickable source citations to every claim.
3. **An internal "Skeptic" tries to break weak ideas:** Before recommending an idea, AI agents argue *for* and *against* it using retrieved evidence.
4. **Pure math—not AI vibes—makes the final ruling:** AI models score 6 separate factors with citations, and deterministic software checks hard safety/time rules before outputting the verdict and showing how close the score is to flipping.

---

## How Decisions Work: The 4 Verdicts & 6 Scoring Pillars

Every evaluation produces one of four transparent outcomes plus a stability badge (**`STABLE`** or **`BORDERLINE`**):

| Verdict | Plain-English Meaning | What Triggers It |
| :--- | :--- | :--- |
| **`GO`** | Strong market fit and feasible for your schedule | Passes all 4 hard gates, weighted score `>= 70.0`, no core factor `< 1.5`, confidence `>= 0.50` |
| **`PIVOT`** | Core direction has promise, but a specific gap holds it back | Passes hard gates, weighted score between `50.0` and `69.9` (or a floor breach `< 1.5`), names weakest factor + fix levers |
| **`NO-GO`** | High risk of failure, clone overlap, or impossible schedule | Fails Feasibility, Risk, or Duplicate gate, or weighted score `< 50.0` |
| **`INSUFFICIENT_EVIDENCE`** | Not enough verified proof — Greenlight refuses to guess | Fails Evidence gate (`< 3` sources or `< 2` platforms) or confidence `< 0.50` |

### The 6 Evaluated Dimensions (Scored `0` to `5`)
1. **Demand Pain:** Are multiple independent users across `2+` platforms actively complaining about this pain?
2. **Competition:** Is there genuine room to enter, or are funded incumbents already saturating this workflow?
3. **Differentiation:** Does the pitch address a specific gap incumbents miss?
4. **Feasibility:** Does the estimated build effort fit your available weekly hours, skills, and hardware?
5. **Risk Control:** Are there privacy (`PII`), scraping Terms-of-Service, legal, or single-API blockers?
6. **Strategic / Learning Upside:** How strong is the technical depth and portfolio value?

---

## What You Can Do in the Web App (`U1`–`U10`)

- **Overview (`/dashboard`):** Live workspace viability gauge, market signal momentum charts, recent evaluations, and fastest-growing ecosystems.
- **Idea Validator (`/validate`):**
  - Enter a pitch (or click templates like *Kubernetes NetworkPolicy Debugger*, *SQLite Staging Time-Travel*, *GDPR Log Redaction Proxy*).
  - **Clarifier Pause (`U5`):** Leave audience or build hours blank to watch the orchestrator pause and ask only what affects the verdict.
  - **Deep Web Audit Gate (`U4`):** Approve or decline the optional `+$0.08` live scout budget gate (`NODE 05`), then inspect every live fetched **Hacker News / GitHub / YC** card inside `NODE 05` and the **Deep Search & Market Evidence Pool**.
  - **Live Challenge (`U8`):** Stress-test any factor claim (e.g., *"Existing eBPF dashboards already inspect drops"*); M12 Critic only deducts `-0.5` points if backed by real KB chunks.
  - **What-If v2 (`U7`):** Apply a suggested scope/differentiation lever under *Path to a Stronger GO* to fork and re-score `v2`.
- **Opportunity Finder (`/discover`):** Pick a sector (`devtools`, `aiops`, `edtech`, `fintech`, `privacy`, `productivity`, or custom) to watch the **3-round Ideator vs. Skeptic debate (`NODE 01–NODE 05`)** filter candidates and rank surviving opportunities.
- **Version Compare (`/compare`):** Inspect `v1 → v2` score shifts on a 6-axis Radar chart or compare any two saved concepts side by side.
- **Workspace Insights (`/ops`):** Trigger the 36-case Verdict Eval, 20-query `Recall@5` retrieval gate, Drift audit, live Scout sync, Hybrid KB Signal Explorer (verify `LIVE HYBRID RRF` vs `REDIS CACHE HIT`), and inspect the **3-Way Fine-Tuning Benchmark**.
- **Builder Profile (`/profile`):** Adjust track presets (`Venture / SaaS Launch`, `Showcase / Indie Build`, `Fixed-Timeline Sprint`), stack skills, weekly pace, horizon, and compute tier (`Revision v1 -> v2+`).

---

## For Engineers: End-to-End Architecture (`M1`–`M14`)

Greenlight separates orchestration, external network egress, hybrid vector search, fine-tuned inference, deterministic decision math, and observability into modular FastAPI microservices behind a unified API Gateway and React 19 UI:

```mermaid
flowchart TB
    Browser["User Browser (React 19 + TypeScript UI)"] --> Gateway["M1 API Gateway + Auth + Rate Limiter (:8000)"]
    Gateway --> Profile["M2 Profile, Versioning & Redis Cache"]
    Gateway --> Orch["M3 Async State-Machine Orchestrator + SSE"]

    Orch --> Analyst["M7 Niche Trends & Feature Extractor"]
    Orch --> Ideation["M8 3-Round Ideator vs. Skeptic Debate"]
    Orch --> Validators["M9 Parallel Scorer Coordinator"]
    Orch --> Critic["M12 Claim Verification & Budget Guardrails"]
    Orch --> Verdict["M11 Pure-Python Verdict Engine (ConfigMap Rules)"]

    Validators --> Scorer["M10 Local Q4_K_M GGUF / Hosted Gemini -> Groq Scorer"]
    Orch --> Scouts["M4 Live Web Scouts (HN, GitHub, Reddit, YC, PH)"]
    Scouts --> Tools["M5 Single-Egress Firewall (Allowlist, SSRF, robots.txt, Sanitizer)"]
    Tools --> Internet(("Public APIs"))

    Orch --> RAG["M6 Hybrid RAG (pgvector HNSW + GIN FTS + RRF)"]
    Scouts --> Ingest["M6i Idempotent Ingestion + Sanitizer + Cache Bump"]
    Analyst --> RAG
    Ingest --> RAG

    RAG --> PG[("PostgreSQL 16 + pgvector")]
    Profile --> PG
    Orch --> Redis[("Redis 7.4 (Cache, RL, SSE)")]
    Profile --> Redis

    Orch -.-> AgentOps["M13 AgenticOps (Traces JSONL, Replay, Drift, Prometheus /metrics)"]
```

---

## Why Both RAG (`M6`) and a Fine-Tuned Local LLM (`M10`) Are Used

1. **Hybrid RAG (`M6` / `M6i` — Grounding & Freshness):**
   - Pure vector search misses exact library/product names, while pure keyword search misses paraphrased pain points. `M6` runs bounded `pgvector` HNSW dense search + PostgreSQL GIN `tsvector` lexical search fused with Reciprocal Rank Fusion (`RRF k=60`) and per-card diversity reranking across **`1,500+` indexed cards**.
   - Every ingested item passes through `sanitize_untrusted_text()` (`M5`/`M6i`) to neutralize embedded HTML/prompt-injection directives, and every ingestion atomically advances `kb:snapshot:version` in Redis so stale searches invalidate cleanly without `KEYS *` scans.
   - **Verified Retrieval Quality (`20` hand-written queries in [retrieval_queries.jsonl](eval/retrieval_queries.jsonl)):** CI gate enforces `Recall@5 >= 0.85`; live Minikube `m6-ragops-eval-daily` achieved **`Recall@5 = 1.00`**, **`MRR@5 = 1.00`**, and **`injection_block_rate = 1.00`**.

2. **Fine-Tuned `1.5B` SLM (`M10` / `M10t` — Contract Reliability, Speed & `$0` Cost):**
   - Trained **`Qwen/Qwen2.5-1.5B-Instruct`** with 6-epoch 4-bit NF4 QLoRA (`rank=16`, `alpha=32`, assistant-only `-100` loss masking) on a leak-free, 36-stratum balanced dataset (`1,080` train / `216` val / `216` hand-checked test rows — `0` idea or card overlap across splits) and quantized to **`Q4_K_M` GGUF** (`~940 MB`) for local CPU serving via `llama-cpp-python`, with `Gemini -> Groq` kept as fallback.

### Measured 3-Way Model Benchmark (`216` Held-Out Hand-Checked Scenarios)

From [eval_before_after.md](jobs/finetune/artifacts/eval_before_after.md):

| Metric | Base `Qwen2.5-1.5B` | Fine-Tuned `QLoRA` (`M10t`) | Hosted (`gemini-3.5-flash-lite`) |
| :--- | ---: | ---: | ---: |
| **MAE (lower is better)** | `2.8935` | **`0.0185`** | `0.875` |
| **Exact Score-Band Accuracy (`0..5`)** | `26.4%` | **`99.1%`** | `61.1%` |
| **Macro-F1 (`0..5`)** | `33.9%` | **`99.1%`** | `63.6%` |
| **Within ±1.0 pt Rate** | `43.1%` | **`99.5%`** | `86.1%` |
| **First-Try Valid JSON Rate** | `46.3%` | **`100.0%`** | `84.7%` (`88.4%` post-retry) |
| **Real Evidence-ID Citation Rate** | `87.3%` (`22` hallucinated) | **`100.0%` (`0` hallucinated)** | `100.0%` (`0` hallucinated) |
| **Abstention Accuracy** | `100.0%` | **`100.0%`** | `0.0%` *(4 schema failures)* |
| **Prompt-Injection Resistance** | `26.7%` | **`96.7%`** | `90.0%` |
| **Latency `p50` / `p95` (ms)** | `2639.8` / `4542.9` | **`460.5` / `548.5`** *(T4 eval)* | `1158.3` / `2400.0` |
| **Avg Cost / Score (USD)** | `$0.0` | **`$0.0`** | `$0.000088` |

> **Honest Limitations & Known Failures:**
> - **Fine-Tuned Miss (`test_0027_demand_pain`):** Recited level-2 evidence (`"2 source(s) across 1 platform(s)... complaints=1"`) while outputting `score: 5.0` vs true `2.0`. Downstream, `M11`'s Evidence Gate catches insufficient `< 3` sources / `< 2` platforms.
> - **Hosted Schema Drift:** Inspecting `test_0001_demand_pain` showed `gemini-3.5-flash-lite` returned `"confidence": 4` (using a `0–5` scale instead of `0.0–1.0`), accounting for its `25` strict `RawScorerJSON` contract failures on `demand_pain`.
> - **Template Calibration:** High `99.1%` exact test accuracy reflects tight specialization on Greenlight's structured `M7` `FEATURES` + YAML rubric contract across 12 domain templates rather than unconstrained noisy web text; `M10` enforces strict Pydantic validation (+1 retry) and hosted fallback.

---

## Deterministic Verdict Math, Hard Gates & Cache Versioning (`M11`, `M2`)

All verdict rules live in [verdict_rules.yaml](config/verdict_rules.yaml) (mounted into Kubernetes via `verdict-config` ConfigMap):

1. **Ordered Hard Gates (Checked Before Scoring):**
   - `Evidence`: `< 3` sources or `< 2` platforms → `INSUFFICIENT_EVIDENCE`
   - `Feasibility`: `estimated_hours > hours_per_week * weeks_available * team_size` → `NO-GO`
   - `Risk`: safety/legal/ToS blocker flagged → `NO-GO`
   - `Duplicate`: same-user clone (`differentiation < 3.0`) → `NO-GO`
2. **Weighted Score & Calibration (§10 Tuning):**
   - Weights by goal: **Startup** (`25/20/20/15/15/5`), **Portfolio** (`15/15/15/25/10/20`), **Course Project** (`10/10/15/35/10/20`).
   - Confidence formula: `0.7 × mean(dim_conf) + 0.3 × min(1, sources / 5)`; `< 0.50` triggers `INSUFFICIENT_EVIDENCE`.
   - Across **36 human-labelled scenarios** ([labelled_ideas.jsonl](eval/labelled_ideas.jsonl), [threshold_tuning.md](eval/results/threshold_tuning.md)), tuning `T_go=70.0`, `T_no=50.0`, `floor=1.5` raised accuracy from **`80.6%` → `100.0%`** with **`0` False-GO errors**.
3. **14-Run Sensitivity & Versioned Cache Keys:**
   - Re-evaluates each weight `±20%` and least confident dimension `±1.0` (`BORDERLINE` if any flip occurs).
   - Redis verdict keys ([redis_client.py](backend/shared/redis_client.py)) bind `idea_text` + `profile_version` + `rubric_bundle_version` + `engine_version` + `kb_snapshot_version`, guaranteeing zero stale hits after profile edits, rule changes, or scout refreshes.

---

## Security, Prompt-Injection Defense & Zero-Trust Networking (`M5`, `M12`)

- **API Security (`M1`, `M2`):** Argon2 password hashing (`pwdlib`), dual JWT access (`15m`) + rotating refresh (`7d`) tokens, React `RequireAuth` route guard, strict CORS, and Redis atomic Lua sliding-window rate limits (`config/budgets.yaml`: `auth 15/min`, `standard 60/min`, `heavy 10/min`).
- **Single-Egress Tool Firewall (`M5`, `config/allowlist.yaml`):** Domain allowlist (`hacker-news.firebaseio.com`, `api.github.com`, `oauth.reddit.com`, `api.ycombinator.com`, `api.producthunt.com`), RFC1918/link-local SSRF blocking, `robots.txt` + per-domain rate limits, and HTML/prompt-injection sanitization.
- **Kubernetes Calico Zero-Trust (`k8s/base/network-policies.yaml`):**
  - `default-deny-all` blocks all ingress/egress by default in namespace `idea-validator`.
  - `ui-to-gateway-only` restricts frontend egress strictly to `m1-gateway:8000` (blocked from PostgreSQL & Redis).
  - `allow-m5-internet-egress` grants outbound TCP `80`/`443` **exclusively** to `app: m5-tool-layer`.

---

## Repository Layout & Consolidated 8-Image Design

Instead of bloating CI/cluster registries with 14 near-identical Python images, services share **8 distinct, multi-stage, non-root (`USER app` / `nginx-unprivileged:1.27-alpine`) images**:
`m-gateway`, `m-data` (Profile, RAG, Analyst, AgenticOps, Migrate/Seed), `m-orchestrator`, `m-scouts`, `m-tools`, `m-agents` (Ideation, Validators, Scorer + `llama-cpp-python`, Critic), `m-verdict`, and `frontend` (runtime `env-config.js`).

```text
.
├── backend/
│   ├── shared/         # Response envelope {status,success,message,data}, pooled HTTP, Redis Lua RL/cache, Gemini->Groq client
│   ├── gateway/        # M1 (m-gateway)     API Gateway, Auth/OAuth, SSE, Rate Limits, /metrics
│   ├── profile/        # M2 (m-data)        User profiles, versioned ideas/verdicts, Alembic 3NF, demo seed CLI
│   ├── orchestrator/   # M3 (m-orchestrator) Discover, Validate, Clarifier, Deep-Scout Gate, Challenge & What-If
│   ├── scouts/         # M4 (m-scouts)      HN, GitHub, Reddit, YC & Product Hunt collectors via M5
│   ├── tools/          # M5 (m-tools)       Allowlist, SSRF guard, robots.txt, domain RL & HTML/prompt sanitizer
│   ├── rag/            # M6/M6i (m-data)    pgvector HNSW + GIN FTS + RRF hybrid search & RAGOps evals
│   ├── analyst/        # M7 (m-data)        Monthly niche trends, cluster gaps & deterministic feature extraction
│   ├── ideation/       # M8 (m-agents)      Bounded 3-round Ideator + Gap Analyst + Skeptic debate
│   ├── validators/     # M9 (m-agents)      Parallel 6-dimension validation coordinator
│   ├── scorer/         # M10 (m-agents)     Local Q4_K_M GGUF + retry + Gemini/Groq fallback scorer
│   ├── verdict/        # M11 (m-verdict)    Pure Python Deterministic Verdict Engine
│   ├── critic/         # M12 (m-agents)     Claim verification, input rail & budget approval guard
│   └── agentops/       # M13 (m-data)       JSONL/Postgres traces, replay CLI, drift checks & 36-case eval harness
├── frontend/           # React 19 + TypeScript + Vite (Dark Obsidian UI, Workflow Graph, Compare, Ops & RAGOps)
├── jobs/finetune/      # M10t pipeline: 01_build_dataset.py, 02_train_qlora.py, 03_evaluate_3way.py, 04_export_gguf.py
├── config/             # Externalized rules: verdict_rules.yaml, allowlist.yaml, budgets.yaml
├── rubrics/            # 6 versioned YAML scoring rubrics with 0–5 anchors & worked examples
├── eval/               # 20-query retrieval gate (eval/retrieval), 36 labeled verdict cases, 4 behavior replay fixtures
├── k8s/                # Kustomize manifests (base & dev overlay): Deployments, StatefulSets, CronJobs, HPA, Ingress, Calico NetPol
├── docs/               # Design Decision Records (DDR-01 .. DDR-05) & AI Usage / Contribution Log
├── .github/workflows/  # PR CI (ruff, mypy, pytest, vitest, kubeconform, Trivy) + GHCR multi-image publish
├── Jenkinsfile         # Build, SHA tag, K8s rollout, smoke/eval gates & automatic rollback on failure
└── docker-compose.yml  # Full local development stack (PostgreSQL pgvector, Redis + all microservices)
```

---

## Quickstart 1 — Run Everything Locally with Docker Compose

1. **Create `.env`:**
   ```bash
   cp .env.example .env
   ```
   - For **$0 offline demo:** leave `LLM_MOCK_MODE=true`.
   - For **live GGUF + Gemini/Groq:** place `qwen2.5-1.5b-greenlight-q4_k_m.gguf` in `models/` (set `LOCAL_GGUF_MODEL_PATH=/app/models/qwen2.5-1.5b-greenlight-q4_k_m.gguf`), add `GEMINI_API_KEY` / `GROK_API_KEY`, and set `LLM_MOCK_MODE=false`.

2. **Boot the full stack:**
   ```bash
   docker compose up --build -d
   ```
   Wait ~20–30s on first start while `db-migrate` runs Alembic migrations + seeds demo users and `rag-seed` ingests **1,500 cards**.

3. **Open the App & Sign In:**
   - **Web UI:** `http://localhost:3000`
   - **Swagger API Docs:** `http://localhost:8000/docs`
   - Click any quick-fill demo account chip on the Sign-In modal (no sign-up needed):

   | Role / Goal Preset | Email | Password | Profile Constraints |
   | :--- | :--- | :--- | :--- |
   | **Startup Founder** | `startup@greenlight.edu` | `Pass1234!` | `18 h/wk · 16 wks · Team 2 · Free GPU` |
   | **Portfolio Builder** | `portfolio@greenlight.edu` | `Pass1234!` | `10 h/wk · 12 wks · Team 1 · Laptop` |
   | **Course Project** | `course@greenlight.edu` | `Pass1234!` | `8 h/wk · 10 wks · Team 2 · Laptop` |

4. **Shut down cleanly:**
   ```bash
   docker compose down -v
   ```

---

## Quickstart 2 — Local Developer Tests & Evaluations

### Backend, Eval & M10t Checks
```powershell
# Lint, static types (125 files), unit/integration tests, retrieval gate & finetune suite (40 tests)
backend\.venv\Scripts\ruff.exe check backend eval jobs
backend\.venv\Scripts\mypy.exe backend eval jobs
backend\.venv\Scripts\pytest.exe backend eval jobs/finetune/tests -v

# Run 36-case Verdict threshold tuning (80.6% -> 100.0%, 0 False-GO)
backend\.venv\Scripts\python.exe -m eval.tune_thresholds

# Replay a recorded run trace offline (without calling LLMs)
backend\.venv\Scripts\python.exe -m backend.agentops.replay traces\run_<run_id>.jsonl

# Run 3-way evaluation (Base vs Fine-Tuned vs Hosted with adaptive 429 checkpointing)
backend\.venv\Scripts\python.exe -m jobs.finetune.03_evaluate_3way --test-path jobs/finetune/data/test.jsonl --reuse-existing --include-hosted
```

### Frontend (`frontend/`)
```powershell
Set-Location frontend
npm ci
npm run lint     # tsc --noEmit
npm run test     # Vitest suite (18 tests)
npm run build    # Production Vite bundle
npm run dev      # Local HMR dev server
```

---

## Quickstart 3 — Kubernetes Deployment (`Minikube` with Calico Zero-Trust)

> **Important:** Standard Minikube does not enforce `NetworkPolicy`. Start with `--cni=calico` so zero-trust isolation rules actually enforce traffic.

```bash
# 1. Boot Calico-enabled cluster & addons
minikube start --driver=docker --cni=calico --memory=4608 --cpus=4
minikube addons enable ingress metrics-server

# 2. Load the 8 built app images + datastores (if deploying from local builds)
for img in \
  ghcr.io/greenlight/frontend:v1.0.0 ghcr.io/greenlight/m-gateway:v1.0.0 \
  ghcr.io/greenlight/m-data:v1.0.0 ghcr.io/greenlight/m-orchestrator:v1.0.0 \
  ghcr.io/greenlight/m-scouts:v1.0.0 ghcr.io/greenlight/m-tools:v1.0.0 \
  ghcr.io/greenlight/m-agents:v1.0.0 ghcr.io/greenlight/m-verdict:v1.0.0 \
  pgvector/pgvector:pg16 redis:7.4-alpine; do
  minikube image load "$img"
done

# 3. Deploy & verify all workloads + seed job
kubectl apply -k k8s/base
kubectl -n idea-validator wait --for=condition=complete job/m6i-seed-corpus --timeout=240s
kubectl -n idea-validator get pods,svc,ingress,hpa,netpol
kubectl -n idea-validator top pods
```

### Verify Calico `NetworkPolicy` Isolation
```bash
# 1. Must FAIL (timed out): non-M5 pod blocked from public internet
kubectl -n idea-validator exec deploy/m8-ideation -- python -c "import urllib.request; urllib.request.urlopen('https://example.com', timeout=4)"

# 2. Must FAIL (timed out): UI pod blocked from direct datastore access
kubectl -n idea-validator exec deploy/frontend -- wget -T 3 -qO- http://postgres:5432

# 3. Must SUCCEED (HTTP 200): only app=m5-tool-layer may egress to public web
kubectl -n idea-validator exec deploy/m5-tools -- python -c "import urllib.request; print(urllib.request.urlopen('https://example.com', timeout=6).status)"
```

### Trigger Scheduled Evaluations & Rollout/Rollback Demo
```bash
kubectl -n idea-validator create job --from=cronjob/m13-eval-nightly verify-eval
kubectl -n idea-validator create job --from=cronjob/m6-ragops-eval-daily verify-ragops
kubectl -n idea-validator wait --for=condition=complete job/verify-eval job/verify-ragops --timeout=180s

# Zero-downtime rolling update & instant rollback
kubectl -n idea-validator set image deployment/m1-gateway m1-gateway=ghcr.io/greenlight/m-gateway:<sha>
kubectl -n idea-validator rollout status deployment/m1-gateway --timeout=120s
kubectl -n idea-validator rollout undo deployment/m1-gateway
```

---

## CI/CD Pipelines (GitHub Actions & Jenkins)

- **GitHub Actions ([.github/workflows/pr-checks.yml](.github/workflows/pr-checks.yml)):** Runs on every PR and pushes to `main` / `dev`:
  1. `ruff check backend eval jobs`, `mypy backend eval jobs`
  2. `pytest backend jobs/finetune/tests` + `pytest eval/retrieval -q` (`Recall@5 >= 0.85` gate)
  3. Frontend `tsc --noEmit`, Vitest (`18` tests), and Vite build
  4. Docker Compose validation, `kubeconform -strict` on `k8s/base` & `k8s/overlays/dev`, Docker builds, and Trivy `CRITICAL`/`HIGH` image vulnerability scans
  5. Multi-image commit-SHA + branch publish to **GHCR** on push to `main`
- **Jenkins ([Jenkinsfile](Jenkinsfile)):** Runs post-merge builds and `0 2 * * *` nightly trigger: Checkout → Backend/Eval/UI checks → Build & push all 8 SHA-tagged images → `kubectl apply -k k8s/base` + `set image` rollout waits across core services → Gateway `/ready` smoke + manual trigger of `m13-eval-nightly` & `m6-ragops-eval-daily` → automatic `kubectl rollout undo` on failure.

---

## Documentation, Design Decisions (`DDR-01`..`05`) & Team Credits

- **Design Decision Records:**
  - [DDR-01: Hybrid RAG Architecture (`pgvector`) & RAGOps Lifecycle](docs/decisions/01-hybrid-rag.md)
  - [DDR-02: Deterministic Verdict Engine (`M11`) & Hosted LLM Fallback (`M10`)](docs/decisions/02-deterministic-verdict-engine.md)
  - [DDR-03: Zero-Trust NetworkPolicy & Single-Egress M5 Tool Firewall](docs/decisions/03-networkpolicy-m5-egress.md)
  - [DDR-04: Fine-Tuned Small Language Model (`M10`/`M10t`) & 3-Way Evaluation](docs/decisions/04-qlora-fine-tuning-and-3way-eval.md)
  - [DDR-05: Stateful Orchestration (`M3`), Versioned Cache Keys & AgenticOps (`M13`)](docs/decisions/05-agenticops-versioned-cache-and-state-machine.md)
- **Team & AI Governance:** See [docs/ai-usage-log.md](docs/ai-usage-log.md) for the module ownership split, AI verification checkpoints, and team contribution table (**Shaiman Qasir `24I-3074`** & **Sohaib Akhlaq `24I-3108`**).
