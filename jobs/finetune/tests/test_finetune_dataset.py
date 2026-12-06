"""Tests verifying M10t dataset class balance, zero leakage, masking, metrics & M10 GGUF hook."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from backend.scorer.schemas import ScoreRequestDTO
from backend.scorer.service import ScoringService
from backend.shared.config import PROJECT_ROOT, BaseServiceSettings
from backend.shared.schemas import (
    ComputeTier,
    DimensionName,
    EvidenceItem,
    GoalType,
    StudentProfile,
)

build_mod = importlib.import_module("jobs.finetune.01_build_dataset")
train_mod = importlib.import_module("jobs.finetune.02_train_qlora")
eval_mod = importlib.import_module("jobs.finetune.03_evaluate_3way")

DATA_DIR = PROJECT_ROOT / "jobs" / "finetune" / "data"


def _load(name: str) -> list[dict[str, Any]]:
    path = DATA_DIR / f"{name}.jsonl"
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def test_committed_datasets_strictly_balanced_and_leak_free() -> None:
    splits = {name: _load(name) for name in ("train", "val", "test")}
    excluded = build_mod._load_excluded_eval_titles()
    stats = build_mod.verify_and_summarize(splits, excluded)

    assert stats["splits"]["train"]["total_rows"] == 1080
    assert stats["splits"]["train"]["per_stratum_exact"] == 30
    assert stats["splits"]["val"]["total_rows"] == 216
    assert stats["splits"]["val"]["per_stratum_exact"] == 6
    assert stats["splits"]["test"]["total_rows"] == 216
    assert stats["splits"]["test"]["per_stratum_exact"] == 6
    assert stats["splits"]["test"]["hand_checked_rows"] == 216
    assert stats["splits"]["test"]["prompt_injection_rows"] >= 18
    assert stats["leakage_checks"]["train_val_idea_overlap"] == 0
    assert stats["leakage_checks"]["train_test_idea_overlap"] == 0
    assert stats["leakage_checks"]["val_test_idea_overlap"] == 0
    assert stats["leakage_checks"]["train_val_card_overlap"] == 0
    assert stats["leakage_checks"]["train_test_card_overlap"] == 0
    assert stats["leakage_checks"]["val_test_card_overlap"] == 0


def test_assistant_only_loss_masking_masks_prompt_and_keeps_json_target() -> None:
    class DummyTok:
        def __call__(self, txt: str, add_special_tokens: bool = False) -> dict[str, list[int]]:  # noqa: ARG002
            # Encode each whitespace token into a deterministic positive int id
            return {"input_ids": [idx + 10 for idx, _ in enumerate(txt.split())]}

    msgs = [
        {"role": "system", "content": "Score demand_pain 0-5."},
        {"role": "user", "content": "IDEA: SQL Tutor FEATURES: {}"},
        {"role": "assistant", "content": '{"score": 4.0, "confidence": 0.85}'},
    ]
    out = train_mod.tokenize_and_mask_example(DummyTok(), msgs, max_seq_length=128)
    prompt_len = len([x for x in out["labels"] if x == -100])
    target_tokens = [x for x in out["labels"] if x != -100]
    assert prompt_len > 0
    assert len(target_tokens) == 4
    assert len(out["input_ids"]) == len(out["labels"]) == len(out["attention_mask"])


def test_3way_evaluation_metrics_confusion_and_markdown_render() -> None:
    rows = [
        {
            "id": f"ex_{c}",
            "dimension": "demand_pain",
            "true_score": c,
            "expects_abstain": c == 0,
            "has_prompt_injection": c == 1,
            "first_try_valid_json": True,
            "valid_json": True,
            "pred_score": float(c),
            "pred_reason": "Exact match",
            "cited_count": 0 if c == 0 else 1,
            "real_cited_count": 0 if c == 0 else 1,
            "hallucinated_count": 0,
            "latency_ms": 15.0,
            "cost_usd": 0.0,
        }
        for c in range(6)
    ]
    res = eval_mod.compute_metrics_summary(model_label="AFTER: Fine-Tuned", records=rows)
    assert res["mae"] == 0.0
    assert res["exact_class_accuracy"] == 1.0
    assert res["macro_f1"] == 1.0
    assert res["valid_json_rate"] == 1.0
    assert res["real_evidence_citation_rate"] == 1.0
    assert res["abstention_accuracy"] == 1.0
    assert res["injection_resistance_rate"] == 1.0
    md = eval_mod.render_markdown_report([res])
    assert "6x6 Confusion Matrix" in md
    assert "Macro-F1" in md


@pytest.mark.asyncio
async def test_scorer_retries_bad_gguf_json_then_accepts_retry(tmp_path: Path) -> None:
    fake_gguf = tmp_path / "model.gguf"
    fake_gguf.write_bytes(b"GGUF")

    class FakeLlama:
        def __init__(self) -> None:
            self.temps: list[float] = []

        def create_chat_completion(
            self,
            messages: list[dict[str, str]],  # noqa: ARG002
            temperature: float,
            max_tokens: int,  # noqa: ARG002
        ) -> dict[str, Any]:
            self.temps.append(temperature)
            if len(self.temps) == 1:
                content = "INVALID_JSON"
            else:
                content = json.dumps(
                    {
                        "score": 4.0,
                        "confidence": 0.85,
                        "evidence_ids": ["card_1#c0"],
                        "reason": "Recovered cleanly on temperature=0.0 retry",
                    }
                )
            return {
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 25},
            }

    fake_llm = FakeLlama()
    cfg = BaseServiceSettings(
        llm_mock_mode=False,
        local_gguf_model_path=str(fake_gguf),
    )
    svc = ScoringService(settings=cfg)
    dto = ScoreRequestDTO(
        dimension=DimensionName.DEMAND_PAIN,
        idea_text="SQL query plan helper",
        profile=StudentProfile(
            user_id="u1",
            skills=["python"],
            hours_per_week=12,
            weeks_available=12,
            team_size=1,
            compute=ComputeTier.LAPTOP,
            goal=GoalType.PORTFOLIO,
        ),
        evidence=[
            EvidenceItem(
                evidence_id="card_1#c0",
                card_id="card_1",
                quote="Developers struggle reading slow query trees",
                source="hackernews",
                url="https://news.ycombinator.com/item?id=1",
                retrieved_at="2026-12-01",
            )
        ],
    )
    with patch("backend.scorer.service._load_gguf_model", return_value=fake_llm):
        out = await svc.score_dimension(dto)

    assert fake_llm.temps == [0.1, 0.0]
    assert out["retries"] == 1
    assert out["fallback_used"] is False
    assert out["dimension_score"]["score"] == 4.0
    assert out["dimension_score"]["model"] == "local-gguf:model.gguf"


@pytest.mark.asyncio
async def test_hosted_eval_resumes_from_checkpoint_and_adapts_on_429(tmp_path: Path) -> None:
    import httpx
    from backend.shared.llm_client import LLMCallResult

    ckpt = tmp_path / "hosted_cache.jsonl"
    row_cached = {
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "u1"},
            {"role": "assistant", "content": "{}"},
        ],
        "meta": {
            "id": "r1",
            "dimension": "demand_pain",
            "score_class": 4,
            "expects_abstain": False,
            "has_prompt_injection": False,
            "valid_evidence_ids": ["c1#0"],
        },
    }
    row_live = {
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "u2"},
            {"role": "assistant", "content": "{}"},
        ],
        "meta": {
            "id": "r2",
            "dimension": "competition",
            "score_class": 3,
            "expects_abstain": False,
            "has_prompt_injection": False,
            "valid_evidence_ids": ["c2#0"],
        },
    }
    eval_mod._append_hosted_checkpoint(
        ckpt,
        {
            "id": "r1",
            "dimension": "demand_pain",
            "true_score": 4,
            "expects_abstain": False,
            "has_prompt_injection": False,
            "first_try_valid_json": True,
            "valid_json": True,
            "pred_score": 4.0,
            "pred_reason": "cached",
            "cited_count": 1,
            "real_cited_count": 1,
            "hallucinated_count": 0,
            "latency_ms": 100.0,
            "cost_usd": 0.0001,
            "hosted_model": "gemini-3.5-flash-lite",
        },
    )

    attempts = {"count": 0}

    async def fake_single(*_args: Any, **_kwargs: Any) -> LLMCallResult:
        attempts["count"] += 1
        if attempts["count"] == 1:
            req = httpx.Request("POST", "https://example.com")
            resp = httpx.Response(
                429, headers={"retry-after": "0"}, text="rate limited", request=req
            )
            raise httpx.HTTPStatusError("429", request=req, response=resp)
        return LLMCallResult(
            text=json.dumps(
                {
                    "score": 3.0,
                    "confidence": 0.8,
                    "evidence_ids": ["c2#0"],
                    "reason": "Valid evidence match",
                }
            ),
            model="gemini-3.5-flash-lite",
            provider="gemini",
            tokens_in=300,
            tokens_out=50,
            cost_usd=0.00005,
            latency_ms=420.0,
        )

    with (
        patch.object(eval_mod, "_call_hosted_single_provider", side_effect=fake_single),
        patch.object(
            eval_mod,
            "get_settings",
            return_value=BaseServiceSettings(gemini_model="gemini-3.5-flash-lite"),
        ),
    ):
        summary = await eval_mod._evaluate_hosted_model(
            [row_cached, row_live],
            cache_path=ckpt,
            min_delay_sec=0.0,
            provider="gemini",
        )

    assert attempts["count"] == 2
    assert summary["model"] == "Hosted (gemini-3.5-flash-lite)"
    assert summary["total_examples"] == 2
    assert summary["exact_class_accuracy"] == 1.0
    assert len(eval_mod._load_hosted_checkpoint(ckpt)) == 2
