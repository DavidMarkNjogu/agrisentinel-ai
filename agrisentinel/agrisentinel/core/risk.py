"""Transparent, rule-based, explainable hazard scoring.

IMPORTANT HONESTY NOTE
* Scores are RELATIVE INDICES (0-100), NOT probabilities.
* Every threshold/weight is a HYPOTHESIS pending agronomist review and
  validation against observed outcomes. Do not claim predictive accuracy
  until it has been measured on held-out, locally collected data.
* Missing inputs give score=None ("unknown"), never a silent zero.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

from .phenology import Stage
from .weather_features import WeatherFeatures

LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")


def level_for(score: Optional[float]) -> str:
    if score is None:
        return "UNKNOWN"
    if score < 30:
        return "LOW"
    if score < 60:
        return "MEDIUM"
    if score < 85:
        return "HIGH"
    return "CRITICAL"


def ramp(x: float, lo: float, hi: float) -> float:
    """Linear 0..1 ramp: 0 at/below lo, 1 at/above hi."""
    if hi <= lo:
        raise ValueError("hi must be > lo")
    return min(1.0, max(0.0, (x - lo) / (hi - lo)))


@dataclass(frozen=True)
class Factor:
    name: str
    value: float
    note: str


@dataclass(frozen=True)
class Hazard:
    name: str
    score: Optional[float]
    level: str
    confidence: str            # high | medium | low | none
    factors: tuple[Factor, ...] = field(default_factory=tuple)


WEIGHTS = {  # hypothesis
    "disease": 0.20, "drought": 0.25, "flood": 0.15,
    "heat": 0.10, "pest": 0.10, "crop_stress": 0.20,
}


def _unknown(name: str) -> Hazard:
    return Hazard(name, None, "UNKNOWN", "none")


def _mk(name, score, conf, factors) -> Hazard:
    score = round(min(100.0, max(0.0, score)), 1)
    return Hazard(name, score, level_for(score), conf, tuple(factors))


def disease_risk(f: WeatherFeatures) -> Hazard:
    if f.humid_hours_7d is None:
        return _unknown("disease")
    s = 100 * ramp(f.humid_hours_7d, 20, 80)
    conf = "medium" if f.hourly_coverage >= 0.9 else "low"
    return _mk("disease", s, conf,
               [Factor("humid_warm_hours_7d", f.humid_hours_7d,
                       "hours RH>=90% with T 18-30C (leaf-wetness proxy)")])


def drought_risk(f: WeatherFeatures, stage: Stage, expected_rain_14d: Optional[float]) -> Hazard:
    if f.max_dry_spell_days is None:
        return _unknown("drought")
    parts = [0.5 * ramp(f.max_dry_spell_days, 5, 14)]
    factors = [Factor("max_dry_spell_days", f.max_dry_spell_days, "consecutive days <1 mm")]
    conf = "low"
    if f.rain_14d_mm is not None and expected_rain_14d and expected_rain_14d > 0:
        deficit = max(0.0, 1 - f.rain_14d_mm / expected_rain_14d)
        parts.append(0.5 * ramp(deficit, 0.3, 0.8))
        factors.append(Factor("rain_deficit_fraction", round(deficit, 2),
                              "1 - observed/expected 14-day rain"))
        conf = "medium"
    s = 100 * sum(parts) * (2.0 if len(parts) == 1 else 1.0) * stage.drought_sensitivity
    factors.append(Factor("stage_multiplier", stage.drought_sensitivity, f"stage={stage.name}"))
    return _mk("drought", s, conf, factors)


def flood_risk(f: WeatherFeatures) -> Hazard:
    if f.max_rain_24h_mm is None or f.max_rain_72h_mm is None:
        return _unknown("flood")
    s = 100 * max(ramp(f.max_rain_24h_mm, 40, 100), ramp(f.max_rain_72h_mm, 70, 150))
    return _mk("flood", s, "low",
               [Factor("max_rain_24h_mm", f.max_rain_24h_mm, "worst day, last 7 d"),
                Factor("max_rain_72h_mm", f.max_rain_72h_mm, "worst 3-day total")])


def heat_risk(f: WeatherFeatures, stage: Stage) -> Hazard:
    if f.heat_days_7d is None:
        return _unknown("heat")
    s = 100 * ramp(f.heat_days_7d, 0, 3) * stage.heat_sensitivity
    return _mk("heat", s, "medium",
               [Factor("heat_days_7d", f.heat_days_7d, "days Tmax>=35C"),
                Factor("stage_multiplier", stage.heat_sensitivity, f"stage={stage.name}")])


def pest_risk(f: WeatherFeatures, stage: Stage) -> Hazard:
    """Deliberately LOW confidence: weather is a weak predictor of pests such
    as fall armyworm. Real pest risk needs scouting reports / trap data."""
    if f.max_dry_spell_days is None:
        return _unknown("pest")
    early = stage.name in ("emergence", "early_vegetative", "late_vegetative")
    s = 50 * ramp(f.max_dry_spell_days, 3, 10) * (1.0 if early else 0.5)
    return _mk("pest", s, "low",
               [Factor("max_dry_spell_days", f.max_dry_spell_days, "weak proxy only")])


def crop_stress_risk(ndvi_z: Optional[float]) -> Hazard:
    """ndvi_z: z-score of farm NDVI vs same-stage baseline (negative = worse)."""
    if ndvi_z is None:
        return _unknown("crop_stress")
    s = 100 * ramp(-ndvi_z, 0.5, 2.5)
    return _mk("crop_stress", s, "medium",
               [Factor("ndvi_z", round(ndvi_z, 2), "farm NDVI vs stage baseline")])


@dataclass(frozen=True)
class FarmRisk:
    score: Optional[float]
    level: str
    completeness: float
    hazards: tuple[Hazard, ...]
    top_drivers: tuple[str, ...]


def aggregate(hazards: list[Hazard]) -> FarmRisk:
    known = [h for h in hazards if h.score is not None]
    completeness = len(known) / len(hazards) if hazards else 0.0
    if completeness < 0.5:
        return FarmRisk(None, "INSUFFICIENT_DATA", completeness, tuple(hazards), ())
    wsum = sum(WEIGHTS[h.name] for h in known)
    wavg = sum(WEIGHTS[h.name] * h.score for h in known) / wsum   # type: ignore[operator]
    worst = max(h.score for h in known)                           # type: ignore[type-var]
    score = round(0.5 * worst + 0.5 * wavg, 1)   # hypothesis: worst-driver floor
    drivers = tuple(h.name for h in sorted(known, key=lambda h: -h.score)[:2])  # type: ignore[arg-type]
    return FarmRisk(score, level_for(score), round(completeness, 2), tuple(hazards), drivers)
