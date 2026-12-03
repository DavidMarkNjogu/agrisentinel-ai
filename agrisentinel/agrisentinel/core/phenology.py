"""Maize phenology via Growing Degree Days (GDD).

ALL THRESHOLDS BELOW ARE HYPOTHESES (see docs 'Hypotheses Register').
They are typical temperate/hybrid values and MUST be replaced by values
for the actual Kenyan varieties (highland vs. mid-altitude vs. lowland)
after review by a local agronomist (KALRO / county extension).
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from typing import Iterable, Optional

BASE_C = 10.0   # hypothesis: standard maize base temperature
CAP_C = 30.0    # hypothesis: upper development cap


def daily_gdd(tmax: float, tmin: float, base: float = BASE_C, cap: float = CAP_C) -> float:
    """Modified GDD: clamp both temperatures into [base, cap]."""
    if tmax < tmin:
        raise ValueError("tmax must be >= tmin")
    tx = min(max(tmax, base), cap)
    tn = min(max(tmin, base), cap)
    return (tx + tn) / 2.0 - base


@dataclass(frozen=True)
class Stage:
    name: str
    start_gdd: float
    end_gdd: float
    drought_sensitivity: float   # multiplier on drought score (hypothesis)
    heat_sensitivity: float      # multiplier on heat score (hypothesis)


STAGES = (
    Stage("emergence", 0, 120, 0.8, 0.3),
    Stage("early_vegetative", 120, 475, 0.8, 0.3),
    Stage("late_vegetative", 475, 1350, 1.0, 0.5),
    Stage("flowering", 1350, 1550, 1.5, 1.0),     # tasseling/silking: most sensitive
    Stage("grain_fill", 1550, 2400, 1.2, 0.6),
    Stage("maturity", 2400, float("inf"), 0.4, 0.1),
)


def stage_for_gdd(gdd: float) -> Stage:
    if gdd < 0:
        raise ValueError("gdd cannot be negative")
    for s in STAGES:
        if s.start_gdd <= gdd < s.end_gdd:
            return s
    return STAGES[-1]


def accumulate_gdd(rows: Iterable[tuple[date, Optional[float], Optional[float]]],
                   planting: date) -> tuple[float, int]:
    """Sum GDD from planting date. Rows are (date, tmax, tmin).
    Returns (gdd, n_missing_days). Missing days are NOT silently zero-filled:
    the caller gets the count and should lower confidence."""
    total, missing = 0.0, 0
    for d, tx, tn in rows:
        if d < planting:
            continue
        if tx is None or tn is None:
            missing += 1
            continue
        total += daily_gdd(tx, tn)
    return total, missing
