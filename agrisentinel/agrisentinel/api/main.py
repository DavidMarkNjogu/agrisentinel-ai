"""FastAPI reference app + local Extension Officer demo console."""
from __future__ import annotations
import os
import secrets
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..core import alerts
from ..core.demo_data import SEED_FARMS, synthetic_payload
from ..core.service import assess_farm
from ..core.uploads import UploadError, validate_image
from ..integrations.open_meteo import ATTRIBUTION, fetch_weather, parse_weather

app = FastAPI(title="AgriSentinel AI", version="0.1.0")

FARMS: dict[int, dict] = {f["id"]: dict(f) for f in SEED_FARMS}
ALERT_STATES: dict[int, alerts.AlertState] = {}
ALERT_LOG: list[dict] = []


def require_token(authorization: str = Header(default="")) -> None:
    """Demo auth. PRODUCTION: replace with OAuth2/JWT + per-user farm ownership checks."""
    expected = os.environ.get("AGRI_API_TOKEN", "")
    given = authorization.removeprefix("Bearer ").strip()
    if not expected or not secrets.compare_digest(given, expected):
        raise HTTPException(status_code=401, detail="unauthorized")


class FarmIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    lat: float = Field(ge=-5, le=5.5)        # rough Kenya latitude range
    lon: float = Field(ge=33.5, le=42.5)     # rough Kenya longitude range
    planting_date: date
    crop: str = "maize"
    county: str = "Nakuru"


def _assess_one(farm: dict, mode: Literal["synthetic", "live"], lang: str) -> dict:
    if mode == "live":
        try:
            payload = fetch_weather(farm["lat"], farm["lon"])
            today = date.today()
            source_label = ATTRIBUTION
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Open-Meteo unavailable: {exc}") from exc
    else:
        payload = synthetic_payload(farm.get("profile", "wet"))
        today = date(2026, 3, 14)
        source_label = "Synthetic Kenya Maize Demo Dataset (offline)"

    daily, hourly = parse_weather(payload, today=today)
    result = assess_farm(
        date.fromisoformat(farm["planting_date"]),
        daily,
        hourly,
        ndvi_z=farm.get("ndvi_z"),
        expected_rain_14d=farm.get("expected_rain_14d"),
        language=lang,
    )
    fid = farm["id"]
    state = ALERT_STATES.get(fid, alerts.AlertState())
    _, action = alerts.decide(state, result["farm_level"], datetime(2026, 3, 14, 9, 0))
    top_driver = result["top_drivers"][0] if result["top_drivers"] else "maize"
    rec_text = result["recommendations"][0]["text"] if result["recommendations"] else "Continue routine scouting."
    sms_text = alerts.format_sms(result["farm_level"], top_driver, rec_text)

    result["attribution"] = source_label
    result["mode"] = mode
    result["farm"] = {
        "id": fid,
        "name": farm["name"],
        "county": farm.get("county", "Kenya"),
        "lat": farm["lat"],
        "lon": farm["lon"],
        "planting_date": farm["planting_date"],
        "crop": farm.get("crop", "maize"),
        "phone_masked": farm.get("phone_masked", "+254 700 *** 000"),
    }
    result["sms_preview"] = {
        "action": action,
        "text": sms_text,
        "length": len(sms_text),
        "quiet_hours": alerts.in_quiet_hours(datetime.now()),
    }
    return result


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/v1/farms", status_code=201, dependencies=[Depends(require_token)])
def create_farm(farm: FarmIn) -> dict:
    fid = max(FARMS, default=0) + 1
    data = farm.model_dump(mode="json")
    data["id"] = fid
    data["profile"] = "moderate"
    FARMS[fid] = data
    return data


@app.get("/v1/farms/{fid}/risk", dependencies=[Depends(require_token)])
def farm_risk(fid: int, lang: str = "en", mode: Literal["synthetic", "live"] = "live") -> dict:
    farm = FARMS.get(fid)
    if not farm:
        raise HTTPException(404, "farm not found")
    return _assess_one(farm, mode=mode, lang=lang)


@app.post("/v1/farms/{fid}/photos", dependencies=[Depends(require_token)])
async def upload_photo(fid: int, file: UploadFile = File(...)) -> dict:
    if fid not in FARMS:
        raise HTTPException(404, "farm not found")
    data = await file.read(5 * 1024 * 1024 + 1)
    try:
        name = validate_image(data, file.content_type or "")
    except UploadError as e:
        raise HTTPException(422, str(e))
    return {"stored_as": name, "status": "queued", "triage": "Pending agronomist/CNN review (model not yet trained)."}


# --- Local Hackathon UI Demo Routes (no secret stored in client JS) ---

@app.get("/demo/triage")
def demo_triage(mode: Literal["synthetic", "live"] = "synthetic", lang: str = "en") -> dict:
    items = []
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "INSUFFICIENT_DATA": 0}
    for fid in sorted(FARMS):
        assessed = _assess_one(FARMS[fid], mode=mode, lang=lang)
        lv = assessed["farm_level"]
        counts[lv] = counts.get(lv, 0) + 1
        items.append({
            "id": fid,
            "name": assessed["farm"]["name"],
            "county": assessed["farm"]["county"],
            "stage": assessed["stage"],
            "farm_score": assessed["farm_score"],
            "farm_level": lv,
            "top_drivers": assessed["top_drivers"],
        })
    items.sort(key=lambda x: -(x["farm_score"] or -1))
    return {"farms": items, "counts": counts, "mode": mode, "total": len(items)}


@app.get("/demo/farms/{fid}")
def demo_farm_detail(fid: int, mode: Literal["synthetic", "live"] = "synthetic", lang: str = "en") -> dict:
    farm = FARMS.get(fid)
    if not farm:
        raise HTTPException(404, "farm not found")
    return _assess_one(farm, mode=mode, lang=lang)


@app.post("/demo/farms", status_code=201)
def demo_register_farm(farm: FarmIn) -> dict:
    fid = max(FARMS, default=0) + 1
    data = farm.model_dump(mode="json")
    data["id"] = fid
    data["profile"] = "moderate"
    data["ndvi_z"] = -0.4
    data["expected_rain_14d"] = 25.0
    data["phone_masked"] = "+254 700 *** 999"
    FARMS[fid] = data
    return data


@app.post("/demo/farms/{fid}/send-alert")
def demo_send_alert(fid: int, mode: Literal["synthetic", "live"] = "synthetic", lang: str = "en") -> dict:
    farm = FARMS.get(fid)
    if not farm:
        raise HTTPException(404, "farm not found")
    assessed = _assess_one(farm, mode=mode, lang=lang)
    state = ALERT_STATES.get(fid, alerts.AlertState())
    new_state, action = alerts.decide(state, assessed["farm_level"], datetime.now())
    ALERT_STATES[fid] = new_state
    entry = {
        "farm_id": fid,
        "farm_name": farm["name"],
        "level": assessed["farm_level"],
        "action": action,
        "sms": assessed["sms_preview"]["text"],
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }
    ALERT_LOG.insert(0, entry)
    return entry


@app.post("/demo/farms/{fid}/photos")
async def demo_upload_photo(fid: int, file: UploadFile = File(...)) -> dict:
    return await upload_photo(fid, file)


_BASE_DIR = Path(__file__).resolve().parents[2]
_PITCH_DIR = next(
    (p for p in (_BASE_DIR / "pitch-deck", _BASE_DIR.parent / "pitch-deck") if p.is_dir()),
    None,
)
if _PITCH_DIR is not None:
    app.mount("/pitch", StaticFiles(directory=str(_PITCH_DIR), html=True), name="pitch")

_WEB_DIR = _BASE_DIR / "web"
if _WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_WEB_DIR), html=True), name="web")
