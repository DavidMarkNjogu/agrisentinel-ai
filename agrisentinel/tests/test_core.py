import unittest
from datetime import date, datetime, timedelta
import numpy as np

from agrisentinel.core import phenology, risk, recommend, alerts, sync, ml_metrics, uploads, ndvi
from agrisentinel.core.weather_features import Daily, Hourly, compute_features, longest_dry_spell


class TestPhenology(unittest.TestCase):
    def test_gdd_basic(self):
        self.assertAlmostEqual(phenology.daily_gdd(28, 14), 11.0)
    def test_gdd_caps(self):
        self.assertAlmostEqual(phenology.daily_gdd(40, 20), 15.0)   # (30+20)/2-10
        self.assertEqual(phenology.daily_gdd(8, 5), 0.0)
    def test_bad_input(self):
        with self.assertRaises(ValueError):
            phenology.daily_gdd(10, 20)
    def test_stage_boundaries(self):
        self.assertEqual(phenology.stage_for_gdd(0).name, "emergence")
        self.assertEqual(phenology.stage_for_gdd(1400).name, "flowering")
        self.assertEqual(phenology.stage_for_gdd(99999).name, "maturity")
    def test_missing_not_zero_filled(self):
        rows = [(date(2026, 3, 1), 28, 14), (date(2026, 3, 2), None, None)]
        g, m = phenology.accumulate_gdd(rows, date(2026, 3, 1))
        self.assertEqual((round(g, 1), m), (11.0, 1))


def mk_daily(rains, tmax=28, tmin=14):
    start = date(2026, 3, 1)
    return [Daily(start + timedelta(days=i), tmax, tmin, r) for i, r in enumerate(rains)]


def mk_hourly(n, rh, temp=24.0):
    start = datetime(2026, 3, 1)
    return [Hourly(start + timedelta(hours=i), temp, rh) for i in range(n)]


class TestFeatures(unittest.TestCase):
    def test_dry_spell_unknown_breaks(self):
        self.assertEqual(longest_dry_spell([0, 0, None, 0, 0, 0]), 3)
    def test_features_values(self):
        f = compute_features(mk_daily([0] * 10 + [60, 50, 0, 0]), mk_hourly(168, 95))
        self.assertEqual(f.max_dry_spell_days, 10)
        self.assertEqual(f.max_rain_24h_mm, 60)
        self.assertEqual(f.max_rain_72h_mm, 110)
        self.assertEqual(f.humid_hours_7d, 168)
    def test_sparse_hourly_is_unknown(self):
        h = [Hourly(datetime(2026, 3, 1) + timedelta(hours=i), None, None) for i in range(168)]
        self.assertIsNone(compute_features(mk_daily([1] * 14), h).humid_hours_7d)


class TestRisk(unittest.TestCase):
    def feats(self, **kw):
        base = dict(rain_14d_mm=40, max_dry_spell_days=2, max_rain_24h_mm=5, max_rain_72h_mm=10,
                    humid_hours_7d=10, heat_days_7d=0, daily_coverage=1, hourly_coverage=1)
        base.update(kw)
        from agrisentinel.core.weather_features import WeatherFeatures
        return WeatherFeatures(**base)
    def test_ramp(self):
        self.assertEqual(risk.ramp(5, 5, 14), 0.0)
        self.assertEqual(risk.ramp(14, 5, 14), 1.0)
        self.assertAlmostEqual(risk.ramp(9.5, 5, 14), 0.5)
    def test_levels(self):
        self.assertEqual([risk.level_for(x) for x in (0, 30, 60, 85)],
                         ["LOW", "MEDIUM", "HIGH", "CRITICAL"])
        self.assertEqual(risk.level_for(None), "UNKNOWN")
    def test_flowering_drought_worse_than_early(self):
        f = self.feats(max_dry_spell_days=12, rain_14d_mm=5)
        early = risk.drought_risk(f, phenology.STAGES[1], 60).score
        flow = risk.drought_risk(f, phenology.STAGES[3], 60).score
        self.assertGreater(flow, early)
    def test_unknown_inputs_are_not_zero(self):
        self.assertIsNone(risk.disease_risk(self.feats(humid_hours_7d=None)).score)
    def test_aggregate_insufficient(self):
        hs = [risk.crop_stress_risk(None)] * 6
        hs = [risk._unknown(n) for n in risk.WEIGHTS]
        self.assertEqual(risk.aggregate(hs).level, "INSUFFICIENT_DATA")
    def test_aggregate_worst_driver_floor(self):
        hs = [risk._mk(n, 0, "high", []) for n in risk.WEIGHTS]
        hs[0] = risk._mk("disease", 100, "high", [])
        fr = risk.aggregate(hs)
        self.assertGreaterEqual(fr.score, 50)       # one severe hazard cannot be averaged away
        self.assertEqual(fr.top_drivers[0], "disease")


class TestRecommend(unittest.TestCase):
    def test_kb_is_clean(self):
        recommend.validate_kb()
    def test_validator_rejects_dosage(self):
        bad = recommend.KBEntry("X", "disease", "HIGH", None, "Apply 50 ml per litre of water", "x")
        with self.assertRaises(ValueError):
            recommend.validate_kb([bad])
        bad2 = recommend.KBEntry("Y", "disease", "HIGH", None, "Dilute and spray", "x")
        with self.assertRaises(ValueError):
            recommend.validate_kb([bad2])
    def test_unreviewed_swahili_falls_back_to_english(self):
        h = [risk._mk("disease", 70, "medium", [])]
        recs = recommend.recommend(h, "late_vegetative", language="sw")
        self.assertTrue(all(r["language"] == "en" for r in recs))
    def test_stage_filter(self):
        h = [risk._mk("drought", 70, "medium", [])]
        ids_early = {r["id"] for r in recommend.recommend(h, "early_vegetative")}
        ids_flower = {r["id"] for r in recommend.recommend(h, "flowering")}
        self.assertNotIn("DRO-02", ids_early)
        self.assertIn("DRO-02", ids_flower)
    def test_low_risk_has_no_recs(self):
        self.assertEqual(recommend.recommend([risk._mk("disease", 5, "low", [])], "flowering"), [])


class TestAlerts(unittest.TestCase):
    T0 = datetime(2026, 3, 10, 9, 0)
    def test_escalation_sends_once_then_cooldown(self):
        st, a = alerts.decide(alerts.AlertState(), "HIGH", self.T0)
        self.assertEqual(a, "send")
        st = alerts.AlertState("LOW", 0, st.last_sent)
        _, a2 = alerts.decide(st, "HIGH", self.T0 + timedelta(hours=3))
        self.assertEqual(a2, "suppress_cooldown")
    def test_medium_does_not_sms(self):
        _, a = alerts.decide(alerts.AlertState(), "MEDIUM", self.T0)
        self.assertEqual(a, "none")
    def test_hysteresis(self):
        st = alerts.AlertState("HIGH")
        st, a = alerts.decide(st, "MEDIUM", self.T0)
        self.assertEqual((a, st.current_level), ("holding", "HIGH"))
        st, a = alerts.decide(st, "MEDIUM", self.T0 + timedelta(days=1))
        self.assertEqual((a, st.current_level), ("deescalated", "MEDIUM"))
    def test_unknown_never_alerts(self):
        self.assertEqual(alerts.decide(alerts.AlertState("HIGH"), "UNKNOWN", self.T0)[1], "none")
    def test_quiet_hours(self):
        self.assertTrue(alerts.in_quiet_hours(datetime(2026, 1, 1, 22)))
        self.assertTrue(alerts.in_quiet_hours(datetime(2026, 1, 1, 5)))
        self.assertFalse(alerts.in_quiet_hours(datetime(2026, 1, 1, 12)))
    def test_sms_length_and_ascii(self):
        long = "Open drainage channels so water does not stand around the maize roots, " * 5
        m = alerts.format_sms("HIGH", "flood", long + "\u2019")
        self.assertLessEqual(len(m), 160)
        self.assertTrue(m.isascii())
        self.assertTrue(m.endswith("Reply HELP."))


class TestSync(unittest.TestCase):
    def test_lww_and_conflict(self):
        merged, ts, conf = sync.merge_records(
            {"name": "A", "acres": 2}, {"name": "B", "acres": 2},
            {"name": 10, "acres": 5}, {"name": 20, "acres": 5}, last_sync=1)
        self.assertEqual(merged["name"], "B")
        self.assertEqual(len(conf), 1)
        self.assertEqual(conf[0]["winner"], "client")
    def test_tie_goes_to_server(self):
        m, _, _ = sync.merge_records({"x": 1}, {"x": 2}, {"x": 5}, {"x": 5}, 0)
        self.assertEqual(m["x"], 1)


class TestMlMetrics(unittest.TestCase):
    def test_prf(self):
        yt = ["a", "a", "b", "b"]; yp = ["a", "b", "b", "b"]
        r = ml_metrics.precision_recall_f1(yt, yp, ["a", "b"])
        self.assertAlmostEqual(r["a"]["recall"], 0.5)
        self.assertAlmostEqual(r["b"]["precision"], 2 / 3)
    def test_ece_perfect_and_overconfident(self):
        self.assertAlmostEqual(ml_metrics.expected_calibration_error([1.0] * 4, [True] * 4), 0.0)
        self.assertAlmostEqual(ml_metrics.expected_calibration_error([0.95] * 4, [True, False, False, False]), 0.7)
    def test_abstention(self):
        self.assertTrue(ml_metrics.decide_with_abstention({"a": 0.5, "b": 0.45})["abstained"])
        self.assertTrue(ml_metrics.decide_with_abstention({"a": 0.72, "b": 0.70})["abstained"])
        r = ml_metrics.decide_with_abstention({"blight": 0.9, "healthy": 0.1})
        self.assertEqual((r["label"], r["abstained"]), ("blight", False))


class TestUploads(unittest.TestCase):
    JPG = b"\xff\xd8\xff\xe0" + b"0" * 50
    def test_ok(self):
        self.assertTrue(uploads.validate_image(self.JPG, "image/jpeg").endswith(".jpg"))
    def test_spoofed(self):
        with self.assertRaises(uploads.UploadError):
            uploads.validate_image(b"<?php evil ?>", "image/jpeg")
    def test_limits(self):
        with self.assertRaises(uploads.UploadError):
            uploads.validate_image(self.JPG + b"0" * 100, "image/jpeg", max_bytes=100)
        with self.assertRaises(uploads.UploadError):
            uploads.validate_image(self.JPG, "image/gif")
        with self.assertRaises(uploads.UploadError):
            uploads.validate_image(b"", "image/png")


class TestNdvi(unittest.TestCase):
    def test_ndvi_values(self):
        r, n = np.array([[0.1, 0.0]]), np.array([[0.5, 0.0]])
        out = ndvi.ndvi(r, n)
        self.assertAlmostEqual(out[0, 0], (0.5 - 0.1) / 0.6)
        self.assertTrue(np.isnan(out[0, 1]))
    def test_reflectance_offset(self):
        self.assertAlmostEqual(float(ndvi.to_reflectance(np.array([2000]), 1e-4, -0.1)[0]), 0.1)
    def test_cloud_mask_and_zonal(self):
        idx = np.array([[0.8, 0.8], [0.8, 0.0]])
        scl = np.array([[4, 9], [4, 4]])
        farm = np.ones((2, 2), bool)
        self.assertAlmostEqual(ndvi.zonal_mean(idx, ndvi.valid_mask(scl), farm), (0.8 + 0.8 + 0.0) / 3)
        cloudy = np.full((2, 2), 9)
        self.assertIsNone(ndvi.zonal_mean(idx, ndvi.valid_mask(cloudy), farm))
    def test_zscore(self):
        self.assertIsNone(ndvi.zscore_vs_baseline(0.5, [0.6, 0.7]))
        z = ndvi.zscore_vs_baseline(0.4, [0.6, 0.65, 0.7, 0.62, 0.68])
        self.assertLess(z, -2)


if __name__ == "__main__":
    unittest.main()
