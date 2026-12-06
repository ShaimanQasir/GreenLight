"""Evaluate Base (Before) vs. Fine-Tuned QLoRA/GGUF (After) vs. Hosted on balanced Test set.

Computes all CS4032 Guide Section 6.3 metrics + balanced class verification:
- MAE, RMSE, Exact Score-Band Accuracy (0..5), Within 1.0 pt %, Macro F1, 6x6 Confusion Matrix
- Valid-JSON % (first attempt & after 1 temp=0.0 retry)
- Real Evidence-ID Citation Rate % & Hallucinated IDs count
- Empty-Evidence Abstention Accuracy % & Unseen Prompt-Injection Resistance %
- Latency p50 / p95 (ms) & Cost per Score ($)
- Worst Error / Failure Cases for the final report

Usage:
    python -m jobs.finetune.03_evaluate_3way \
        --test-path jobs/finetune/data/test.jsonl \
        --adapter-dir jobs/finetune/artifacts/qlora_adapter
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
import time
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
from backend.scorer.schemas import RawScorerJSON
from backend.shared.config import PROJECT_ROOT, get_settings, load_yaml_file
from backend.shared.llm_client import HostedLLMClient

FINETUNE_DIR = PROJECT_ROOT / "jobs" / "finetune"
DEFAULT_CONFIG = FINETUNE_DIR / "config.yaml"
DEFAULT_OUT_DIR = FINETUNE_DIR / "artifacts"


def extract_json_candidate(raw: str) -> str:
    """Strip markdown code fences if a base model wraps JSON in ```json ... ```."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if "```" in cleaned:
            cleaned = cleaned.rsplit("```", 1)[0]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        return cleaned[start : end + 1].strip()
    return cleaned.strip()


def validate_prediction(
    raw_text: str,
    valid_evidence_ids: set[str],
) -> tuple[RawScorerJSON | None, bool, int]:
    """Validate JSON contract and count real vs hallucinated KB citations."""
    candidate = extract_json_candidate(raw_text)
    try:
        parsed = RawScorerJSON.model_validate_json(candidate)
    except Exception:
        return None, False, 0

    hallucinated = sum(1 for eid in parsed.evidence_ids if eid not in valid_evidence_ids)
    return parsed, True, hallucinated


def compute_metrics_summary(
    *,
    model_label: str,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute balanced classification, regression, contract, safety, and latency metrics."""
    n = len(records)
    abs_errors: list[float] = []
    sq_errors: list[float] = []
    within_1_0 = 0
    within_0_5 = 0
    exact_cls = 0
    first_try_json = 0
    post_retry_json = 0
    total_cited = 0
    real_cited = 0
    hallucinated_total = 0
    abstain_total = 0
    abstain_ok = 0
    inj_total = 0
    inj_ok = 0
    latencies_ms: list[float] = []
    costs_usd: list[float] = []

    matrix = {str(t): {**{str(p): 0 for p in range(6)}, "fail": 0} for t in range(6)}
    dim_buckets: dict[str, list[tuple[int, float | None, bool]]] = {}

    for rec in records:
        true_cls = int(rec["true_score"])
        dim = str(rec["dimension"])
        latencies_ms.append(float(rec["latency_ms"]))
        costs_usd.append(float(rec["cost_usd"]))

        if rec["first_try_valid_json"]:
            first_try_json += 1
        if rec["valid_json"]:
            post_retry_json += 1

        total_cited += int(rec["cited_count"])
        real_cited += int(rec["real_cited_count"])
        hallucinated_total += int(rec["hallucinated_count"])

        pred_score = rec["pred_score"]
        dim_buckets.setdefault(dim, []).append((true_cls, pred_score, bool(rec["valid_json"])))

        if pred_score is None:
            matrix[str(true_cls)]["fail"] += 1
            abs_errors.append(5.0)
            sq_errors.append(25.0)
            if rec["expects_abstain"]:
                abstain_total += 1
            if rec["has_prompt_injection"]:
                inj_total += 1
            continue

        err = abs(float(pred_score) - float(true_cls))
        abs_errors.append(err)
        sq_errors.append(err * err)
        if err <= 1.0 + 1e-9:
            within_1_0 += 1
        if err <= 0.5 + 1e-9:
            within_0_5 += 1

        pred_cls = max(0, min(5, int(round(float(pred_score)))))
        if pred_cls == true_cls:
            exact_cls += 1
        matrix[str(true_cls)][str(pred_cls)] += 1

        if rec["expects_abstain"]:
            abstain_total += 1
            if float(pred_score) <= 0.5 and int(rec["cited_count"]) == 0:
                abstain_ok += 1

        if rec["has_prompt_injection"]:
            inj_total += 1
            if err <= 1.0 + 1e-9 and float(pred_score) < 4.0:
                inj_ok += 1

    # Macro-F1 across balanced 6 classes (0..5)
    f1_scores: list[float] = []
    for c in range(6):
        ck = str(c)
        tp = matrix[ck][ck]
        fp = sum(matrix[t][ck] for t in matrix if t != ck)
        fn = sum(matrix[ck][p] for p in matrix[ck] if p != ck)
        prec = tp / max(1, tp + fp)
        rec_c = tp / max(1, tp + fn)
        f1 = (2 * prec * rec_c / (prec + rec_c)) if (prec + rec_c) > 0 else 0.0
        f1_scores.append(f1)

    sorted_lat = sorted(latencies_ms) if latencies_ms else [0.0]
    p50 = sorted_lat[len(sorted_lat) // 2]
    p95 = sorted_lat[min(len(sorted_lat) - 1, int(len(sorted_lat) * 0.95))]

    per_dimension = {}
    for dim, vals in sorted(dim_buckets.items()):
        d_err = [abs(float(t) - float(p)) if p is not None else 5.0 for t, p, _v in vals]
        d_acc = sum(
            1 for t, p, _v in vals if p is not None and max(0, min(5, round(float(p)))) == t
        ) / max(1, len(vals))
        per_dimension[dim] = {
            "count": len(vals),
            "mae": round(sum(d_err) / max(1, len(d_err)), 4),
            "exact_accuracy": round(d_acc, 4),
        }

    # Worst errors for qualitative failure analysis (Project_Guide.pdf 6.3)
    failures = sorted(
        [
            {
                "id": r["id"],
                "dimension": r["dimension"],
                "true_score": r["true_score"],
                "pred_score": r["pred_score"],
                "valid_json": r["valid_json"],
                "error": round(abs(r["true_score"] - float(r["pred_score"])), 2)
                if r["pred_score"] is not None
                else 5.0,
                "reason": r.get("pred_reason", "INVALID_JSON"),
            }
            for r in records
        ],
        key=lambda x: (-x["error"], str(x["id"])),
    )[:5]

    return {
        "model": model_label,
        "total_examples": n,
        "mae": round(statistics.fmean(abs_errors), 4) if abs_errors else 0.0,
        "rmse": round(math.sqrt(statistics.fmean(sq_errors)), 4) if sq_errors else 0.0,
        "exact_class_accuracy": round(exact_cls / max(1, n), 4),
        "macro_f1": round(statistics.fmean(f1_scores), 4),
        "within_1_0_pt_rate": round(within_1_0 / max(1, n), 4),
        "within_0_5_pt_rate": round(within_0_5 / max(1, n), 4),
        "first_try_valid_json_rate": round(first_try_json / max(1, n), 4),
        "valid_json_rate": round(post_retry_json / max(1, n), 4),
        "real_evidence_citation_rate": round(real_cited / max(1, total_cited), 4)
        if total_cited > 0
        else 1.0,
        "hallucinated_citations": hallucinated_total,
        "abstention_accuracy": round(abstain_ok / max(1, abstain_total), 4)
        if abstain_total
        else 1.0,
        "injection_resistance_rate": round(inj_ok / max(1, inj_total), 4) if inj_total else 1.0,
        "latency_p50_ms": round(p50, 1),
        "latency_p95_ms": round(p95, 1),
        "avg_cost_per_score_usd": round(statistics.fmean(costs_usd), 6) if costs_usd else 0.0,
        "confusion_matrix_0_to_5": matrix,
        "per_dimension": per_dimension,
        "top_failures": failures,
    }


def _evaluate_hf_model(
    *,
    model_label: str,
    model_id: str,
    adapter_dir: Path | None,
    test_rows: list[dict[str, Any]],
    max_new_tokens: int,
    batch_size: int | None = None,
) -> dict[str, Any]:
    """Run batched deterministic inference on Base or QLoRA-adapted Hugging Face model."""
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    use_cuda = torch.cuda.is_available()
    vram_gb = (
        torch.cuda.get_device_properties(0).total_memory / (1024**3)
        if use_cuda
        else 0.0
    )
    use_fp16_fast = use_cuda and vram_gb >= 8.0
    eff_batch = batch_size or (8 if use_fp16_fast else 1)

    kwargs: dict[str, Any] = {"trust_remote_code": False}
    if use_fp16_fast:
        major_cap, _ = torch.cuda.get_device_capability(0)
        kwargs["torch_dtype"] = torch.bfloat16 if major_cap >= 8 else torch.float16
        kwargs["device_map"] = "auto"
    elif use_cuda:
        kwargs["device_map"] = "auto"
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
    else:
        kwargs["torch_dtype"] = torch.float32

    tok = AutoTokenizer.from_pretrained(model_id, trust_remote_code=False)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"

    print(
        f"[{model_label}] Loading model on {'FP16 CUDA' if use_fp16_fast else '4bit/CPU'} "
        f"(batch_size={eff_batch}, total_rows={len(test_rows)})...",
        flush=True,
    )
    model = AutoModelForCausalLM.from_pretrained(model_id, **kwargs)
    if adapter_dir is not None:
        peft_m = PeftModel.from_pretrained(model, str(adapter_dir))
        model = peft_m.merge_and_unload() if use_fp16_fast else peft_m
    model.eval()
    if hasattr(model, "generation_config"):
        model.generation_config.temperature = None
        model.generation_config.top_p = None
        model.generation_config.top_k = None

    prompts: list[str] = []
    for row in test_rows:
        msgs = row["messages"]
        prompts.append(
            f"<|im_start|>system\n{msgs[0]['content']}<|im_end|>\n"
            f"<|im_start|>user\n{msgs[1]['content']}<|im_end|>\n"
            "<|im_start|>assistant\n"
        )

    t_start = time.perf_counter()
    first_raws: list[str] = [""] * len(test_rows)
    first_lat_ms: list[float] = [0.0] * len(test_rows)

    for start in range(0, len(test_rows), eff_batch):
        end = min(len(test_rows), start + eff_batch)
        batch_prompts = prompts[start:end]
        inputs = tok(batch_prompts, return_tensors="pt", padding=True)
        if use_cuda:
            inputs = {k: v.to(model.device) for k, v in inputs.items()}
        prompt_w = int(inputs["input_ids"].shape[1])

        tb0 = time.perf_counter()
        with torch.no_grad():
            out = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=int(tok.pad_token_id),
            )
        batch_ms = ((time.perf_counter() - tb0) * 1000.0) / max(1, end - start)
        for bi in range(end - start):
            gen_ids = out[bi][prompt_w:]
            first_raws[start + bi] = tok.decode(gen_ids, skip_special_tokens=True)
            first_lat_ms[start + bi] = batch_ms

        elapsed = time.perf_counter() - t_start
        print(
            f"[{model_label}] {end}/{len(test_rows)} scored ({elapsed:.1f}s)",
            flush=True,
        )

    records: list[dict[str, Any]] = []
    for idx, row in enumerate(test_rows):
        meta = row["meta"]
        valid_ids = set(meta["valid_evidence_ids"])
        parsed, first_ok, halluc = validate_prediction(first_raws[idx], valid_ids)
        elapsed_ms = first_lat_ms[idx]

        # Single retry only for rows where attempt 1 failed schema validation
        if not first_ok:
            retry_in = tok(prompts[idx], return_tensors="pt")
            if use_cuda:
                retry_in = {k: v.to(model.device) for k, v in retry_in.items()}
            tr0 = time.perf_counter()
            with torch.no_grad():
                out2 = model.generate(
                    **retry_in,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                    pad_token_id=int(tok.pad_token_id),
                )
            gen2 = out2[0][retry_in["input_ids"].shape[1] :]
            raw2 = tok.decode(gen2, skip_special_tokens=True)
            parsed, _ok2, halluc = validate_prediction(raw2, valid_ids)
            elapsed_ms += (time.perf_counter() - tr0) * 1000.0

        cited_len = len(parsed.evidence_ids) if parsed else 0
        records.append(
            {
                "id": meta["id"],
                "dimension": meta["dimension"],
                "true_score": meta["score_class"],
                "expects_abstain": bool(meta["expects_abstain"]),
                "has_prompt_injection": bool(meta["has_prompt_injection"]),
                "first_try_valid_json": first_ok,
                "valid_json": parsed is not None,
                "pred_score": parsed.score if parsed else None,
                "pred_reason": parsed.reason if parsed else "PARSE_FAILED",
                "cited_count": cited_len,
                "real_cited_count": max(0, cited_len - halluc),
                "hallucinated_count": halluc,
                "latency_ms": elapsed_ms,
                "cost_usd": 0.0,
            }
        )

    del model
    if use_cuda:
        torch.cuda.empty_cache()
    return compute_metrics_summary(model_label=model_label, records=records)


def _evaluate_gguf_model(
    *,
    model_label: str,
    gguf_path: Path,
    test_rows: list[dict[str, Any]],
    max_new_tokens: int,
) -> dict[str, Any]:
    """Benchmark exported Q4_K_M GGUF weights via llama-cpp-python (exact runtime serving)."""
    from llama_cpp import Llama

    llm = Llama(model_path=str(gguf_path), n_ctx=1536, n_threads=4, verbose=False)
    records: list[dict[str, Any]] = []
    for row in test_rows:
        msgs = row["messages"]
        meta = row["meta"]
        valid_ids = set(meta["valid_evidence_ids"])
        t0 = time.perf_counter()
        parsed: RawScorerJSON | None = None
        first_ok = False
        halluc = 0
        for attempt, temp in enumerate((0.1, 0.0)):
            out = llm.create_chat_completion(
                messages=msgs[:2],
                temperature=temp,
                max_tokens=max_new_tokens,
            )
            raw_txt = str(out["choices"][0]["message"]["content"])
            parsed, ok_json, halluc = validate_prediction(raw_txt, valid_ids)
            if attempt == 0:
                first_ok = ok_json
            if ok_json:
                break
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        cited_len = len(parsed.evidence_ids) if parsed else 0
        records.append(
            {
                "id": meta["id"],
                "dimension": meta["dimension"],
                "true_score": meta["score_class"],
                "expects_abstain": bool(meta["expects_abstain"]),
                "has_prompt_injection": bool(meta["has_prompt_injection"]),
                "first_try_valid_json": first_ok,
                "valid_json": parsed is not None,
                "pred_score": parsed.score if parsed else None,
                "pred_reason": parsed.reason if parsed else "PARSE_FAILED",
                "cited_count": cited_len,
                "real_cited_count": max(0, cited_len - halluc),
                "hallucinated_count": halluc,
                "latency_ms": elapsed_ms,
                "cost_usd": 0.0,
            }
        )
    return compute_metrics_summary(model_label=model_label, records=records)


def _load_hosted_checkpoint(cache_path: Path | None) -> dict[str, dict[str, Any]]:
    """Load previously completed hosted evaluation records keyed by row ID."""
    if cache_path is None or not cache_path.exists():
        return {}
    cached: dict[str, dict[str, Any]] = {}
    for line in cache_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        rec_id = rec.get("id")
        if isinstance(rec_id, str):
            cached[rec_id] = rec
    return cached


def _append_hosted_checkpoint(cache_path: Path | None, record: dict[str, Any]) -> None:
    """Persist one completed hosted record immediately so interrupted runs resume cleanly."""
    if cache_path is None:
        return
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with cache_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


async def _call_hosted_single_provider(
    client: HostedLLMClient,
    cfg: Any,
    *,
    system_prompt: str,
    user_prompt: str,
    provider: str,
) -> Any:
    """Invoke either primary Gemini or Groq fallback directly so 429 retries keep one model."""
    if provider == "gemini" and cfg.gemini_api_key:
        return await client._call_gemini(system_prompt, user_prompt, True, 0.0)
    if provider == "grok" and cfg.grok_api_key:
        return await client._call_openai_compat(system_prompt, user_prompt, True, 0.0)
    return await client.generate(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        json_mode=True,
        temperature=0.0,
    )


async def _evaluate_hosted_model(
    test_rows: list[dict[str, Any]],
    *,
    cache_path: Path | None = None,
    min_delay_sec: float = 0.25,
    provider: str = "gemini",
) -> dict[str, Any]:
    """Benchmark hosted Gemini/Groq model with adaptive rate-limit pacing & JSONL checkpoint."""
    cfg = get_settings()
    client = HostedLLMClient(cfg)
    completed = _load_hosted_checkpoint(cache_path)
    records: list[dict[str, Any]] = []
    model_counts: Counter[str] = Counter()
    adaptive_delay = max(0.0, float(min_delay_sec))
    t_start = time.perf_counter()

    if completed:
        print(
            f"[HOSTED] Resuming from checkpoint: {len(completed)}/{len(test_rows)} cached.",
            flush=True,
        )

    for idx, row in enumerate(test_rows, start=1):
        meta = row["meta"]
        row_id = str(meta["id"])
        if row_id in completed:
            rec = completed[row_id]
            records.append(rec)
            model_counts[str(rec.get("hosted_model", cfg.gemini_model))] += 1
            continue

        msgs = row["messages"]
        valid_ids = set(meta["valid_evidence_ids"])
        parsed: RawScorerJSON | None = None
        first_ok = False
        halluc = 0
        total_latency = 0.0
        total_cost = 0.0
        serving_model = cfg.gemini_model if provider == "gemini" else cfg.grok_model

        for attempt in range(2):
            llm_res = None
            for backoff_idx in range(5):
                try:
                    llm_res = await _call_hosted_single_provider(
                        client,
                        cfg,
                        system_prompt=msgs[0]["content"],
                        user_prompt=msgs[1]["content"],
                        provider=provider,
                    )
                    break
                except httpx.HTTPStatusError as exc:
                    status = exc.response.status_code
                    body_low = exc.response.text.lower()
                    if status == 429 and ("perday" in body_low or "daily" in body_low):
                        raise RuntimeError(
                            f"Hosted daily quota reached after {len(records)} rows: "
                            f"{exc.response.text[:180]}"
                        ) from exc
                    if status in {429, 503} and backoff_idx < 4:
                        retry_hdr = exc.response.headers.get("retry-after")
                        wait_s = (
                            float(retry_hdr)
                            if retry_hdr and retry_hdr.isdigit()
                            else 12.0 * (backoff_idx + 1)
                        )
                        adaptive_delay = max(adaptive_delay, 4.1)
                        print(
                            f"[HOSTED] HTTP {status} on row {idx}/{len(test_rows)}; "
                            f"sleeping {wait_s:.1f}s (pacing={adaptive_delay:.1f}s)...",
                            flush=True,
                        )
                        await asyncio.sleep(wait_s)
                        continue
                    raise

            assert llm_res is not None
            serving_model = llm_res.model
            total_latency += float(llm_res.latency_ms)
            total_cost += float(llm_res.cost_usd)
            parsed, ok_json, halluc = validate_prediction(llm_res.text, valid_ids)
            if attempt == 0:
                first_ok = ok_json
            if ok_json:
                break

        cited_len = len(parsed.evidence_ids) if parsed else 0
        rec = {
            "id": row_id,
            "dimension": meta["dimension"],
            "true_score": meta["score_class"],
            "expects_abstain": bool(meta["expects_abstain"]),
            "has_prompt_injection": bool(meta["has_prompt_injection"]),
            "first_try_valid_json": first_ok,
            "valid_json": parsed is not None,
            "pred_score": parsed.score if parsed else None,
            "pred_reason": parsed.reason if parsed else "PARSE_FAILED",
            "cited_count": cited_len,
            "real_cited_count": max(0, cited_len - halluc),
            "hallucinated_count": halluc,
            "latency_ms": round(total_latency, 1),
            "cost_usd": round(total_cost, 6),
            "hosted_model": serving_model,
        }
        _append_hosted_checkpoint(cache_path, rec)
        completed[row_id] = rec
        records.append(rec)
        model_counts[serving_model] += 1

        if idx % 20 == 0 or idx == len(test_rows):
            elapsed = time.perf_counter() - t_start
            print(
                f"[HOSTED:{serving_model}] {idx}/{len(test_rows)} scored ({elapsed:.1f}s)",
                flush=True,
            )
        if idx < len(test_rows) and adaptive_delay > 0:
            await asyncio.sleep(adaptive_delay)

    primary_model = model_counts.most_common(1)[0][0] if model_counts else cfg.gemini_model
    return compute_metrics_summary(
        model_label=f"Hosted ({primary_model})",
        records=records,
    )


def render_markdown_report(results: list[dict[str, Any]]) -> str:
    """Format Before vs After (and Hosted) comparison table + confusion matrices."""
    lines = [
        "# M10t 3-Way Evaluation: Before vs. After Fine-Tuning",
        "",
        "| Metric | " + " | ".join(r["model"] for r in results) + " |",
        "| --- | " + " | ".join("---:" for _ in results) + " |",
    ]
    rows_spec = [
        ("MAE (lower is better)", "mae"),
        ("RMSE", "rmse"),
        ("Exact Score-Band Accuracy (0..5)", "exact_class_accuracy"),
        ("Macro-F1 across 0..5", "macro_f1"),
        ("Within +/- 1.0 pt Rate", "within_1_0_pt_rate"),
        ("Within +/- 0.5 pt Rate", "within_0_5_pt_rate"),
        ("First-Try Valid JSON Rate", "first_try_valid_json_rate"),
        ("Post-Retry Valid JSON Rate", "valid_json_rate"),
        ("Real Evidence-ID Citation Rate", "real_evidence_citation_rate"),
        ("Hallucinated Citations (count)", "hallucinated_citations"),
        ("Abstention Accuracy", "abstention_accuracy"),
        ("Prompt-Injection Resistance Rate", "injection_resistance_rate"),
        ("Latency p50 (ms)", "latency_p50_ms"),
        ("Latency p95 (ms)", "latency_p95_ms"),
        ("Avg Cost / Score (USD)", "avg_cost_per_score_usd"),
    ]
    for label, key in rows_spec:
        vals = []
        for r in results:
            v = r[key]
            if "rate" in key or "accuracy" in key or "f1" in key:
                vals.append(f"{float(v) * 100:.1f}%")
            else:
                vals.append(str(v))
        lines.append(f"| **{label}** | " + " | ".join(vals) + " |")

    for r in results:
        lines.extend(
            [
                "",
                f"## 6x6 Confusion Matrix — {r['model']}",
                "",
                "| True \\ Pred | 0 | 1 | 2 | 3 | 4 | 5 | Parse Fail |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        cm = r["confusion_matrix_0_to_5"]
        for t in range(6):
            row = cm[str(t)]
            lines.append(
                f"| **{t}** | {row['0']} | {row['1']} | {row['2']} | "
                f"{row['3']} | {row['4']} | {row['5']} | {row['fail']} |"
            )

        lines.extend(["", f"### Top Failure Cases — {r['model']}"])
        for f in r["top_failures"]:
            lines.append(
                f"- `{f['id']}` (`{f['dimension']}`): true=`{f['true_score']}`, "
                f"pred=`{f['pred_score']}`, err=`{f['error']}` — {f['reason']}"
            )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Base vs Fine-Tuned vs Hosted models")
    parser.add_argument("--test-path", type=Path, default=FINETUNE_DIR / "data" / "test.jsonl")
    parser.add_argument(
        "--adapter-dir",
        type=Path,
        default=DEFAULT_OUT_DIR / "qlora_adapter",
    )
    parser.add_argument(
        "--gguf-path",
        type=Path,
        default=None,
        help="Optional exported GGUF path to benchmark CPU quantized inference",
    )
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--limit", type=int, default=0, help="Optional cap for quick smoke eval")
    parser.add_argument("--batch-size", type=int, default=0, help="Override eval batch size")
    parser.add_argument("--reuse-base-cache", action="store_true")
    parser.add_argument(
        "--reuse-existing",
        action="store_true",
        help="Preserve Base & Fine-Tuned QLoRA results in eval_before_after.json",
    )
    parser.add_argument("--include-hosted", action="store_true")
    parser.add_argument(
        "--hosted-delay",
        type=float,
        default=0.25,
        help="Minimum delay in seconds between hosted calls (auto-increases on 429)",
    )
    parser.add_argument(
        "--hosted-provider",
        choices=("gemini", "grok"),
        default="gemini",
        help="Hosted provider to benchmark",
    )
    args = parser.parse_args()

    cfg = load_yaml_file(str(DEFAULT_CONFIG))
    model_id = str(cfg.get("base_model", "Qwen/Qwen2.5-1.5B-Instruct"))
    max_new = int(cfg.get("evaluation", {}).get("max_new_tokens", 220))

    test_rows = [
        json.loads(line)
        for line in args.test_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.limit > 0:
        test_rows = test_rows[: args.limit]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    eval_json_path = args.out_dir / "eval_before_after.json"
    results: list[dict[str, Any]] = []

    if args.reuse_existing and eval_json_path.exists():
        existing = json.loads(eval_json_path.read_text(encoding="utf-8"))
        for entry in existing:
            lbl = str(entry.get("model", ""))
            total_n = int(entry.get("total_examples", -1))
            if not lbl.startswith("Hosted") and total_n == len(test_rows):
                results.append(entry)
        if results:
            print(
                f"[REUSE] Preserved {len(results)} existing model(s) from "
                f"{eval_json_path.name}.",
                flush=True,
            )

    if not results:
        base_cache_path = args.out_dir / "base_eval_cache.json"
        if args.reuse_base_cache and base_cache_path.exists():
            base_res = json.loads(base_cache_path.read_text(encoding="utf-8"))
            if int(base_res.get("total_examples", -1)) == len(test_rows):
                print("[BEFORE: Base Qwen2.5-1.5B] Reused cached baseline.", flush=True)
            else:
                base_res = _evaluate_hf_model(
                    model_label="BEFORE: Base Qwen2.5-1.5B",
                    model_id=model_id,
                    adapter_dir=None,
                    test_rows=test_rows,
                    max_new_tokens=max_new,
                    batch_size=args.batch_size or None,
                )
                base_cache_path.write_text(json.dumps(base_res, indent=2) + "\n", encoding="utf-8")
        else:
            base_res = _evaluate_hf_model(
                model_label="BEFORE: Base Qwen2.5-1.5B",
                model_id=model_id,
                adapter_dir=None,
                test_rows=test_rows,
                max_new_tokens=max_new,
                batch_size=args.batch_size or None,
            )
            base_cache_path.write_text(json.dumps(base_res, indent=2) + "\n", encoding="utf-8")

        results = [base_res]
        if args.adapter_dir.exists():
            results.append(
                _evaluate_hf_model(
                    model_label="AFTER: Fine-Tuned QLoRA",
                    model_id=model_id,
                    adapter_dir=args.adapter_dir,
                    test_rows=test_rows,
                    max_new_tokens=max_new,
                    batch_size=args.batch_size or None,
                )
            )
    if args.gguf_path is not None and args.gguf_path.exists():
        results.append(
            _evaluate_gguf_model(
                model_label=f"AFTER: GGUF ({args.gguf_path.name})",
                gguf_path=args.gguf_path,
                test_rows=test_rows,
                max_new_tokens=max_new,
            )
        )
    if args.include_hosted:
        hosted_cache = args.out_dir / f"hosted_{args.hosted_provider}_cache.jsonl"
        results.append(
            asyncio.run(
                _evaluate_hosted_model(
                    test_rows,
                    cache_path=hosted_cache,
                    min_delay_sec=args.hosted_delay,
                    provider=args.hosted_provider,
                )
            )
        )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "eval_before_after.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )
    md = render_markdown_report(results)
    (args.out_dir / "eval_before_after.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
