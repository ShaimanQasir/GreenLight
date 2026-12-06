# DDR-04: Fine-Tuned Small Language Model (`M10` / `M10t`) & 3-Way Evaluation

- **Status:** Accepted
- **Date:** 2026-12-04 (3-Way Hosted Benchmark completed 2026-12-06)
- **Modules Affected:** `M9` (`backend/validators/`), `M10` (`backend/scorer/`), `M10t` (`jobs/finetune/`), `eval/`, `frontend/src/pages/InsightsWorkspaceView.tsx`

## Context

Relying exclusively on hosted LLMs (`Gemini` / `Groq`) for all 6 rubric dimensions on every concept evaluation introduces per-token API spend, `429` burst rate limits, higher median latency (`~1.16s`), and inconsistent JSON/confidence adherence (e.g., returning `confidence: 4` on `[0, 1]` fields). Conversely, an unfine-tuned small local model (`Qwen2.5-1.5B-Instruct`) fails JSON schema validation on over half of attempts (`46.3%` first-try valid JSON) and hallucinates KB citations.

## Options Considered

1. **Hosted LLM only (`Gemini -> Groq`):** Zero training effort, but costs `$0.000088`/score, hits free-tier RPM limits (`429`), and failed `RawScorerJSON` contract validation on `25` `demand_pain` test items (`84.7%` first-try valid JSON).
2. **Unfine-tuned small local SLM (`Base Qwen2.5-1.5B`):** Zero API cost, but unacceptable contract failure (`46.3%` first-try JSON), `22` hallucinated citations, and weak prompt-injection resistance (`26.7%`).
3. **QLoRA Fine-Tuned `Qwen2.5-1.5B-Instruct` -> Quantized `Q4_K_M` GGUF (`M10t`) with Hosted Fallback:** Train on a leak-free, 36-stratum balanced dataset (`1,080` train / `216` val / `216` hand-checked test), serve locally on CPU via `llama-cpp-python`, validate strictly with `RawScorerJSON` (+1 retry), and fall back to Gemini -> Groq on parse failure or empty local model path.

## Decision

Adopted **Option 3**. Trained 6-epoch 4-bit NF4 QLoRA (`rank=16, alpha=32`, assistant-only `-100` loss masking) on Colab T4, exported `qwen2.5-1.5b-greenlight-q4_k_m.gguf` (`~940 MB`, excluded from Git via `.gitignore`), and ran a full 3-way evaluation across all `216` held-out test scenarios (`jobs/finetune/03_evaluate_3way.py`).

## Why (Measured 3-Way Results on 216 Hand-Checked Examples)

- **Schema & Grounding:** First-try Valid JSON improved `46.3%` (Base) and `84.7%` (`gemini-3.5-flash-lite`) to **`100.0%`** (Fine-Tuned QLoRA); hallucinated citations dropped `22 -> 0`.
- **Rubric Alignment & Safety:** MAE dropped `2.8935 -> 0.0185` (vs `0.875` Hosted), Exact Score Accuracy hit **`99.1%`** (vs `26.4%` Base, `61.1%` Hosted), and prompt-injection resistance rose `26.7% -> 96.7%` (vs `90.0%` Hosted).
- **Speed & Cost:** Latency `p50` dropped `2639.8 ms -> 460.5 ms` on GPU eval (vs `1158.3 ms` Hosted) at `$0.0` marginal cost/score (`test_0027_demand_pain` retained and documented as a known failure case where the model predicted `5.0` vs true `2.0`).

## Cost & Trade-off

- One extra local model container footprint (`~537 MB` image + `~940 MB` GGUF volume) and ~63 minutes T4 training time; CPU GGUF inference requires serializing concurrent calls (`asyncio.Semaphore(1)`) inside `m10-scorer` to avoid CPU thread contention.

## AI Use

Dataset schema scaffold, Colab trainer script, and adaptive `429` checkpoint harness were drafted with an AI coding assistant; human verified zero train/val/test card & idea leakage (`test_finetune_dataset.py`), inspected the 3-way confusion matrices and `test_0027_demand_pain` failure case, and executed the Colab T4 & live `gemini-3.5-flash-lite` runs.
