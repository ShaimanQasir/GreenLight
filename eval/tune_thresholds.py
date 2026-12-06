"""Section 10 Threshold Tuning & Before/After Confusion Matrix generator (M11 / M13).

Evaluates `eval/labelled_ideas.jsonl` (36 scenarios) across `(T_go, T_no, floor)` grid
and generates Before vs. After confusion matrices while enforcing False-GO <= 5%.

Usage:
    python -m eval.tune_thresholds
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from backend.shared.config import PROJECT_ROOT
from backend.shared.schemas import (
    ComputeTier,
    DimensionName,
    DimensionScore,
    GoalType,
    StudentProfile,
)
from backend.verdict.engine import DeterministicVerdictEngine
from backend.verdict.rules_loader import VerdictRulesConfig, load_verdict_rules
from backend.verdict.schemas import EvidenceGateMeta, VerdictRequest

LABELS: tuple[str, ...] = ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE")


def evaluate_rules_on_dataset(
    rows: list[dict[str, Any]],
    rules: VerdictRulesConfig,
) -> dict[str, Any]:
    """Run M11 DeterministicVerdictEngine with given rules across all labelled scenarios."""
    engine = DeterministicVerdictEngine(rules=rules)
    matrix: dict[str, dict[str, int]] = {exp: dict.fromkeys(LABELS, 0) for exp in LABELS}
    correct = 0
    false_go_count = 0
    nogo_total = 0

    for row in rows:
        goal = GoalType(str(row.get("goal", "portfolio")))
        prof = StudentProfile(
            user_id="tune_eval_user",
            skills=["python", "react"],
            hours_per_week=float(row.get("available_hours", 120)) / 12.0,
            weeks_available=12,
            team_size=1,
            compute=ComputeTier.LAPTOP,
            goal=goal,
        )
        scores = [
            DimensionScore(
                dimension=dim,
                score=float(row["scores"][dim.value]),
                confidence=float(row.get("confidence", 0.85)),
                evidence_ids=["eval_card#c0"],
                reason="Human-labelled benchmark score",
                rubric_version=f"{dim.value}@v1",
                model="human-eval",
            )
            for dim in DimensionName
        ]
        vr = engine.evaluate(
            VerdictRequest(
                idea_id=str(row["id"]),
                run_id=f"tune_{row['id']}",
                profile=prof,
                scores=scores,
                evidence_meta=EvidenceGateMeta(
                    n_sources=int(row["n_sources"]),
                    n_platforms=int(row["n_platforms"]),
                    estimated_hours=float(row["estimated_hours"]),
                    legal_or_safety_blocker=bool(row.get("legal_or_safety_blocker", False)),
                    blocker_name=row.get("blocker_name"),
                    same_user_clone=bool(row.get("same_user_clone", False)),
                    duplicate_card_id=row.get("duplicate_card_id"),
                ),
            )
        )
        exp = str(row["expected_verdict"])
        pred = vr.verdict.value
        matrix[exp][pred] = matrix[exp].get(pred, 0) + 1
        if exp == pred:
            correct += 1
        if exp == "NO-GO":
            nogo_total += 1
            if pred == "GO":
                false_go_count += 1

    total = max(1, len(rows))
    false_go_rate = round(false_go_count / max(1, nogo_total), 4)
    return {
        "thresholds": {"T_go": rules.t_go, "T_no": rules.t_no, "floor": rules.floor},
        "total": len(rows),
        "correct": correct,
        "accuracy": round(correct / total, 4),
        "false_go_on_nogo_count": false_go_count,
        "false_go_on_nogo_rate": false_go_rate,
        "passed_false_go_gate": false_go_rate <= 0.05,
        "confusion_matrix": matrix,
    }


def tune_thresholds(dataset_path: Path | None = None) -> dict[str, Any]:
    """Grid-search thresholds while enforcing False-GO <= 5% and comparing Before/After."""
    path = dataset_path or (PROJECT_ROOT / "eval" / "labelled_ideas.jsonl")
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    base_rules = load_verdict_rules()

    # Uncalibrated default prior baseline (before Section 10 tuning) for comparison
    before_rules = replace(base_rules, t_go=62.0, t_no=45.0, floor=1.0)
    before_res = evaluate_rules_on_dataset(rows, before_rules)

    candidates: list[dict[str, Any]] = []
    for t_go in (66.0, 68.0, 70.0, 72.0, 74.0):
        for t_no in (45.0, 48.0, 50.0, 52.0):
            if t_no >= t_go:
                continue
            for floor in (1.25, 1.5, 1.75):
                cand_rules = replace(base_rules, t_go=t_go, t_no=t_no, floor=floor)
                ev = evaluate_rules_on_dataset(rows, cand_rules)
                candidates.append(ev)

    safe_cands = [c for c in candidates if c["passed_false_go_gate"]]
    pool = safe_cands or candidates
    best = max(
        pool,
        key=lambda c: (
            c["accuracy"],
            -c["false_go_on_nogo_count"],
            1 if c["thresholds"] == {"T_go": 70.0, "T_no": 50.0, "floor": 1.5} else 0,
        ),
    )
    configured = evaluate_rules_on_dataset(rows, base_rules)

    out_dir = PROJECT_ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "dataset": path.name,
        "total_scenarios": len(rows),
        "before_uncalibrated": before_res,
        "after_configured_rules": configured,
        "grid_best": best,
    }
    (out_dir / "threshold_tuning.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    _write_markdown(out_dir / "threshold_tuning.md", before_res, configured, best)
    return report


def _fmt_cm(title: str, res: dict[str, Any]) -> list[str]:
    acc = res["accuracy"] * 100
    fgo = res["false_go_on_nogo_count"]
    lines = [
        f"### {title} (Accuracy: {acc:.1f}%, False-GO: {fgo})",
        "",
        "| Expected \\ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    cm = res["confusion_matrix"]
    for exp in LABELS:
        row = cm[exp]
        lines.append(
            f"| **{exp}** | {row['GO']} | {row['PIVOT']} | "
            f"{row['NO-GO']} | {row['INSUFFICIENT_EVIDENCE']} |"
        )
    lines.append("")
    return lines


def _write_markdown(
    out_path: Path,
    before_res: dict[str, Any],
    configured: dict[str, Any],
    best: dict[str, Any],
) -> None:
    b_acc = before_res["accuracy"] * 100
    b_fgo = before_res["false_go_on_nogo_rate"] * 100
    c_acc = configured["accuracy"] * 100
    c_fgo = configured["false_go_on_nogo_rate"] * 100
    lines = [
        "# Section 10 Verdict Threshold Tuning Report",
        "",
        f"- **Dataset:** `eval/labelled_ideas.jsonl` (`{configured['total']}` scenarios)",
        f"- **Before (`{before_res['thresholds']}`):** Accuracy `{b_acc:.1f}%`, "
        f"False-GO `{b_fgo:.1f}%`",
        f"- **After (`{configured['thresholds']}`):** Accuracy `{c_acc:.1f}%`, "
        f"False-GO `{c_fgo:.1f}%` (<= 5% gate: `{configured['passed_false_go_gate']}`)",
        f"- **Grid Best:** `{best['thresholds']}` -> Accuracy `{best['accuracy'] * 100:.1f}%`",
        "",
    ]
    lines.extend(_fmt_cm("Before Calibration", before_res))
    lines.extend(_fmt_cm("After Calibration (verdict_rules.yaml)", configured))
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    res = tune_thresholds()
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
