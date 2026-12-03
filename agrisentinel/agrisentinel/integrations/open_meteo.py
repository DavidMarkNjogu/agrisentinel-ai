"""Open-Meteo client. TERMS (verified from open-meteo.com/en/terms, Nov 2026):
free tier = NON-COMMERCIAL only, <10,000 calls/day, 5,000/hour, 600/minute,
data is CC BY 4.0 (show 'Weather data by Open-Meteo.com' with a link).
A commercial AgriSentinel needs a paid plan or a self-hosted instance."""
from __future__ import annotations
from datetime import date, datetime
from typing import Any, Optional

from ..core.weather_features import Daily, Hourly
from .http import http_json

BASE = "https://api.open-meteo.com/v1/forecast"
ATTRIBUTION = "Weather data by Open-Meteo.com (https://open-meteo.com)"


def fetch_weather(lat: float, lon: float, past_days: int = 14, forecast_days: int = 3,
                  base_url: str = BASE, **kw) -> dict:
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("invalid coordinates")
    params = {
        "latitude": round(lat, 4), "longitude": round(lon, 4),   # ~11 m: coarsen for privacy
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "hourly": "temperature_2m,relative_humidity_2m",
        "past_days": past_days, "forecast_days": forecast_days,
        "timezone": "Africa/Nairobi",
    }
    return http_json(base_url, params=params, **kw)


def parse_weather(payload: dict[str, Any], today: Optional[date] = None) -> tuple[list[Daily], list[Hourly]]:
    """Split into OBSERVED-ish rows (<= today). Future rows are forecasts and are
    kept out of the 'recent past' features to avoid leakage."""
    d, h = payload["daily"], payload["hourly"]
    daily = []
    for i, t in enumerate(d["time"]):
        day = date.fromisoformat(t)
        if today and day > today:
            continue
        daily.append(Daily(day, d["temperature_2m_max"][i], d["temperature_2m_min"][i],
                           d["precipitation_sum"][i]))
    hourly = []
    for i, t in enumerate(h["time"]):
        ts = datetime.fromisoformat(t)
        if today and ts.date() > today:
            continue
        hourly.append(Hourly(ts, h["temperature_2m"][i], h["relative_humidity_2m"][i]))
    return daily, hourly
