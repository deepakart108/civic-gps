"""QA blockers CG-SCOUT-01 (older fallback must not replace newer data) and
CG-SCOUT-02 (no income changes across different dollar years)."""
import json
import tempfile
import unittest
from pathlib import Path

from adapters import base, census_sf
from adapters.base import make_observation
from pipeline import refresh

CONFIG = json.loads((Path(__file__).parent.parent / "config" / "metrics.json").read_text())
M = {m["metric_id"]: m for m in CONFIG["metrics"]}
PLACE, COUNTY = "1600000US1768003", "0500000US17031"

# Summary-file rows per ACS 5-year vintage: {year: {table: {geo: (estimate, moe)}}}
SF = {
    2019: {"B01003": {PLACE: (74000, 500), COUNTY: (5180000, 1000)},
           "B19013": {PLACE: (80000, 2500), COUNTY: (64660, 400)}},
    2023: {"B01003": {PLACE: (76100, 600), COUNTY: (5150000, 1000)},
           "B19013": {PLACE: (92000, 3000), COUNTY: (78000, 600)}},
    2024: {"B01003": {PLACE: (76868, 548), COUNTY: (5140000, 1000)},
           "B19013": {PLACE: (97514, 3306), COUNTY: (83498, 630)}},
    2025: {"B01003": {PLACE: (77300, 560), COUNTY: (5130000, 1000)},
           "B19013": {PLACE: (101000, 3400), COUNTY: (86000, 650)}},
}


def sf_source(available):
    """A fake www2.census.gov that serves only the listed vintages (others 404)."""
    def fetch(url):
        year = int(url.split("/summary_file/")[1].split("/")[0])
        table = url.rsplit("-", 1)[1].split(".")[0].upper()
        if year not in available or year not in SF:
            raise base.AdapterError("HTTP 404")
        rows = [f"GEO_ID|{table}_E001|{table}_M001"]
        rows += [f"{g}|{e}|{m}" for g, (e, m) in SF[year][table].items()]
        return iter(rows)
    return fetch


def registry(available, years=(2025, 2024, 2023)):
    def adapter(metric):
        census_sf._CACHE.clear()
        return census_sf.fetch_acs5_sf(metric, fetch_lines=sf_source(available), years=list(years))
    return {"census_acs5_sf": adapter}


def mini_config(*ids):
    return {"geographies": CONFIG["geographies"], "metrics": [M[i] for i in ids]}


class OlderFallbackNeverOverwritesTests(unittest.TestCase):
    """CG-SCOUT-01: verified 2020-2024 data, then the 2024 fetch fails and 2023 loads."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        # First run: 2025 not released yet, 2024 is the latest verified vintage.
        refresh.run(mini_config("L01", "L02"), self.data, registry=registry({2019, 2024}),
                    now="2026-12-16T23:02:00Z")
        self.vintage_lines = {mid: self._vintages(mid) for mid in ("L01", "L02")}

    def tearDown(self):
        self.tmp.cleanup()

    def _vintages(self, mid):
        return (self.data / "vintages" / f"{mid}.jsonl").read_text().splitlines()

    def _status(self):
        return json.loads((self.data / "status.json").read_text())

    def test_older_fallback_keeps_verified_2024_and_marks_stale(self):
        doc = refresh.run(mini_config("L01", "L02"), self.data, registry=registry({2019, 2023}),
                          now="2026-12-17T15:23:00Z")
        expected = {"L01": (76868, 548), "L02": (97514, 3306)}
        for m in doc["metrics"]:
            mid = m["metric_id"]
            with self.subTest(mid):
                self.assertEqual(m["state"], "stale")
                self.assertEqual(m["latest"]["period_end"], "2024-12-31")
                self.assertEqual((m["latest"]["value"], m["latest"]["margin_of_error"]), expected[mid])
                self.assertIn("/2024/", m["latest"]["source_url"])
                self.assertEqual(m["latest"]["ingestion_status"], "stale")
                self.assertEqual(m["last_success_at"], "2026-12-16T23:02:00Z")
                self.assertEqual(m["failure_reason"], "OlderPeriodError: Source returned older period "
                                                      "2023-12-31 than verified 2024-12-31")
                result = self._status()["runs"][-1]["results"][mid]
                self.assertEqual(result["outcome"], "failure")
                self.assertFalse(result["new_data_since_last_run"])
                self.assertTrue(result["kept_last_known_good"])
                # Nothing older was written to the published observations or the vintage log.
                saved = json.loads((self.data / "observations" / f"{mid}.json").read_text())
                self.assertEqual(saved[-1]["period_end"], "2024-12-31")
                self.assertEqual(self._vintages(mid), self.vintage_lines[mid])

    def test_unchanged_period_is_success_without_new_release(self):
        # 2025 still not out, 2024 loads again with the same values.
        doc = refresh.run(mini_config("L01", "L02"), self.data, registry=registry({2019, 2024}),
                          now="2026-12-17T15:23:00Z")
        for m in doc["metrics"]:
            with self.subTest(m["metric_id"]):
                self.assertEqual(m["state"], "live")
                self.assertEqual(m["latest"]["period_end"], "2024-12-31")
                self.assertEqual(m["last_success_at"], "2026-12-17T15:23:00Z")
                self.assertIsNone(m["failure_reason"])
                result = self._status()["runs"][-1]["results"][m["metric_id"]]
                self.assertEqual(result["outcome"], "success")
                self.assertFalse(result["new_data_since_last_run"])
                self.assertEqual(self._vintages(m["metric_id"]), self.vintage_lines[m["metric_id"]])

    def test_genuinely_newer_period_advances(self):
        doc = refresh.run(mini_config("L01", "L02"), self.data, registry=registry({2019, 2020, 2024, 2025}),
                          now="2027-12-10T15:23:00Z")
        expected = {"L01": 77300, "L02": 101000}
        for m in doc["metrics"]:
            with self.subTest(m["metric_id"]):
                self.assertEqual(m["state"], "live")
                self.assertEqual(m["latest"]["period_end"], "2025-12-31")
                self.assertEqual(m["latest"]["value"], expected[m["metric_id"]])
                result = self._status()["runs"][-1]["results"][m["metric_id"]]
                self.assertTrue(result["new_data_since_last_run"])
                self.assertGreater(len(self._vintages(m["metric_id"])), len(self.vintage_lines[m["metric_id"]]))


class IncomeDollarYearTests(unittest.TestCase):
    """CG-SCOUT-02: 2015-2019 (2019 dollars) vs 2020-2024 (2024 dollars) income."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_adapter_labels_each_vintage_with_its_own_dollar_year(self):
        census_sf._CACHE.clear()
        obs = census_sf.fetch_acs5_sf(M["L02"], fetch_lines=sf_source({2019, 2024}), years=[2024])
        self.assertEqual([o["price_basis"] for o in obs],
                         ["2019 inflation-adjusted dollars", "2024 inflation-adjusted dollars"])
        census_sf._CACHE.clear()
        pop = census_sf.fetch_acs5_sf(M["L01"], fetch_lines=sf_source({2019, 2024}), years=[2024])
        self.assertEqual({o["price_basis"] for o in pop}, {M["L01"]["price_basis"]})  # non-dollar metric unchanged

    def test_2019_and_2024_dollar_estimates_are_not_compared(self):
        doc = refresh.run(mini_config("L02", "C02"), self.data, registry=registry({2019, 2024}))
        expected = {"L02": (97514, 3306), "C02": (83498, 630)}
        for m in doc["metrics"]:
            with self.subTest(m["metric_id"]):
                self.assertEqual(m["comparisons"], [])
                self.assertEqual((m["latest"]["value"], m["latest"]["margin_of_error"]), expected[m["metric_id"]])
                self.assertEqual(m["latest"]["price_basis"], "2024 inflation-adjusted dollars")
                # The chart gets each point's dollar year, so it can refuse to connect them.
                self.assertEqual([h["price_basis"] for h in m["history"]],
                                 ["2019 inflation-adjusted dollars", "2024 inflation-adjusted dollars"])

    def test_comparison_needs_an_explicit_common_dollar_year(self):
        def o(start, end, value, basis):
            return dict(make_observation(M["L02"], value=value, period_start=start, period_end=end,
                                         retrieved_at="2026-01-01T00:00:00Z", source_url="https://example.gov/x",
                                         raw_vintage="test"), price_basis=basis)
        generic = M["L02"]["price_basis"]
        cases = {
            "different explicit years": ("2019 inflation-adjusted dollars", "2024 inflation-adjusted dollars", 0),
            "generic label only": (generic, generic, 0),
            "one side undocumented": (None, "2024 inflation-adjusted dollars", 0),
            "documented common year": ("2024 inflation-adjusted dollars", "2024 inflation-adjusted dollars", 1),
        }
        for name, (old_basis, new_basis, n) in cases.items():
            with self.subTest(name):
                series = [o("2015-01-01", "2019-12-31", 80000.0, old_basis),
                          o("2020-01-01", "2024-12-31", 97514.0, new_basis)]
                self.assertEqual(len(refresh.comparisons(M["L02"], series)), n)

    def test_population_comparisons_are_unaffected(self):
        doc = refresh.run(mini_config("L01"), self.data, registry=registry({2019, 2024}))
        self.assertEqual(len(doc["metrics"][0]["comparisons"]), 1)
        self.assertNotIn("price_basis", doc["metrics"][0]["history"][0])


if __name__ == "__main__":
    unittest.main()
