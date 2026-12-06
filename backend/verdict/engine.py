"""Pure deterministic M11 Verdict Engine (no LLM calls)."""

from __future__ import annotations

from copy import deepcopy

from backend.shared.schemas import (
    DimensionName,
    DimensionScore,
    HardGateResult,
    SensitivityRunDetail,
    SensitivitySummary,
    StabilityType,
    VerdictResult,
    VerdictType,
    WhatIfProposal,
)
from backend.verdict.rules_loader import VerdictRulesConfig, load_verdict_rules
from backend.verdict.schemas import VerdictRequest

DIMENSION_ACTION_HINTS: dict[DimensionName, str] = {
    DimensionName.DEMAND_PAIN: "Target a sharper workflow bottleneck backed by user pain",
    DimensionName.COMPETITION: "Narrow to a less crowded developer/vertical sub-segment",
    DimensionName.DIFFERENTIATION: "Add a clear architectural wedge incumbents miss",
    DimensionName.FEASIBILITY: (
        "Trim secondary scope so build fits inside available hours & compute"
    ),
    DimensionName.RISK: "Replace risky scraping/PII dependencies with official read-only APIs",
    DimensionName.LEARNING: "Adopt core target stack components that strengthen portfolio depth",
}


class DeterministicVerdictEngine:
    """Evaluates hard gates, weighted scores, confidence, 14-run sensitivity, and What-Ifs."""

    def __init__(self, rules: VerdictRulesConfig | None = None) -> None:
        self.rules = rules or load_verdict_rules()

    def evaluate(self, req: VerdictRequest) -> VerdictResult:
        """Execute deterministic verdict decision flow (Project.pdf Section 5)."""
        adjusted_scores = self._apply_challenges(req.scores, req.accepted_challenges)
        score_map = {s.dimension: s for s in adjusted_scores}
        if len(score_map) != 6:
            raise ValueError("Exactly 6 unique dimensions are required")

        weights = dict(self.rules.presets[req.profile.goal])
        gate_details = self._evaluate_gates(req, score_map)
        gates_status = {g.gate: ("pass" if g.passed else "fail") for g in gate_details}

        confidence = self._compute_confidence(adjusted_scores, req.evidence_meta.n_sources)

        first_failed = next((g for g in gate_details if not g.passed), None)
        if first_failed is not None:
            return VerdictResult(
                idea_id=req.idea_id,
                version=req.version,
                run_id=req.run_id,
                verdict=first_failed.failure_verdict or VerdictType.NO_GO,
                stability=StabilityType.STABLE,
                score=0.0,
                confidence=confidence,
                gates=gates_status,
                gate_details=gate_details,
                weights={k.value: v for k, v in weights.items()},
                thresholds={
                    "T_go": self.rules.t_go,
                    "T_no": self.rules.t_no,
                    "floor": self.rules.floor,
                },
                scores=adjusted_scores,
                weakest_dimension=self._find_weakest(score_map),
                insufficiency_reason=first_failed.reason,
                what_would_make_go=[],
                sensitivity=SensitivitySummary(runs=0, flipped=0, flip_triggers=[]),
                versions=self._versions_meta(),
            )

        weighted_score = self._compute_weighted_score(score_map, weights)

        if confidence < self.rules.min_confidence:
            return VerdictResult(
                idea_id=req.idea_id,
                version=req.version,
                run_id=req.run_id,
                verdict=VerdictType.INSUFFICIENT_EVIDENCE,
                stability=StabilityType.STABLE,
                score=weighted_score,
                confidence=confidence,
                gates=gates_status,
                gate_details=gate_details,
                weights={k.value: v for k, v in weights.items()},
                thresholds={
                    "T_go": self.rules.t_go,
                    "T_no": self.rules.t_no,
                    "floor": self.rules.floor,
                },
                scores=adjusted_scores,
                weakest_dimension=self._find_weakest(score_map),
                insufficiency_reason=(
                    f"Confidence {confidence:.2f} below {self.rules.min_confidence:.2f}; "
                    "abstaining instead of guessing"
                ),
                what_would_make_go=[],
                sensitivity=SensitivitySummary(runs=0, flipped=0, flip_triggers=[]),
                versions=self._versions_meta(),
            )

        raw_vals = {d: s.score for d, s in score_map.items()}
        verdict = self._classify(weighted_score, raw_vals)
        weakest = self._find_weakest(score_map)
        sensitivity = self._run_sensitivity(verdict, score_map, weights)
        stability = (
            StabilityType.BORDERLINE if sensitivity.flipped > 0 else StabilityType.STABLE
        )

        what_ifs: list[WhatIfProposal] = []
        if verdict != VerdictType.GO or stability == StabilityType.BORDERLINE:
            what_ifs = self.solve_what_if(score_map, weights, verdict)

        return VerdictResult(
            idea_id=req.idea_id,
            version=req.version,
            run_id=req.run_id,
            verdict=verdict,
            stability=stability,
            score=weighted_score,
            confidence=confidence,
            gates=gates_status,
            gate_details=gate_details,
            weights={k.value: v for k, v in weights.items()},
            thresholds={
                "T_go": self.rules.t_go,
                "T_no": self.rules.t_no,
                "floor": self.rules.floor,
            },
            scores=adjusted_scores,
            weakest_dimension=weakest,
            insufficiency_reason=None,
            what_would_make_go=what_ifs,
            sensitivity=sensitivity,
            versions=self._versions_meta(),
        )

    def _apply_challenges(
        self,
        scores: list[DimensionScore],
        accepted_challenges: dict[DimensionName, int],
    ) -> list[DimensionScore]:
        updated: list[DimensionScore] = []
        for item in scores:
            count = max(0, accepted_challenges.get(item.dimension, 0))
            if count == 0:
                updated.append(item.model_copy())
                continue
            penalty = min(
                self.rules.max_penalty_per_dimension,
                count * self.rules.penalty_per_objection,
            )
            conf_pen = count * self.rules.confidence_penalty
            copy = item.model_copy()
            copy.score = round(max(0.0, item.score - penalty), 2)
            copy.confidence = round(max(0.0, item.confidence - conf_pen), 3)
            updated.append(copy)
        return updated

    def _evaluate_gates(
        self,
        req: VerdictRequest,
        score_map: dict[DimensionName, DimensionScore],
    ) -> list[HardGateResult]:
        meta = req.evidence_meta
        ev_pass = (
            meta.n_sources >= self.rules.min_sources
            and meta.n_platforms >= self.rules.min_platforms
        )
        ev_reason = (
            f"Grounded in {meta.n_sources} sources across {meta.n_platforms} platforms"
            if ev_pass
            else (
                f"Found {meta.n_sources} sources on {meta.n_platforms} platform(s); "
                f"need >= {self.rules.min_sources} on >= {self.rules.min_platforms} platforms"
            )
        )

        avail_hours = (
            req.profile.hours_per_week
            * req.profile.weeks_available
            * req.profile.team_size
            * self.rules.team_hours_efficiency
        )
        feas_pass = meta.estimated_hours <= avail_hours
        gap_hrs = max(0.0, meta.estimated_hours - avail_hours)
        feas_reason = (
            f"Estimated {meta.estimated_hours:.0f}h fits {avail_hours:.0f}h available"
            if feas_pass
            else (
                f"Estimated {meta.estimated_hours:.0f}h exceeds "
                f"{avail_hours:.0f}h (+{gap_hrs:.0f}h gap)"
            )
        )

        risk_pass = not meta.legal_or_safety_blocker
        risk_reason = (
            "No legal or safety blockers detected"
            if risk_pass
            else f"Blocked by legal/safety concern: {meta.blocker_name or 'unspecified blocker'}"
        )

        diff_score = score_map[DimensionName.DIFFERENTIATION].score
        dup_pass = not (
            meta.same_user_clone and diff_score < self.rules.duplicate_diff_override
        )
        dup_reason = (
            "No blocking same-user clone detected"
            if dup_pass
            else (
                f"Existing clone '{meta.duplicate_card_id or 'known product'}' "
                f"with Differentiation {diff_score:.1f} < {self.rules.duplicate_diff_override:.1f}"
            )
        )

        return [
            HardGateResult(
                gate="evidence",
                passed=ev_pass,
                failure_verdict=None if ev_pass else VerdictType.INSUFFICIENT_EVIDENCE,
                reason=ev_reason,
            ),
            HardGateResult(
                gate="feasibility",
                passed=feas_pass,
                failure_verdict=None if feas_pass else VerdictType.NO_GO,
                reason=feas_reason,
            ),
            HardGateResult(
                gate="risk",
                passed=risk_pass,
                failure_verdict=None if risk_pass else VerdictType.NO_GO,
                reason=risk_reason,
                blocker_ref=meta.blocker_name if not risk_pass else None,
            ),
            HardGateResult(
                gate="duplicate",
                passed=dup_pass,
                failure_verdict=None if dup_pass else VerdictType.NO_GO,
                reason=dup_reason,
                blocker_ref=meta.duplicate_card_id if not dup_pass else None,
            ),
        ]

    @staticmethod
    def _compute_weighted_score(
        score_map: dict[DimensionName, DimensionScore] | dict[DimensionName, float],
        weights: dict[DimensionName, float],
    ) -> float:
        total = 0.0
        for dim, w in weights.items():
            entry = score_map[dim]
            val = entry.score if isinstance(entry, DimensionScore) else entry
            total += float(w) * float(val)
        return round(total / 5.0, 2)

    @staticmethod
    def _compute_confidence(scores: list[DimensionScore], n_sources: int) -> float:
        mean_conf = sum(s.confidence for s in scores) / len(scores)
        src_factor = min(1.0, n_sources / 5.0)
        return round(0.7 * mean_conf + 0.3 * src_factor, 3)

    def _classify(self, score: float, vals: dict[DimensionName, float]) -> VerdictType:
        floor_breached = any(vals[d] < self.rules.floor for d in self.rules.floor_dimensions)
        if score >= self.rules.t_go and not floor_breached:
            return VerdictType.GO
        if score >= self.rules.t_no:
            return VerdictType.PIVOT
        return VerdictType.NO_GO

    def _find_weakest(self, score_map: dict[DimensionName, DimensionScore]) -> DimensionName:
        ordered = list(DimensionName)
        return min(ordered, key=lambda d: (score_map[d].score, ordered.index(d)))

    def _run_sensitivity(
        self,
        base_verdict: VerdictType,
        score_map: dict[DimensionName, DimensionScore],
        weights: dict[DimensionName, float],
    ) -> SensitivitySummary:
        base_vals = {d: s.score for d, s in score_map.items()}
        runs: list[SensitivityRunDetail] = []
        delta_pct = self.rules.weight_delta_pct

        for dim in DimensionName:
            w_orig = weights[dim]
            other_total = 100.0 - w_orig
            deltas = ((1.0 + delta_pct, "weight_plus_20"), (1.0 - delta_pct, "weight_minus_20"))
            for sign, label in deltas:
                w_new = w_orig * sign
                scale = (100.0 - w_new) / other_total if other_total > 0 else 1.0
                pert_weights = {
                    k: (w_new if k == dim else weights[k] * scale)
                    for k in DimensionName
                }
                p_score = self._compute_weighted_score(base_vals, pert_weights)
                p_verdict = self._classify(p_score, base_vals)
                runs.append(
                    SensitivityRunDetail(
                        perturbation=label,
                        target_dimension=dim,
                        perturbed_score=p_score,
                        perturbed_verdict=p_verdict,
                        flipped=p_verdict != base_verdict,
                    )
                )

        # Least confident dimension +/- 1.0 point
        least_conf_dim = min(score_map.values(), key=lambda s: s.confidence).dimension
        s_delta = self.rules.least_confident_score_delta
        for delta, label in ((s_delta, "score_plus_1"), (-s_delta, "score_minus_1")):
            pert_vals = dict(base_vals)
            pert_vals[least_conf_dim] = round(
                min(5.0, max(0.0, pert_vals[least_conf_dim] + delta)),
                2,
            )
            p_score = self._compute_weighted_score(pert_vals, weights)
            p_verdict = self._classify(p_score, pert_vals)
            runs.append(
                SensitivityRunDetail(
                    perturbation=label,
                    target_dimension=least_conf_dim,
                    perturbed_score=p_score,
                    perturbed_verdict=p_verdict,
                    flipped=p_verdict != base_verdict,
                )
            )

        flip_triggers = [r for r in runs if r.flipped]
        return SensitivitySummary(
            runs=len(runs),
            flipped=len(flip_triggers),
            flip_triggers=flip_triggers,
        )

    def solve_what_if(
        self,
        score_map: dict[DimensionName, DimensionScore],
        weights: dict[DimensionName, float],
        current_verdict: VerdictType,
    ) -> list[WhatIfProposal]:
        """Find minimal 0.5-point single-dimension improvements reaching (ideally stable) GO."""
        proposals: list[WhatIfProposal] = []
        base_vals = {d: s.score for d, s in score_map.items()}
        floor_dims = set(self.rules.floor_dimensions)

        # If a single dimension is below floor, check raising it first; otherwise try each dimension
        breached = [d for d in floor_dims if base_vals[d] < self.rules.floor]
        candidates = breached if len(breached) == 1 else list(DimensionName)

        for dim in candidates:
            if len(breached) > 1:
                break
            cur = base_vals[dim]
            step_val = cur + 0.5
            while step_val <= 5.0 + 1e-9:
                test_vals = dict(base_vals)
                test_vals[dim] = round(step_val, 2)
                new_score = self._compute_weighted_score(test_vals, weights)
                new_verdict = self._classify(new_score, test_vals)
                if new_verdict == VerdictType.GO:
                    test_map = deepcopy(score_map)
                    test_map[dim].score = test_vals[dim]
                    sens = self._run_sensitivity(new_verdict, test_map, weights)
                    new_stab = (
                        StabilityType.BORDERLINE if sens.flipped > 0 else StabilityType.STABLE
                    )
                    if new_stab == StabilityType.STABLE or current_verdict != VerdictType.GO:
                        proposals.append(
                            WhatIfProposal(
                                change=(
                                    f"Raise {dim.value} from {cur:.1f} to {test_vals[dim]:.1f}: "
                                    f"{DIMENSION_ACTION_HINTS[dim]}"
                                ),
                                target_dimension=dim,
                                current_score=cur,
                                required_score=test_vals[dim],
                                new_score=new_score,
                                new_verdict=new_verdict,
                                new_stability=new_stab,
                            )
                        )
                        if new_stab == StabilityType.STABLE:
                            break
                step_val = round(step_val + 0.5, 2)

        proposals.sort(
            key=lambda pr: (
                0 if pr.new_stability == StabilityType.STABLE else 1,
                round(pr.required_score - pr.current_score, 2),
                -pr.new_score,
            )
        )
        return proposals[:3]

    def _versions_meta(self) -> dict[str, str]:
        return {
            "engine": self.rules.engine_version,
            "rubrics": self.rules.rubric_bundle_version,
            "profile_weights": self.rules.weights_version,
        }
