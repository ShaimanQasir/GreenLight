"""Loads versioned verdict rules, thresholds, and weights from ConfigMap YAML."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend.shared.config import get_settings, load_yaml_file
from backend.shared.schemas import DimensionName, GoalType


@dataclass(frozen=True)
class VerdictRulesConfig:
    """Immutable deterministic rule configuration loaded from config/verdict_rules.yaml."""

    engine_version: str
    rubric_bundle_version: str
    weights_version: str
    t_go: float
    t_no: float
    floor: float
    min_confidence: float
    floor_dimensions: tuple[DimensionName, ...]
    min_sources: int
    min_platforms: int
    duplicate_diff_override: float
    team_hours_efficiency: float
    penalty_per_objection: float
    max_penalty_per_dimension: float
    confidence_penalty: float
    weight_delta_pct: float
    least_confident_score_delta: float
    presets: dict[GoalType, dict[DimensionName, float]]


def load_verdict_rules(rules_path: str | None = None) -> VerdictRulesConfig:
    """Parse verdict_rules.yaml into strongly typed configuration."""
    settings = get_settings()
    path = rules_path or str(Path(settings.config_dir) / "verdict_rules.yaml")
    raw = load_yaml_file(path)

    thresholds = raw["thresholds"]
    gates = raw["gates"]
    challenge = raw["challenge"]
    sensitivity = raw["sensitivity"]
    raw_presets = raw["goal_weight_presets"]

    presets: dict[GoalType, dict[DimensionName, float]] = {}
    for goal in GoalType:
        goal_map = raw_presets[goal.value]
        presets[goal] = {DimensionName(k): float(v) for k, v in goal_map.items()}

    return VerdictRulesConfig(
        engine_version=f"m11@{raw['version']}",
        rubric_bundle_version=str(raw["rubric_bundle_version"]),
        weights_version=str(raw_presets["version"]),
        t_go=float(thresholds["T_go"]),
        t_no=float(thresholds["T_no"]),
        floor=float(thresholds["floor"]),
        min_confidence=float(thresholds["min_confidence"]),
        floor_dimensions=tuple(DimensionName(d) for d in thresholds["floor_dimensions"]),
        min_sources=int(gates["min_sources"]),
        min_platforms=int(gates["min_platforms"]),
        duplicate_diff_override=float(gates["duplicate_differentiation_override"]),
        team_hours_efficiency=float(gates["team_hours_efficiency"]),
        penalty_per_objection=float(challenge["penalty_per_objection"]),
        max_penalty_per_dimension=float(challenge["max_penalty_per_dimension"]),
        confidence_penalty=float(challenge["confidence_penalty"]),
        weight_delta_pct=float(sensitivity["weight_delta_pct"]),
        least_confident_score_delta=float(sensitivity["least_confident_score_delta"]),
        presets=presets,
    )
