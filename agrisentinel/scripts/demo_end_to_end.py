"""Offline demo: synthetic Open-Meteo payload -> features -> risk -> advice -> SMS text."""
import json
from datetime import date, datetime
from agrisentinel.integrations.open_meteo import parse_weather
from agrisentinel.core import service, alerts
from tests.test_integrations_e2e import synthetic_open_meteo

daily, hourly = parse_weather(synthetic_open_meteo(True), today=date(2026, 3, 14))
res = service.assess_farm(date(2026, 1, 15), daily, hourly, ndvi_z=-2.0, expected_rain_14d=90)
print(json.dumps({k: res[k] for k in ("stage", "gdd", "farm_score", "farm_level", "data_completeness", "top_drivers")}, indent=2))
for h in res["hazards"]:
    print(f"  {h['name']:12s} {str(h['score']):>6s} {h['level']:8s} conf={h['confidence']}")
for r in res["recommendations"]:
    print(" -", r["id"], r["text"][:70])
st, act = alerts.decide(alerts.AlertState(), res["farm_level"], datetime(2026, 3, 14, 9))
print("alert action:", act)
if act == "send":
    print(alerts.format_sms(res["farm_level"], res["top_drivers"][0], res["recommendations"][0]["text"]))
