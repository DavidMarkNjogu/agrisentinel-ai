"""Deterministic synthetic Kenya maize farm profiles for offline demos."""
from __future__ import annotations
from datetime import date, timedelta
from typing import Any


SEED_FARMS: list[dict[str, Any]] = [
    {
        "id": 1,
        "name": "Njoro Plot 3",
        "county": "Nakuru",
        "lat": -0.3031,
        "lon": 36.0800,
        "planting_date": "2026-01-15",
        "crop": "maize",
        "profile": "wet",
        "ndvi_z": -2.0,
        "expected_rain_14d": 90.0,
        "phone_masked": "+254 712 *** 401",
    },
    {
        "id": 2,
        "name": "Soy Ward Plot 7",
        "county": "Uasin Gishu",
        "lat": 0.6333,
        "lon": 35.1500,
        "planting_date": "2026-01-05",
        "crop": "maize",
        "profile": "drought",
        "ndvi_z": -1.6,
        "expected_rain_14d": 4.0,
        "phone_masked": "+254 722 *** 819",
    },
    {
        "id": 3,
        "name": "Kiminini Block B",
        "county": "Trans Nzoia",
        "lat": 0.8920,
        "lon": 34.9220,
        "planting_date": "2026-02-01",
        "crop": "maize",
        "profile": "moderate",
        "ndvi_z": -0.6,
        "expected_rain_14d": 35.0,
        "phone_masked": "+254 733 *** 104",
    },
    {
        "id": 4,
        "name": "Kangundo Terrace 2",
        "county": "Machakos",
        "lat": -1.2980,
        "lon": 37.3470,
        "planting_date": "2026-02-15",
        "crop": "maize",
        "profile": "calm",
        "ndvi_z": 0.2,
        "expected_rain_14d": 28.0,
        "phone_masked": "+254 701 *** 552",
    },
]


def synthetic_payload(profile: str = "wet", ref_today: date = date(2026, 3, 14)) -> dict[str, Any]:
    """Generate an Open-Meteo-compatible 17-day payload ending 3 days after ref_today."""
    start = ref_today - timedelta(days=13)
    days = [(start + timedelta(days=i)).isoformat() for i in range(17)]
    h_start = ref_today - timedelta(days=6)
    hours = [f"{(h_start + timedelta(days=d)).isoformat()}T{hr:02d}:00" for d in range(10) for hr in range(24)]

    if profile == "wet":
        rain = [0.0] * 7 + [2, 10, 25, 70, 30, 5, 0] + [0, 0, 20]
        tmax, tmin, rh = [29.0] * 17, [15.0] * 17, [96.0] * len(hours)
    elif profile == "drought":
        rain = [0.0] * 17
        tmax, tmin, rh = [34.5] * 17, [16.5] * 17, [42.0] * len(hours)
    elif profile == "moderate":
        rain = [4.0, 0.0, 6.0, 0.0, 12.0, 0.0, 0.0, 8.0, 0.0, 14.0, 0.0, 0.0, 5.0, 0.0, 3.0, 0.0, 0.0]
        tmax, tmin, rh = [28.0] * 17, [14.5] * 17, [84.0 if i % 3 == 0 else 68.0 for i in range(len(hours))]
    else:  # calm
        rain = [5.0, 0.0, 8.0, 0.0, 10.0, 0.0, 4.0, 6.0, 0.0, 9.0, 0.0, 5.0, 0.0, 7.0, 4.0, 0.0, 6.0]
        tmax, tmin, rh = [26.0] * 17, [14.0] * 17, [62.0] * len(hours)

    return {
        "daily": {
            "time": days,
            "temperature_2m_max": tmax,
            "temperature_2m_min": tmin,
            "precipitation_sum": rain,
        },
        "hourly": {
            "time": hours,
            "temperature_2m": [22.0] * len(hours),
            "relative_humidity_2m": rh,
        },
    }
