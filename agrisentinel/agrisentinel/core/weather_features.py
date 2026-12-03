"""Turn raw weather rows into agronomically meaningful features."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional, Sequence


@dataclass(frozen=True)
class Daily:
    day: date
    tmax: Optional[float]
    tmin: Optional[float]
    rain_mm: Optional[float]


@dataclass(frozen=True)
class Hourly:
    time: datetime
    temp_c: Optional[float]
    rh_pct: Optional[float]


@dataclass(frozen=True)
class WeatherFeatures:
    rain_14d_mm: Optional[float]
    max_dry_spell_days: Optional[int]
    max_rain_24h_mm: Optional[float]
    max_rain_72h_mm: Optional[float]
    humid_hours_7d: Optional[int]
    heat_days_7d: Optional[int]
    daily_coverage: float      # 0..1 over the window used
    hourly_coverage: float


DRY_DAY_MM = 1.0           # hypothesis: <1 mm counts as a dry day
HUMID_RH = 90.0            # hypothesis: RH proxy for leaf wetness
HUMID_T_RANGE = (18.0, 30.0)   # hypothesis: foliar-disease-favourable range
HEAT_TMAX = 35.0           # hypothesis


def _coverage(vals: Sequence[Optional[float]]) -> float:
    return 0.0 if not vals else sum(v is not None for v in vals) / len(vals)


def longest_dry_spell(rains: Sequence[Optional[float]]) -> int:
    """Longest run of dry days; unknown days BREAK the run (conservative)."""
    best = cur = 0
    for r in rains:
        if r is not None and r < DRY_DAY_MM:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def rolling_max_sum(vals: Sequence[Optional[float]], window: int) -> Optional[float]:
    best = None
    for i in range(len(vals) - window + 1):
        w = vals[i:i + window]
        if any(v is None for v in w):
            continue
        s = sum(w)  # type: ignore[arg-type]
        best = s if best is None else max(best, s)
    return best


def compute_features(daily: Sequence[Daily], hourly: Sequence[Hourly]) -> WeatherFeatures:
    daily = sorted(daily, key=lambda d: d.day)
    last14 = daily[-14:]
    last7 = daily[-7:]
    rains14 = [d.rain_mm for d in last14]
    rain_14 = None if _coverage(rains14) < 0.7 else sum(r for r in rains14 if r is not None)
    spell = longest_dry_spell(rains14) if last14 else None
    r24 = rolling_max_sum([d.rain_mm for d in last7], 1)
    r72 = rolling_max_sum([d.rain_mm for d in last7], 3)

    hourly = sorted(hourly, key=lambda h: h.time)
    last_h = hourly[-168:]
    humid = None
    if last_h and _coverage([h.rh_pct for h in last_h]) >= 0.7:
        lo, hi = HUMID_T_RANGE
        humid = sum(1 for h in last_h
                    if h.rh_pct is not None and h.temp_c is not None
                    and h.rh_pct >= HUMID_RH and lo <= h.temp_c <= hi)

    tmaxs = [d.tmax for d in last7]
    heat = None if _coverage(tmaxs) < 0.7 else sum(1 for t in tmaxs if t is not None and t >= HEAT_TMAX)

    return WeatherFeatures(rain_14, spell, r24, r72, humid, heat,
                           _coverage(rains14), _coverage([h.rh_pct for h in last_h]))
