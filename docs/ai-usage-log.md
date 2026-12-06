# AI Usage Log, Work Division & Engineering Verification

This document tracks AI tool usage, verification checkpoints, and the 2-member work division across Greenlight (`M1`–`M14`), aligned with the actual Git branches, Pull Requests (`PR #1`–`#16`), and GitHub Actions / Jenkins CI runs merged through `dev` into `main`.

## Module Ownership & Honest Work Division (Equal 6 / 6 Slice Split)

| Module Branch / PR | Assigned Scope | Primary Owner | Commits & Review Status | Verification Evidence |
| --- | --- | --- | --- | --- |
| `chore/repo-foundation` (`PR #1`) | Shared primitives (`backend/shared/`), `.gitignore`, `config/`, `rubrics/` | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `11` commits · Reviewed by `@i243108-boop` | `ruff`, `mypy`, `pytest backend/shared/tests -v` |
| `feat/m2-profile-and-cache` (`PR #2`) | `M2` 3NF/pgvector Alembic schema, transactional repos, versioned Redis cache | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `7` commits · Reviewed by `@i243108-boop` | `pytest backend/profile/tests -v` |
| `feat/m1-api-gateway` (`PR #3`) | `M1` FastAPI Gateway, Argon2 auth, dual JWT rotation, rate limiter & SSE proxy | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `7` commits · Reviewed by `@i243108-boop` | `pytest backend/gateway/tests -v` |
| `feat/m11-verdict-engine` (`PR #4`) | `M11` Pure-Python Verdict Engine, 4 hard gates, challenge & 14-run sensitivity | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `6` commits · Reviewed by `@i243108-boop` | `pytest backend/verdict/tests -v` (§5.4 parity) |
| `feat/m4-m5-scouts-and-tools` (`PR #5`) | `M4` Web Scouts (HN, GitHub, Reddit, YC, PH) & `M5` SSRF/allowlist/robots/sanitizer firewall | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) | `8` commits · Reviewed by `@ShaimanQasir` | `pytest backend/tools/tests backend/scouts/tests -v` |
| `feat/m6-m7-rag-and-analyst` (`PR #6`) | `M6`/`M6i` Hybrid `pgvector` HNSW + GIN RRF RAG, ingestion & `M7` niche trend analyst | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) | `10` commits · Reviewed by `@ShaimanQasir` | `pytest backend/rag/tests backend/analyst/tests eval/retrieval -v` |
| `feat/m8-m9-m10-m12-agents` (`PR #7`) | `M8` 3-round debate, `M9` 4x parallel validators, `M10` GGUF/hosted scorer & `M12` Critic | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) | `9` commits · Reviewed by `@ShaimanQasir` | `pytest backend/ideation backend/validators backend/scorer backend/critic -v` |
| `feat/m3-m13-orchestrator-agentops` (`PR #8`) | `M3` Discover/Validate state machines, Clarifier, Deep-Search gate & `M13` replay/eval/§10 tuning | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) | `11` commits · Reviewed by `@ShaimanQasir` | `pytest backend/orchestrator backend/agentops -v` |
| `feat/m10t-qlora-finetuning` (`PR #9`) | `M10t` Leak-free `1,080/216/216` dataset, 6-epoch QLoRA -> `Q4_K_M` GGUF & 216-item 3-way benchmark | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `8` commits · Reviewed by `@i243108-boop` | `pytest jobs/finetune/tests -v`, `eval_before_after.md` |
| `feat/ui-obsidian-frontend` (`PR #10`) | Cosmic Obsidian React 19 UI (`/dashboard`, `/validate`, `/discover`, `/ops`, `/compare`, `/profile`) | **Member 1** (`Shaiman Qasir`, `24I-3074`) | `13` commits · Reviewed by `@i243108-boop` | `npm run lint && npm run test && npm run build` |
| `ci/m14-docker-ci-k8s` (`PR #11`) | `M14` 8-service Compose stack, GitHub Actions CI/Trivy/GHCR, Jenkinsfile & K8s Calico NetPol | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) | `7` commits · Reviewed by `@ShaimanQasir` | `kubeconform` (`60/60`), Minikube Calico pods/NetPol, GHA CI |
| `docs/architecture-decisions-and-logs` (`PR #12`) | Reference specs (`Project.pdf`, `Project_Guide.pdf`), `DDR-01`–`05` & AI/contribution log | **Member 2** (`Sohaib Akhlaq`, `24I-3108`) | `3` commits · Merged via `PR #12` & `PR #13` into `main` | Markdown link & content verification |
| `dev` integration (`PR #13`–`#15`) | Full `M1`–`M14` release integration, non-mock GGUF + M5 LLM relay, dual K8s verification & log sync | **Team Release** (`Shaiman Qasir` & `Sohaib Akhlaq`) | Merged `dev -> main` (`5fa4f96`, `a22f81a`) & `PR #15` (`dev`) | All GHA CI checks + live Minikube & Docker Desktop K8s E2E |
| `ci/jenkins-safe-secrets-and-sync` (`PR #16`) | `M14` Jenkins secret preservation + intentional conflict resolution + `main` protection | **Member 1** (`Shaiman Qasir`, `24I-3074`) | Resolved `CONFLICT (content)` against `dev` (`PR #15`) | `Jenkinsfile` green/failing runs + GHA CI |

---

## AI Tooling Log & Human Verification Boundaries

| Date | Tool | What Was Requested | What Was Changed & Human Verification Applied | Why |
| --- | --- | --- | --- | --- |
| 2026-12-01 | Coding Assistant | System architecture, design plans, and `backend/` module scaffolding (`M1`–`M14`) | Locked tech stack (`FastAPI` + `React 19`), LLM fallback chain (`Gemini -> Groq`), 3NF schema, and authored DDR-01/02/03 (`docs/decisions/`). | Enforce deterministic `M11` rules & strict `M5` egress boundaries. |
| 2026-12-02 | Coding Assistant | Cosmic Obsidian UI layout, auth guards (`AuthGuard`), Redis workflow state, and scout scheduler | Verified Vitest UI suite, confirmed JWT refresh + sign-out guards, and tested multi-container Compose workflows. | Ensure runtime API config injection & route safety. |
| 2026-12-03 | Coding Assistant | Hybrid RAG (`pgvector` HNSW + GIN FTS + RRF), sanitizer, `kb:snapshot:version` invalidation, and `/kb/ragops` (`M6`) | Verified `1,500+` indexed Postgres cards across 4+ platforms, confirmed `eval/retrieval/test_retrieval_gate.py` (`Recall@5 >= 0.85`), and checked Redis cache invalidation. | Improve recall on exact tool/product names while keeping cache fresh. |
| 2026-12-04 | Coding Assistant | `M10t` 6-epoch QLoRA (`Qwen2.5-1.5B-Instruct`), `1,080/216/216` dataset builder, `Q4_K_M` GGUF export, §10 threshold tuning (`36` cases), and fault fixtures | Ran Colab T4 training (`MAE 2.8935 -> 0.0185`, `99.1%` exact accuracy), checked `test_0027_demand_pain` failure case, verified `0` False-GO in `tune_thresholds.py`, and replayed all 4 fault fixtures. | Guarantee format reliability, split hygiene, and safe threshold calibration. |
| 2026-12-05 | Coding Assistant | Live Deep Search (`M4`) evidence panel in `NODE 05` + `EvidencePoolPanel` and What-If / Challenge ordering polish | Rebuilt `orchestrator` and `frontend` Docker images and verified `18` Vitest tests + orchestrator `pytest` & `ruff`. | Surface cited evidence transparently during live runs. |
| 2026-12-06 | Coding Assistant | 3-way hosted benchmark (`gemini-3.5-flash-lite`), Minikube Calico `NetworkPolicy` fix (`allow-backend-mesh`), GHA Trivy/GHCR case fix, frontend Alpine CVE patch, and DDR-04/05 | Completed all `216` hosted prompts (`61.1%` exact acc), fixed GHA CI (`trivy-action@v0.36.0`, lowercase `OWNER_LC`, `apk upgrade --no-cache` -> green CI run), and verified live Minikube Calico pods & NetPol isolation. | Pass strict `CRITICAL` Trivy CI security gates and zero-trust cluster isolation. |
| 2026-12-06 | Coding Assistant | Non-mock GGUF + M5 `/llm-relay` Kubernetes rollout (`PR #14`), `Jenkinsfile` live-secret preservation, and local Jenkins + registry setup | Verified non-mock GGUF + Gemini flows on both Minikube and Docker Desktop K8s (`PR #14`) and hardened `Jenkinsfile` to preserve `greenlight-secrets` on `kubectl apply`. | Keep cluster API keys intact across automated Jenkins CD deploys. |

---

## Group Contribution & Sign-Off Table (Matches Git & GitHub PR History)

| Area | Member 1 (`Shaiman Qasir` · `24I-3074`) | Member 2 (`Sohaib Akhlaq` · `24I-3108`) |
| --- | --- | --- |
| Modules owned | `Foundation`, `M1`, `M2`, `M10t`, `M11`, `Frontend UI` (`6` slices · `52` module commits + `README` & CI fixes) | `M4`, `M5`, `M6`/`M6i`, `M7`, `M8`/`M9`/`M10`/`M12`, `M3`/`M13`, `M14`, `Docs` (`6` slices · `48` module commits) |
| Pull requests authored / reviewed | Authored **6** (`PR #1, #2, #3, #4, #9, #10`) / Reviewed **5** (`PR #5, #6, #7, #8, #11`) | Authored **6** (`PR #5, #6, #7, #8, #11, #12`) / Reviewed **6** (`PR #1, #2, #3, #4, #9, #10`) |
| Approximate hours | `~24 hrs` *(Team total: ~48 hrs)* | `~24 hrs` *(Team total: ~48 hrs)* |
| Signature | `Shaiman Qasir` | `Sohaib Akhlaq` |
