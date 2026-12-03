"""Orchestrates one farm assessment: weather + (optional) satellite -> risk -> advice."""
from __future__ import annotations
from dataclasses import asdict
from datetime import date
from typing import Optional, Sequence

from . import phenology, risk, recommend
from .weather_features import Daily, Hourly, compute_features

DISCLAIMER = ("Scores are decision-support indices, not probabilities or guarantees. "
              "Rules are under agronomist review. Confirm serious problems with an extension officer.")


def assess_farm(planting: date, daily: Sequence[Daily], hourly: Sequence[Hourly],
                ndvi_z: Optional[float] = None, expected_rain_14d: Optional[float] = None,
                language: str = "en") -> dict:
    rows = [(d.day, d.tmax, d.tmin) for d in daily]
    gdd, missing = phenology.accumulate_gdd(rows, planting)
    stage = phenology.stage_for_gdd(gdd)
    # GDD is only valid if weather rows cover the period since planting.
    first_day = min((d.day for d in daily), default=None)
    stage_reliable = first_day is not None and (first_day - planting).days <= 1
    f = compute_features(daily, hourly)
    hazards = [risk.disease_risk(f), risk.drought_risk(f, stage, expected_rain_14d),
               risk.flood_risk(f), risk.heat_risk(f, stage), risk.pest_risk(f, stage),
               risk.crop_stress_risk(ndvi_z)]
    farm = risk.aggregate(hazards)
    recs = recommend.recommend(hazards, stage.name, language)
    return {"stage": stage.name, "gdd": round(gdd, 1), "gdd_missing_days": missing,
            "stage_reliable": stage_reliable,
            "features": asdict(f), "farm_score": farm.score, "farm_level": farm.level,
            "data_completeness": farm.completeness, "top_drivers": list(farm.top_drivers),
            "hazards": [{"name": h.name, "score": h.score, "level": h.level,
                         "confidence": h.confidence,
                         "factors": [asdict(x) for x in h.factors]} for h in farm.hazards],
            "recommendations": recs, "disclaimer": DISCLAIMER}
