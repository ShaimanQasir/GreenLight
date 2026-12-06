# DDR-02: Deterministic Verdict Engine (`M11`) & Hosted LLM Fallback (`M10`)

- **Status:** Accepted
- **Date:** 2026-12-01
- **Modules Affected:** `M9` (`backend/validators/`), `M10` (`backend/scorer/`), `M11` (`backend/verdict/`), `M12` (`backend/critic/`), `config/verdict_rules.yaml`, `rubrics/`

## Context

Allowing an LLM to output a final `GO` / `CONDITIONAL GO` / `NO-GO` decision directly introduces non-determinism, prompt-sensitivity, silent threshold drift, and weak constraint handling (such as student weekly hours or unverified claims).

## Decision

1. **Probabilistic Scoring Separated from Deterministic Math:** Four parallel dimension validators (`M9`) call `M10 Scorer` using YAML rubric anchors (`rubrics/*.yaml`) with strict JSON schema validation and citation requirements. `M10` calls **Google Gemini** first and falls back to **Groq / xAI Grok** (OpenAI-compatible) on failure, returning explicit low-confidence abstention (`confidence < 0.5`) when no supporting evidence is present.
2. **Pure Python Verdict Rules (`M11`):** `DeterministicVerdictEngine` computes final verdicts solely from `config/verdict_rules.yaml` (mounted via ConfigMap `verdict-config` in Kubernetes):
   - Applies four ordered hard gates (`evidence`, `feasibility`, `risk`, `duplicate`).
   - Enforces Challenge deductions (`-0.5` per accepted objection, capped at `-1.0` per dimension, `confidence - 0.1`).
   - Enforces the `floor = 1.5` rule on the five primary risk/viability dimensions and `min_confidence = 0.50` -> `ABSTAIN` override.
   - Evaluates goal-preset weights (`startup`, `portfolio`, `course_project`) and computes 14-run sensitivity (`BORDERLINE` vs `STABLE`) plus exact What-If remediation steps.
3. **ACID Persistence & Unified API Envelope:** Multi-table writes across user profiles, idea versions, dimension scores, verdicts, claims, and run traces run inside `async with db.transaction():`. All JSON endpoints conform to `{ status, success, message, data }`.

## Consequences

- **Positive:** 100% reproducible verdicts (`test_worked_example_from_project_pdf_section_5_4` matches Section 5.4 exactly), clean hot-tuning via ConfigMap, and zero unverified score arithmetic inside LLM prompts.
- **Trade-off:** Requires keeping `config/verdict_rules.yaml` aligned with database `rubric_bundle_version` / `engine_version` tags for cache key correctness.
