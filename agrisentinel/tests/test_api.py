import os
import unittest

from fastapi.testclient import TestClient
from agrisentinel.api.main import app


class TestApi(unittest.TestCase):
    def setUp(self):
        os.environ["AGRI_API_TOKEN"] = "test-secret-token"
        self.client = TestClient(app)

    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok"})

    def test_v1_requires_auth(self):
        r = self.client.post("/v1/farms", json={})
        self.assertEqual(r.status_code, 401)
        r2 = self.client.get("/v1/farms/1/risk")
        self.assertEqual(r2.status_code, 401)

    def test_v1_create_and_synthetic_risk(self):
        hdr = {"Authorization": "Bearer test-secret-token"}
        r = self.client.post(
            "/v1/farms",
            headers=hdr,
            json={"name": "Demo Plot", "lat": -0.3, "lon": 36.08, "planting_date": "2026-01-15"},
        )
        self.assertEqual(r.status_code, 201)
        fid = r.json()["id"]
        risk = self.client.get(f"/v1/farms/{fid}/risk?mode=synthetic", headers=hdr)
        self.assertEqual(risk.status_code, 200)
        self.assertIn("farm_score", risk.json())
        self.assertIn("sms_preview", risk.json())

    def test_v1_invalid_coords_rejected(self):
        hdr = {"Authorization": "Bearer test-secret-token"}
        r = self.client.post(
            "/v1/farms",
            headers=hdr,
            json={"name": "Bad Coords", "lat": 45.0, "lon": 36.08, "planting_date": "2026-01-15"},
        )
        self.assertEqual(r.status_code, 422)

    def test_v1_photo_rejects_spoofed_bytes(self):
        hdr = {"Authorization": "Bearer test-secret-token"}
        r = self.client.post(
            "/v1/farms/1/photos",
            headers=hdr,
            files={"file": ("evil.jpg", b"not-a-real-jpeg", "image/jpeg")},
        )
        self.assertEqual(r.status_code, 422)

    def test_v1_photo_accepts_valid_jpeg_header(self):
        hdr = {"Authorization": "Bearer test-secret-token"}
        r = self.client.post(
            "/v1/farms/1/photos",
            headers=hdr,
            files={"file": ("leaf.jpg", b"\xff\xd8\xff\xe0" + b"0" * 32, "image/jpeg")},
        )
        self.assertEqual(r.status_code, 202 if r.status_code == 202 else 200)
        self.assertEqual(r.json()["status"], "queued")

    def test_demo_triage_and_alert_cooldown(self):
        t = self.client.get("/demo/triage?mode=synthetic")
        self.assertEqual(t.status_code, 200)
        self.assertGreaterEqual(t.json()["total"], 4)
        a1 = self.client.post("/demo/farms/1/send-alert?mode=synthetic")
        self.assertEqual(a1.status_code, 200)
        self.assertEqual(a1.json()["action"], "send")
        a2 = self.client.post("/demo/farms/1/send-alert?mode=synthetic")
        self.assertEqual(a2.status_code, 200)
        self.assertEqual(a2.json()["action"], "none")
        self.assertEqual(self.client.get("/demo/farms/999").status_code, 404)

    def test_static_console_and_pitch_deck_served(self):
        console = self.client.get("/")
        self.assertEqual(console.status_code, 200)
        self.assertIn("AgriSentinel", console.text)

        pitch = self.client.get("/pitch/")
        self.assertEqual(pitch.status_code, 200)
        self.assertIn("AgriSentinel AI", pitch.text)
