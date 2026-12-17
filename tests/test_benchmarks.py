"""World Benchmarks tab: World Bank adapter, shared year, peer median, gaps, last-known-good.

All numbers here are made up for testing. They are never published.
"""
import json
import os
import statistics
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from adapters import base, worldbank
from pipeline import benchmarks
from pipeline.refresh import OlderPeriodError

ROOT = Path(__file__).parent.parent
FIX = Path(__file__).parent / "fixtures"
CONFIG = json.loads((ROOT / "config" / "benchmarks.json").read_text())
DEFAULT = ["USA", "CAN", "FRA", "DEU", "ITA", "JPN", "GBR"]
PEERS = ["CAN", "FRA", "DEU", "ITA", "JPN", "GBR"]
NOW = "2030-02-01T00:00:00Z"


def series(**by_iso):
    """{iso: {year: value}} with made-up numbers."""
    return {iso: dict(v) for iso, v in by_iso.items()}


def full_series(year=2030, extra_years=(), base_value=10.0, optional=None):
    """Every default country has a value in `year` (and `extra_years`); optional ones per `optional`."""
    out = {}
    for n, iso in enumerate(DEFAULT):
        out[iso] = {y: base_value + n + (y - year) * 0.1 for y in (year, *extra_years)}
    for iso, vals in (optional or {"IND": {year: 5.0}, "BRA": {year: 6.0}}).items():
        out[iso] = dict(vals)
    return out


def fake_fetch(table):
    def fetch(code, iso3):
        if iso3 not in table:
            raise base.AdapterError(f"{iso3} {code}: source down")
        return {"series": table[iso3], "last_updated": "2030-01-15", "url": worldbank.api_url(code, iso3)}
    return fetch


def no_pause(_seconds):
    return None


class ConfigTests(unittest.TestCase):
    def test_config_matches_spec(self):
        self.assertEqual([c["iso3"] for c in CONFIG["countries"] if c["group"] == "default"], DEFAULT)
        self.assertEqual([c["iso3"] for c in CONFIG["countries"] if c["group"] == "optional"], ["IND", "BRA"])
        self.assertEqual(CONFIG["focus"], "USA")
        self.assertEqual(benchmarks.peer_isos(CONFIG), PEERS)
        codes = [i["indicator_code"] for i in CONFIG["indicators"]]
        self.assertEqual(codes, ["SP.DYN.LE00.IN", "NY.GDP.PCAP.PP.KD"])

    def test_gdp_is_labelled_output_not_income(self):
        gdp = next(i for i in CONFIG["indicators"] if i["indicator_code"] == "NY.GDP.PCAP.PP.KD")
        self.assertIn("output per person", gdp["title"].lower())
        self.assertIn("constant 2021 international dollars", gdp["unit_label"])
        self.assertIn("not household income", gdp["definition"])
        self.assertNotIn("income", gdp["title"].lower())

    def test_world_bank_host_is_allowed(self):
        self.assertIn("api.worldbank.org", base.ALLOWED_HOSTS)

    def test_published_benchmarks_validate(self):
        path = ROOT / "data" / "benchmarks.json"
        if path.exists():
            self.assertEqual(benchmarks.validate_benchmarks(json.loads(path.read_text()), CONFIG), [])


class AdapterTests(unittest.TestCase):
    def test_parse_page_keeps_nulls_and_years(self):
        header, rows = worldbank.parse_page(json.loads((FIX / "worldbank_page.json").read_text()),
                                            "SP.DYN.LE00.IN", "USA")
        self.assertEqual(header["lastupdated"], "2030-01-15")
        self.assertEqual(rows, {2031: None, 2030: 11.5, 2029: 11.25, 2028: 11.0})

    def test_parse_page_rejects_wrong_country_or_indicator(self):
        payload = json.loads((FIX / "worldbank_page.json").read_text())
        with self.assertRaises(base.AdapterError):
            worldbank.parse_page(payload, "SP.DYN.LE00.IN", "CAN")
        with self.assertRaises(base.AdapterError):
            worldbank.parse_page(payload, "NY.GDP.PCAP.PP.KD", "USA")

    def test_parse_page_rejects_bad_values(self):
        def page(value, date="2030"):
            return [{"page": 1, "pages": 1}, [{"indicator": {"id": "X"}, "countryiso3code": "USA",
                                                "date": date, "value": value}]]
        for bad in ("11.5", True, float("nan")):
            with self.assertRaises(base.AdapterError, msg=repr(bad)):
                worldbank.parse_page(page(bad), "X", "USA")
        with self.assertRaises(base.AdapterError):
            worldbank.parse_page(page(1.0, date="2030Q1"), "X", "USA")
        with self.assertRaises(base.AdapterError):
            worldbank.parse_page([{"message": [{"id": "120", "value": "Invalid value"}]}], "X", "USA")

    def test_error_page_is_retried_then_succeeds(self):
        bodies = [(FIX / "worldbank_error_page.html").read_bytes(), (FIX / "worldbank_page.json").read_bytes()]
        slept = []
        got = worldbank.fetch_country_series("SP.DYN.LE00.IN", "USA", get=lambda url: bodies.pop(0),
                                             sleep=slept.append)
        self.assertEqual(got["series"][2030], 11.5)
        self.assertEqual(slept, [worldbank.RETRY_PAUSE_SECONDS])

    def test_error_page_every_time_raises(self):
        html = (FIX / "worldbank_error_page.html").read_bytes()
        with self.assertRaises(base.AdapterError):
            worldbank.fetch_country_series("SP.DYN.LE00.IN", "USA", get=lambda url: html, sleep=no_pause)

    def test_time_budget_stops_retries(self):
        html = (FIX / "worldbank_error_page.html").read_bytes()
        t = [0.0]
        calls = []

        def get(url):
            calls.append(url)
            t[0] += 100  # each call is slow
            return html
        with self.assertRaises(worldbank.TimeBudgetExceeded):
            worldbank.fetch_country_series("SP.DYN.LE00.IN", "USA", get=get, sleep=no_pause,
                                           deadline=50.0, clock=lambda: t[0])
        self.assertEqual(len(calls), 1)  # no retry after the budget ran out

    def test_api_url_is_on_allowlisted_host(self):
        url = worldbank.api_url("SP.DYN.LE00.IN", "USA")
        self.assertTrue(url.startswith("https://api.worldbank.org/v2/country/USA/indicator/SP.DYN.LE00.IN?"))


class SharedYearTests(unittest.TestCase):
    def test_latest_year_all_defaults_have(self):
        s = full_series(2029, extra_years=(2028,))
        s["USA"][2030] = 12.0  # only the U.S. has 2030
        s["IND"][2031] = 9.0   # an optional country's newer year must not move the shared year
        self.assertEqual(benchmarks.latest_common_year(s, DEFAULT), 2029)

    def test_null_in_one_default_country_moves_year_back(self):
        s = full_series(2030, extra_years=(2029,))
        s["JPN"][2030] = None
        self.assertEqual(benchmarks.latest_common_year(s, DEFAULT), 2029)

    def test_no_common_year(self):
        s = {"USA": {2030: 1.0}, "CAN": {2029: 1.0}}
        self.assertIsNone(benchmarks.latest_common_year(s, ["USA", "CAN"]))
        self.assertIsNone(benchmarks.latest_common_year({}, ["USA"]))


class PeerMedianTests(unittest.TestCase):
    def ind(self):
        return CONFIG["indicators"][0]

    def test_median_of_six_peers_excludes_us(self):
        s = full_series(2030)
        s["USA"][2030] = 1000.0  # an extreme U.S. value must not move the reference
        got = benchmarks.compute_indicator(self.ind(), CONFIG, s)
        self.assertEqual(got["reference"]["countries"], PEERS)
        self.assertEqual(got["reference"]["value"], statistics.median(s[i][2030] for i in PEERS))
        # Six values: average of the 3rd and 4th.
        vals = sorted(s[i][2030] for i in PEERS)
        self.assertAlmostEqual(got["reference"]["value"], (vals[2] + vals[3]) / 2)

    def test_optional_countries_never_change_median(self):
        a = benchmarks.compute_indicator(self.ind(), CONFIG, full_series(2030, optional={"IND": {2030: 1.0}, "BRA": {2030: 2.0}}))
        b = benchmarks.compute_indicator(self.ind(), CONFIG, full_series(2030, optional={"IND": {2030: 99.0}, "BRA": {2030: 98.0}}))
        c = benchmarks.compute_indicator(self.ind(), CONFIG, full_series(2030, optional={"IND": {}, "BRA": {}}))
        self.assertEqual(a["reference"]["value"], b["reference"]["value"])
        self.assertEqual(a["reference"]["value"], c["reference"]["value"])
        self.assertNotIn("IND", a["reference"]["countries"])
        self.assertNotIn("BRA", a["reference"]["countries"])

    def test_peer_median_needs_every_peer(self):
        with self.assertRaises(benchmarks.BenchmarkError):
            benchmarks.peer_median([1.0, None])


class MissingValueTests(unittest.TestCase):
    def test_optional_country_without_shared_year_is_none_not_other_year_or_zero(self):
        s = full_series(2030, extra_years=(2029,), optional={"IND": {2029: 7.0}, "BRA": {2030: None, 2029: 8.0}})
        got = benchmarks.compute_indicator(CONFIG["indicators"][0], CONFIG, s)
        by = {c["iso3"]: c for c in got["countries"]}
        self.assertEqual(got["year"], 2030)
        self.assertIsNone(by["IND"]["value"])
        self.assertIsNone(by["BRA"]["value"])
        self.assertEqual(by["USA"]["value"], s["USA"][2030])

    def test_focus_flag_only_on_us(self):
        got = benchmarks.compute_indicator(CONFIG["indicators"][0], CONFIG, full_series(2030))
        self.assertEqual([c["iso3"] for c in got["countries"] if c["focus"]], ["USA"])

    def test_validation_rejects_missing_default_value(self):
        got = benchmarks.compute_indicator(CONFIG["indicators"][0], CONFIG, full_series(2030))
        entry = benchmarks._meta(CONFIG["indicators"][0]) | got | {
            "state": "live", "source_last_updated": None, "retrieved_at": NOW, "last_attempt_at": NOW,
            "last_success_at": NOW, "failure_reason": None}
        self.assertEqual(benchmarks.validate_indicator(entry, CONFIG), [])
        entry["countries"][1]["value"] = None
        self.assertTrue(benchmarks.validate_indicator(entry, CONFIG))

    def test_validation_rejects_wrong_median(self):
        got = benchmarks.compute_indicator(CONFIG["indicators"][0], CONFIG, full_series(2030))
        entry = benchmarks._meta(CONFIG["indicators"][0]) | got | {
            "state": "live", "source_last_updated": None, "retrieved_at": NOW, "last_attempt_at": NOW,
            "last_success_at": NOW, "failure_reason": None}
        entry["reference"]["value"] += 1
        self.assertTrue(any("peer median" in e for e in benchmarks.validate_indicator(entry, CONFIG)))


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, table, now=NOW):
        return benchmarks.run(CONFIG, self.data, fetch=fake_fetch(table), now=now, pause=no_pause)

    def test_good_run_writes_valid_file(self):
        doc = self.run_with(full_series(2030))
        self.assertEqual(benchmarks.validate_benchmarks(doc, CONFIG), [])
        on_disk = json.loads((self.data / "benchmarks.json").read_text())
        self.assertEqual(on_disk, doc)
        self.assertEqual([i["state"] for i in doc["indicators"]], ["live", "live"])
        self.assertEqual({i["year"] for i in doc["indicators"]}, {2030})

    def test_first_failure_is_failed_with_no_values(self):
        doc = self.run_with({})
        for i in doc["indicators"]:
            self.assertEqual(i["state"], "failed")
            self.assertIsNone(i["year"])
            self.assertTrue(all(c["value"] is None for c in i["countries"]))
            self.assertIn("source down", i["failure_reason"])
        self.assertEqual(benchmarks.validate_benchmarks(doc, CONFIG), [])

    def test_failure_keeps_last_known_good_marked_stale(self):
        first = self.run_with(full_series(2030))
        table = full_series(2031)
        del table["FRA"]  # one country fails: the whole indicator keeps its old, complete figures
        doc = self.run_with(table, now="2030-03-01T00:00:00Z")
        for old, new in zip(first["indicators"], doc["indicators"]):
            self.assertEqual(new["state"], "stale")
            self.assertEqual(new["year"], 2030)
            self.assertEqual(new["countries"], old["countries"])
            self.assertEqual(new["last_success_at"], NOW)
            self.assertEqual(new["last_attempt_at"], "2030-03-01T00:00:00Z")
        self.assertEqual(benchmarks.validate_benchmarks(doc, CONFIG), [])

    def test_never_moves_to_an_older_shared_year(self):
        self.run_with(full_series(2030))
        doc = self.run_with(full_series(2029), now="2030-03-01T00:00:00Z")
        for i in doc["indicators"]:
            self.assertEqual(i["state"], "stale")
            self.assertEqual(i["year"], 2030)
            self.assertIn(OlderPeriodError.__name__, i["failure_reason"])

    def test_newer_year_replaces_older(self):
        self.run_with(full_series(2029))
        doc = self.run_with(full_series(2030), now="2030-03-01T00:00:00Z")
        self.assertEqual({i["year"] for i in doc["indicators"]}, {2030})
        self.assertEqual({i["state"] for i in doc["indicators"]}, {"live"})

    def test_simulated_failure_marks_only_that_indicator(self):
        self.run_with(full_series(2030))
        with mock.patch.dict(os.environ, {"CIVIC_GPS_SIMULATE_FAILURE": "W02"}):
            doc = self.run_with(full_series(2030), now="2030-03-01T00:00:00Z")
        self.assertEqual([i["state"] for i in doc["indicators"]], ["live", "stale"])
        self.assertIn("Simulated", doc["indicators"][1]["failure_reason"])

    def test_time_budget_is_split_between_indicators(self):
        t = [0.0]
        seen = []

        def slow_get(url):
            seen.append(url)
            t[0] += 1000  # one call uses far more than the budget
            raise base.AdapterError("slow")
        with mock.patch.object(worldbank, "http_get", slow_get):
            doc = benchmarks.run(CONFIG, self.data, now=NOW, pause=no_pause, budget_seconds=300,
                                 clock=lambda: t[0])
        self.assertEqual({i["state"] for i in doc["indicators"]}, {"failed"})
        # One call per indicator, then each stops: the first indicator can't use up the second's time.
        self.assertEqual(len(seen), 2)
        self.assertIn("time budget", doc["indicators"][0]["failure_reason"])

    def test_no_common_year_fails_cleanly(self):
        table = full_series(2030)
        table["ITA"] = {2030: None}
        doc = self.run_with(table)
        self.assertEqual({i["state"] for i in doc["indicators"]}, {"failed"})
        self.assertIn("no year", doc["indicators"][0]["failure_reason"])

    def test_schema_rejects_tampered_file(self):
        doc = self.run_with(full_series(2030))
        bad = json.loads(json.dumps(doc))
        bad["indicators"][0]["source_url"] = "http://example.com/"
        self.assertTrue(benchmarks.validate_benchmarks(bad, CONFIG))
        bad = json.loads(json.dumps(doc))
        bad["indicators"][0]["countries"][0]["extra"] = 1
        self.assertTrue(benchmarks.validate_benchmarks(bad, CONFIG))


if __name__ == "__main__":
    unittest.main()
