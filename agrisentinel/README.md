# AgriSentinel AI (reference implementation, v0.1)

Maize early-warning and decision-support platform for Kenyan smallholders.
All agronomic thresholds are HYPOTHESES awaiting agronomist review.

## Run the tests (no installs needed for the core)
    python -m unittest discover -s tests -t . -v
    PYTHONPATH=. python scripts/demo_end_to_end.py

## Run the API (needs requirements.txt; not executed in the build sandbox)
    pip install -r requirements.txt
    AGRI_API_TOKEN=devtoken uvicorn agrisentinel.api.main:app --reload

## Docker
    cp .env.example .env && docker compose up --build

## Layout
    agrisentinel/core          pure logic (phenology, weather features, risk, recommend, alerts, sync, ndvi, ml_metrics, uploads, service)
    agrisentinel/integrations  Open-Meteo, Africa's Talking SMS, STAC, resilient HTTP helper
    agrisentinel/api           FastAPI app
    db/schema.sql              PostgreSQL + PostGIS schema
    ml/train_disease.py        PyTorch transfer-learning skeleton (not run here)
