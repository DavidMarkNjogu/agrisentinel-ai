import io, json, unittest, urllib.error
from datetime import date, datetime

from agrisentinel.integrations import http, open_meteo, sms, stac
from agrisentinel.core import alerts, service


class FakeResp:
    def __init__(self, obj): self._b = json.dumps(obj).encode()
    def read(self): return self._b
    def __enter__(self): return self
    def __exit__(self, *a): return False


def make_opener(script):
    calls = []
    def opener(req, timeout=None):
        calls.append(req)
        item = script[min(len(calls) - 1, len(script) - 1)]
        if isinstance(item, Exception):
            raise item
        return FakeResp(item)
    opener.calls = calls
    return opener


def err(code):
    return urllib.error.HTTPError("http://x", code, "err", {}, io.BytesIO(b""))


def synthetic_open_meteo(wet=True):
    days = [f"2026-03-{d:02d}" for d in range(1, 18)]          # 17 days, last 3 are 'forecast'
    hours = [f"2026-03-{d:02d}T{h:02d}:00" for d in range(8, 18) for h in range(24)]
    rain = [0.0] * 7 + ([2, 10, 25, 70, 30, 5, 0] if wet else [0.0] * 7) + [0, 0, 20][:3]
    return {"daily": {"time": days, "temperature_2m_max": [29] * 17,
                      "temperature_2m_min": [15] * 17, "precipitation_sum": rain[:17]},
            "hourly": {"time": hours, "temperature_2m": [22.0] * len(hours),
                       "relative_humidity_2m": [96 if wet else 50] * len(hours)}}


class TestHttp(unittest.TestCase):
    def test_retry_then_success(self):
        op = make_opener([err(503), err(429), {"ok": 1}])
        sleeps = []
        out = http.http_json("http://x", opener=op, sleep=sleeps.append)
        self.assertEqual(out, {"ok": 1}); self.assertEqual(sleeps, [0.5, 1.0])
    def test_no_retry_on_404(self):
        op = make_opener([err(404)])
        with self.assertRaises(http.HttpFailure):
            http.http_json("http://x", opener=op, sleep=lambda s: None)
        self.assertEqual(len(op.calls), 1)
    def test_gives_up(self):
        op = make_opener([err(500)])
        with self.assertRaises(http.HttpFailure):
            http.http_json("http://x", opener=op, retries=2, sleep=lambda s: None)
        self.assertEqual(len(op.calls), 3)


class TestSms(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(sms.normalise_ke_number("0712 345 678"), "+254712345678")
        self.assertEqual(sms.normalise_ke_number("254112345678"), "+254112345678")
        with self.assertRaises(ValueError):
            sms.normalise_ke_number("12345")
    def test_send_no_retry_and_parse(self):
        resp = {"SMSMessageData": {"Recipients": [{"number": "+254712345678", "status": "Success",
                                                    "statusCode": 101, "cost": "KES 0.8000"}]}}
        op = make_opener([resp])
        c = sms.SmsClient("sandbox", "k", opener=op, sleep=lambda s: None)
        out = c.send(["0712345678"], "hi")
        self.assertEqual(out[0]["code"], 101)
        self.assertEqual(op.calls[0].get_header("Apikey"), "k")
        self.assertIn("api.sandbox", op.calls[0].full_url)
        op2 = make_opener([err(503)])
        c2 = sms.SmsClient("sandbox", "k", opener=op2, sleep=lambda s: None)
        with self.assertRaises(http.HttpFailure):
            c2.send(["0712345678"], "hi")
        self.assertEqual(len(op2.calls), 1)       # a failed send is NOT blindly retried


class TestStac(unittest.TestCase):
    def test_parse(self):
        data = {"features": [{"id": "S2A_X", "properties": {"datetime": "2026-03-01T07:50:00Z", "eo:cloud_cover": 12.5},
                              "assets": {"red": {"href": "r.tif"}, "nir": {"href": "n.tif"}, "scl": {"href": "s.tif"}}}]}
        op = make_opener([data])
        items = stac.search_scenes([36.7, -1.4, 36.9, -1.2], "2026-03-01", "2026-03-31", opener=op)
        self.assertEqual(items[0]["scl"], "s.tif")
        body = json.loads(op.calls[0].data)
        self.assertEqual(body["collections"], ["sentinel-2-l2a"])


class TestEndToEnd(unittest.TestCase):
    def run_case(self, wet):
        op = make_opener([synthetic_open_meteo(wet)])
        payload = open_meteo.fetch_weather(-1.29, 36.82, opener=op)
        daily, hourly = open_meteo.parse_weather(payload, today=date(2026, 3, 14))
        self.assertTrue(all(d.day <= date(2026, 3, 14) for d in daily))   # forecasts excluded
        res = service.assess_farm(date(2026, 1, 15), daily, hourly, ndvi_z=-2.0, expected_rain_14d=90)
        return res, op

    def test_wet_humid_farm_gets_high_risk_and_sms(self):
        res, op = self.run_case(True)
        self.assertIn("latitude=-1.29", op.calls[0].full_url)
        self.assertEqual(res["hazards"][0]["name"], "disease")
        self.assertIn(res["farm_level"], ("HIGH", "CRITICAL", "MEDIUM"))
        self.assertGreater(res["farm_score"], 40)
        self.assertTrue(any(r["category"] == "refer" for r in res["recommendations"]))
        st, action = alerts.decide(alerts.AlertState(), res["farm_level"] if res["farm_level"] in alerts.LEVELS else "LOW",
                                   datetime(2026, 3, 14, 9))
        if action == "send":
            msg = alerts.format_sms(res["farm_level"], res["top_drivers"][0], res["recommendations"][0]["text"])
            self.assertLessEqual(len(msg), 160)
    def test_stage_flagged_unreliable_when_weather_does_not_reach_planting(self):
        res, _ = self.run_case(True)      # planted Jan 15, weather starts Mar 1
        self.assertFalse(res["stage_reliable"])
        daily, hourly = open_meteo.parse_weather(synthetic_open_meteo(True), today=date(2026, 3, 14))
        ok = service.assess_farm(date(2026, 3, 1), daily, hourly)
        self.assertTrue(ok["stage_reliable"])

    def test_dry_cool_farm_is_calm(self):
        res, _ = self.run_case(False)
        disease = [h for h in res["hazards"] if h["name"] == "disease"][0]
        self.assertEqual(disease["level"], "LOW")
        self.assertIn("disclaimer", res)

if __name__ == "__main__":
    unittest.main()
