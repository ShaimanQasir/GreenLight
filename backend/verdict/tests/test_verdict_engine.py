"""Comprehensive unit and HTTP tests for M11 Deterministic Verdict Engine."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.shared.schemas import (
    ComputeTier,
    DimensionName,
    DimensionScore,
    GoalType,
    StudentProfile,
    VerdictType,
)
from backend.verdict.engine import DeterministicVerdictEngine
from backend.verdict.main import app
from backend.verdict.schemas import EvidenceGateMeta, VerdictRequest


def _make_profile(
    *,
    goal: GoalType = GoalType.PORTFOLIO,
    hours_per_week: float = 10.0,
    weeks_available: int = 12,
    team_size: int = 1,
) -> StudentProfile:
    return StudentProfile(
        user_id="u_1",
        skills=["python", "react"],
        hours_per_week=hours_per_week,
        weeks_available=weeks_available,
        team_size=team_size,
        compute=ComputeTier.LAPTOP,
        goal=goal,
        interests=["devtools"],
    )


def _make_scores(
    values: dict[DimensionName, float],
    confs: dict[DimensionName, float] | None = None,
) -> list[DimensionScore]:
    out: list[DimensionScore] = []
    for dim in DimensionName:
        c = 0.8 if confs is None else confs.get(dim, 0.8)
        out.append(
            DimensionScore(
                dimension=dim,
                score=values[dim],
                confidence=c,
                evidence_ids=["card_1#c0"],
                reason=f"Grounded score for {dim.value}",
                rubric_version=f"{dim.value}@v1",
                model="test",
            )
        )
    return out


def test_worked_example_from_project_pdf_section_5_4() -> None:
    """Verify Project.pdf Section 5.4 worked example numbers, sensitivity flip, and What-If."""
    engine = DeterministicVerdictEngine()
    req = VerdictRequest(
        idea_id="idea_worked",
        version=1,
        run_id="run_worked",
        profile=_make_profile(goal=GoalType.PORTFOLIO),
        scores=_make_scores(
            {
                DimensionName.DEMAND_PAIN: 3.5,
                DimensionName.COMPETITION: 2.0,
                DimensionName.DIFFERENTIATION: 3.0,
                DimensionName.FEASIBILITY: 4.0,
                DimensionName.RISK: 3.5,
                DimensionName.LEARNING: 4.5,
            }
        ),
        evidence_meta=EvidenceGateMeta(n_sources=5, n_platforms=3, estimated_hours=90.0),
    )
    res = engine.evaluate(req)
    assert res.score == 70.5
    assert res.verdict == VerdictType.GO
    assert res.stability.value == "BORDERLINE"
    assert res.sensitivity.runs == 14
    assert res.sensitivity.flipped >= 1

    feas_minus = next(
        r
        for r in res.sensitivity.flip_triggers
        if r.target_dimension == DimensionName.FEASIBILITY and r.perturbation == "weight_minus_20"
    )
    assert pytest.approx(feas_minus.perturbed_score, abs=0.1) == 69.9
    assert feas_minus.perturbed_verdict == VerdictType.PIVOT

    # Applying What-If: raise competition 2.0 -> 3.0 gives 73.5 and stays > 70
    comp_prop = next(
        p for p in res.what_would_make_go if p.target_dimension == DimensionName.COMPETITION
    )
    assert comp_prop.required_score == 3.0
    assert comp_prop.new_score == 73.5
    assert comp_prop.new_verdict == VerdictType.GO


def test_all_four_hard_gates() -> None:
    engine = DeterministicVerdictEngine()
    perfect_scores = _make_scores({d: 4.8 for d in DimensionName})

    # 1. Evidence gate fail (<3 sources or <2 platforms) -> INSUFFICIENT_EVIDENCE
    r_ev = engine.evaluate(
        VerdictRequest(
            idea_id="i1",
            run_id="r1",
            profile=_make_profile(),
            scores=perfect_scores,
            evidence_meta=EvidenceGateMeta(n_sources=2, n_platforms=1, estimated_hours=40),
        )
    )
    assert r_ev.verdict == VerdictType.INSUFFICIENT_EVIDENCE
    assert r_ev.gates["evidence"] == "fail"

    # 2. Feasibility gate fail (estimated hours > student available hours) -> NO-GO
    r_feas = engine.evaluate(
        VerdictRequest(
            idea_id="i2",
            run_id="r2",
            profile=_make_profile(hours_per_week=2, weeks_available=10, team_size=1),  # 20h
            scores=perfect_scores,
            evidence_meta=EvidenceGateMeta(n_sources=5, n_platforms=3, estimated_hours=150),
        )
    )
    assert r_feas.verdict == VerdictType.NO_GO
    assert "exceeds 20h" in (r_feas.insufficiency_reason or "")

    # 3. Risk gate fail -> NO-GO naming blocker
    r_risk = engine.evaluate(
        VerdictRequest(
            idea_id="i3",
            run_id="r3",
            profile=_make_profile(),
            scores=perfect_scores,
            evidence_meta=EvidenceGateMeta(
                n_sources=5,
                n_platforms=2,
                estimated_hours=40,
                legal_or_safety_blocker=True,
                blocker_name="HIPAA medical diagnosis liability",
            ),
        )
    )
    assert r_risk.verdict == VerdictType.NO_GO
    assert "HIPAA" in (r_risk.insufficiency_reason or "")

    # 4. Duplicate gate fail when differentiation < 3.0, pass when >= 3.0
    dup_low = _make_scores({**{d: 4.5 for d in DimensionName}, DimensionName.DIFFERENTIATION: 2.5})
    r_dup_fail = engine.evaluate(
        VerdictRequest(
            idea_id="i4",
            run_id="r4",
            profile=_make_profile(),
            scores=dup_low,
            evidence_meta=EvidenceGateMeta(
                n_sources=5,
                n_platforms=2,
                estimated_hours=40,
                same_user_clone=True,
                duplicate_card_id="card_todoist",
            ),
        )
    )
    assert r_dup_fail.verdict == VerdictType.NO_GO
    assert "card_todoist" in (r_dup_fail.insufficiency_reason or "")

    dup_ok = _make_scores({**{d: 4.5 for d in DimensionName}, DimensionName.DIFFERENTIATION: 3.0})
    r_dup_pass = engine.evaluate(
        VerdictRequest(
            idea_id="i4",
            run_id="r4b",
            profile=_make_profile(),
            scores=dup_ok,
            evidence_meta=EvidenceGateMeta(
                n_sources=5,
                n_platforms=2,
                estimated_hours=40,
                same_user_clone=True,
                duplicate_card_id="card_todoist",
            ),
        )
    )
    assert r_dup_pass.gates["duplicate"] == "pass"
    assert r_dup_pass.verdict == VerdictType.GO


def test_confidence_abstention_floor_and_challenge_caps() -> None:
    engine = DeterministicVerdictEngine()

    # Confidence < 0.5 -> INSUFFICIENT_EVIDENCE
    low_confs = {d: 0.3 for d in DimensionName}
    r_low_conf = engine.evaluate(
        VerdictRequest(
            idea_id="ic",
            run_id="rc",
            profile=_make_profile(),
            scores=_make_scores({d: 4.0 for d in DimensionName}, confs=low_confs),
            evidence_meta=EvidenceGateMeta(n_sources=3, n_platforms=2, estimated_hours=40),
        )
    )
    assert r_low_conf.confidence < 0.5
    assert r_low_conf.verdict == VerdictType.INSUFFICIENT_EVIDENCE

    # Floor breach on first 5 dims forces PIVOT even if weighted score >= 70
    r_floor = engine.evaluate(
        VerdictRequest(
            idea_id="if1",
            run_id="rf1",
            profile=_make_profile(),
            scores=_make_scores(
                {
                    DimensionName.DEMAND_PAIN: 4.5,
                    DimensionName.COMPETITION: 1.4,  # below 1.5 floor
                    DimensionName.DIFFERENTIATION: 4.5,
                    DimensionName.FEASIBILITY: 4.5,
                    DimensionName.RISK: 4.5,
                    DimensionName.LEARNING: 4.5,
                }
            ),
            evidence_meta=EvidenceGateMeta(n_sources=5, n_platforms=2, estimated_hours=40),
        )
    )
    assert r_floor.score >= 70.0
    assert r_floor.verdict == VerdictType.PIVOT

    # Learning (6th dimension) below 1.5 does NOT breach floor per Project.pdf 5.3
    r_learn_low = engine.evaluate(
        VerdictRequest(
            idea_id="if2",
            run_id="rf2",
            profile=_make_profile(goal=GoalType.STARTUP),
            scores=_make_scores(
                {
                    DimensionName.DEMAND_PAIN: 4.0,
                    DimensionName.COMPETITION: 4.0,
                    DimensionName.DIFFERENTIATION: 4.0,
                    DimensionName.FEASIBILITY: 4.0,
                    DimensionName.RISK: 4.0,
                    DimensionName.LEARNING: 1.0,
                }
            ),
            evidence_meta=EvidenceGateMeta(n_sources=5, n_platforms=2, estimated_hours=40),
        )
    )
    assert r_learn_low.verdict == VerdictType.GO

    # Challenge penalties: 3 accepted challenges capped at -1.0 score, -0.3 conf
    r_chal = engine.evaluate(
        VerdictRequest(
            idea_id="ich",
            run_id="rch",
            profile=_make_profile(),
            scores=_make_scores({d: 4.0 for d in DimensionName}),
            evidence_meta=EvidenceGateMeta(n_sources=5, n_platforms=2, estimated_hours=40),
            accepted_challenges={DimensionName.DEMAND_PAIN: 3},
        )
    )
    dp = next(s for s in r_chal.scores if s.dimension == DimensionName.DEMAND_PAIN)
    assert dp.score == 3.0
    assert dp.confidence == 0.5


def test_http_endpoints_return_unified_envelope() -> None:
    client = TestClient(app)
    payload = {
        "idea_id": "idea_api",
        "version": 1,
        "run_id": "run_api",
        "profile": _make_profile().model_dump(mode="json"),
        "scores": [
            s.model_dump(mode="json")
            for s in _make_scores(
                {
                    DimensionName.DEMAND_PAIN: 3.5,
                    DimensionName.COMPETITION: 2.0,
                    DimensionName.DIFFERENTIATION: 3.0,
                    DimensionName.FEASIBILITY: 4.0,
                    DimensionName.RISK: 3.5,
                    DimensionName.LEARNING: 4.5,
                }
            )
        ],
        "evidence_meta": {"n_sources": 5, "n_platforms": 2, "estimated_hours": 60.0},
    }

    r1 = client.post("/verdict", json=payload)
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["status"] == 200 and b1["success"] is True
    assert b1["data"]["verdict"] == "GO"
    assert b1["data"]["score"] == 70.5

    r2 = client.post(
        "/whatif",
        json={
            "verdict_input": payload,
            "apply_target_dimension": "competition",
            "apply_new_score": 3.0,
        },
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["success"] is True
    assert b2["data"]["applied_simulation"]["version"] == 2
    assert b2["data"]["applied_simulation"]["score"] == 73.5
    assert b2["data"]["applied_simulation"]["stability"] == "STABLE"

    r_bad = client.post("/verdict", json={"bad": "payload"})
    assert r_bad.status_code == 422
    assert r_bad.json()["success"] is False
    assert r_bad.json()["status"] == 422
