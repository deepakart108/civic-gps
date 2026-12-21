import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from adapters import base
from adapters.base import make_observation
from pipeline import refresh
from pipeline.validate import validate_observations

CONFIG = json.loads((Path(__file__).parent.parent / "config" / "metrics.json").read_text())
M = {m["metric_id"]: m for m in CONFIG["metrics"]}


def obs(metric, start, end, value, retrieved="2026-01-01T00:00:00Z", **kw):
    return make_observation(metric, value=value, period_start=start, period_end=end, retrieved_at=retrieved,
                            source_url="https://example.gov/x", raw_vintage="test", **kw)


def mini_config(*ids):
    return {"geographies": CONFIG["geographies"], "metrics": [M[i] for i in ids]}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_failure_keeps_last_known_good_marked_stale(self):
        good = [obs(M["F02"], "2024-01-01", "2024-01-31", 3.7), obs(M["F02"], "2024-02-01", "2024-02-29", 3.9)]
        reg_ok = {"bls_timeseries": lambda m: good}
        refresh.run(mini_config("F02"), self.data, registry=reg_ok, now="2026-01-01T00:00:00Z")

        def boom(m):
            raise base.AdapterError("source down")
        doc = refresh.run(mini_config("F02"), self.data, registry={"bls_timeseries": boom}, now="2026-01-02T00:00:00Z")
        m = doc["metrics"][0]
        self.assertEqual(m["state"], "stale")
        self.assertEqual(m["latest"]["value"], 3.9)
        self.assertEqual(m["latest"]["ingestion_status"], "stale")
        self.assertEqual(m["latest"]["retrieved_at"], "2026-01-01T00:00:00Z")   # not relabeled as fresh
        self.assertEqual(m["last_success_at"], "2026-01-01T00:00:00Z")
        self.assertIn("source down", m["failure_reason"])
        status = json.loads((self.data / "status.json").read_text())
        self.assertEqual(status["runs"][-1]["results"]["F02"]["outcome"], "failure")
        self.assertTrue(status["runs"][-1]["results"]["F02"]["kept_last_known_good"])

    def test_simulated_failure_env_with_real_adapter_path(self):
        good = [obs(M["F05"], "2024-01-02", "2024-01-02", 10.0)]
        refresh.run(mini_config("F05"), self.data, registry={"treasury_debt_to_penny": lambda m: good})
        from adapters import REGISTRY
        with mock.patch.dict(os.environ, {"CIVIC_GPS_SIMULATE_FAILURE": "F05"}):
            doc = refresh.run(mini_config("F05"), self.data, registry=REGISTRY)
        self.assertEqual(doc["metrics"][0]["state"], "stale")
        self.assertIn("SimulatedFailure", doc["metrics"][0]["failure_reason"])

    def test_blocked_without_history_shows_no_value(self):
        def no_key(m):
            raise base.AdapterError("CENSUS_API_KEY is not set")
        blocked = dict(M["L01"], status="blocked", adapter="census_acs5", blocker="needs key")
        cfg = {"geographies": CONFIG["geographies"], "metrics": [blocked]}
        doc = refresh.run(cfg, self.data, registry={"census_acs5": no_key})
        m = doc["metrics"][0]
        self.assertEqual(m["state"], "blocked")
        self.assertIsNone(m["latest"])
        self.assertEqual(m["history"], [])

    def test_pending_source_is_not_attempted(self):
        doc = refresh.run(mini_config("L03"), self.data, registry={})
        self.assertEqual(doc["metrics"][0]["state"], "pending_source")
        self.assertIsNone(doc["metrics"][0]["latest"])

    def test_snapshot_is_its_own_state_without_comparisons(self):
        from adapters import REGISTRY
        doc = refresh.run(mini_config("C04"), self.data, registry=REGISTRY)
        m = doc["metrics"][0]
        self.assertEqual(m["state"], "snapshot")
        self.assertEqual(m["latest"]["value"], M["C04"]["snapshot"]["value"])
        self.assertEqual(m["comparisons"], [])
        self.assertEqual(m["snapshot"]["period_label"], M["C04"]["snapshot"]["period_label"])
        again = refresh.run(mini_config("C04"), self.data, registry=REGISTRY)
        self.assertFalse(json.loads((self.data / "status.json").read_text())["runs"][-1]["results"]["C04"]["new_data_since_last_run"])
        self.assertEqual(again["metrics"][0]["state"], "snapshot")

    def test_revisions_are_appended_not_overwritten(self):
        v1 = [obs(M["F03"], "2024-01-01", "2024-03-31", 1.6)]
        v2 = [obs(M["F03"], "2024-01-01", "2024-03-31", 1.4), obs(M["F03"], "2024-04-01", "2024-06-30", 3.0)]
        refresh.run(mini_config("F03"), self.data, registry={"fred_csv": lambda m: v1}, now="2026-01-01T00:00:00Z")
        refresh.run(mini_config("F03"), self.data, registry={"fred_csv": lambda m: v2}, now="2026-01-02T00:00:00Z")
        lines = [json.loads(l) for l in (self.data / "vintages" / "F03.jsonl").read_text().splitlines()]
        self.assertEqual([l["change"] for l in lines], ["new", "revision", "new"])
        self.assertEqual(lines[0]["observation"]["value"], 1.6)  # original vintage still on record
        self.assertEqual(lines[1]["replaces_revision_id"], lines[0]["observation"]["revision_id"])

    def test_unchanged_refresh_is_not_new_release(self):
        v = [obs(M["F02"], "2024-01-01", "2024-01-31", 3.7)]
        refresh.run(mini_config("F02"), self.data, registry={"bls_timeseries": lambda m: v}, now="2026-01-01T00:00:00Z")
        refresh.run(mini_config("F02"), self.data, registry={"bls_timeseries": lambda m: v}, now="2026-01-02T00:00:00Z")
        status = json.loads((self.data / "status.json").read_text())
        self.assertFalse(status["runs"][-1]["results"]["F02"]["new_data_since_last_run"])

    def test_all_null_source_is_a_failure(self):
        doc = refresh.run(mini_config("F02"), self.data,
                          registry={"bls_timeseries": lambda m: [obs(M["F02"], "2024-01-01", "2024-01-31", None)]})
        self.assertEqual(doc["metrics"][0]["state"], "failed")

    def test_invalid_schema_is_rejected(self):
        bad = [dict(obs(M["F02"], "2024-01-01", "2024-01-31", 3.7), value="3.7")]
        doc = refresh.run(mini_config("F02"), self.data, registry={"bls_timeseries": lambda m: bad})
        self.assertEqual(doc["metrics"][0]["state"], "failed")
        self.assertFalse((self.data / "observations" / "F02.json").exists())


class ComparisonTests(unittest.TestCase):
    def test_rates_use_percentage_points_without_relative_change(self):
        series = [obs(M["F02"], "2023-02-01", "2023-02-28", 3.6), obs(M["F02"], "2024-01-01", "2024-01-31", 3.7),
                  obs(M["F02"], "2024-02-01", "2024-02-29", 3.9)]
        c = refresh.comparisons(M["F02"], series)
        self.assertEqual(c[0]["label"], "previous month")
        self.assertAlmostEqual(c[0]["change"], 0.2)
        self.assertEqual(c[0]["change_unit"], "percentage points")
        self.assertNotIn("relative_change_pct", c[0])
        self.assertAlmostEqual(c[1]["change"], 0.3)

    def test_nsa_county_rate_only_year_over_year(self):
        series = [obs(M["C03"], "2023-02-01", "2023-02-28", 5.0), obs(M["C03"], "2024-01-01", "2024-01-31", 4.0),
                  obs(M["C03"], "2024-02-01", "2024-02-29", 4.5)]
        c = refresh.comparisons(M["C03"], series)
        self.assertEqual([x["label"] for x in c], ["same month a year earlier"])

    def test_acs_compares_non_overlapping_periods_only(self):
        series = [obs(M["L01"], f"{y - 4}-01-01", f"{y}-12-31", 1000.0 + y) for y in range(2013, 2024)]
        c = refresh.comparisons(M["L01"], series)
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["from_period_end"], "2018-12-31")
        self.assertIn("relative_change_pct", c[0])

    def test_missing_reference_is_skipped_not_zero(self):
        series = [obs(M["F02"], "2024-01-01", "2024-01-31", None), obs(M["F02"], "2024-02-01", "2024-02-29", 3.9)]
        self.assertEqual(refresh.comparisons(M["F02"], series), [])


class ConfigTests(unittest.TestCase):
    def test_snapshots_are_complete_and_flagged(self):
        from adapters.snapshot import fetch_snapshot
        snaps = [m for m in CONFIG["metrics"] if m["status"] == "snapshot"]
        self.assertTrue(snaps)
        for m in snaps:
            self.assertEqual(m["adapter"], "official_snapshot", m["metric_id"])
            obs = fetch_snapshot(m)
            self.assertEqual(validate_observations(obs), [], m["metric_id"])
            self.assertEqual(len(obs), 1)
            self.assertIn("reviewed_snapshot", obs[0]["quality_flags"])
            self.assertIn("not live", m["methodology"].lower(), m["metric_id"])
            self.assertTrue(m["snapshot"]["period_label"] and m["snapshot"]["as_published"])

    def test_twenty_unique_metrics(self):
        ids = [m["metric_id"] for m in CONFIG["metrics"]]
        self.assertEqual(len(ids), 20)
        self.assertEqual(len(set(ids)), 20)
        for prefix, geo in (("L", "1768003"), ("C", "17031"), ("S", "17"), ("F", "US")):
            self.assertEqual(sum(1 for m in CONFIG["metrics"] if m["metric_id"][0] == prefix and m["geography_id"] == geo), 5)

    def test_states_are_consistent(self):
        from adapters import REGISTRY
        for m in CONFIG["metrics"]:
            self.assertTrue(m["source_url"].startswith("https://"))
            if m["status"] in ("live", "snapshot"):
                self.assertIn(m["adapter"], REGISTRY, m["metric_id"])
            if m["status"] in ("blocked", "pending_source"):
                self.assertTrue(m["blocker"], m["metric_id"])
            if m.get("target"):
                self.assertTrue(m["target"]["source_url"].startswith("https://"))

    def test_published_data_validates(self):
        root = Path(__file__).parent.parent / "data" / "observations"
        for p in sorted(root.glob("*.json")) if root.exists() else []:
            self.assertEqual(validate_observations(json.loads(p.read_text())), [], p.name)


if __name__ == "__main__":
    unittest.main()
