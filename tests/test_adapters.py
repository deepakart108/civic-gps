import json
import os
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from adapters import base, bls, census, fred, treasury
from pipeline.validate import validate_observations

FIX = Path(__file__).parent / "fixtures"
CONFIG = json.loads((Path(__file__).parent.parent / "config" / "metrics.json").read_text())
M = {m["metric_id"]: m for m in CONFIG["metrics"]}
# F02 now comes from BLS; this FRED-shaped copy keeps the FRED parser tests on the UNRATE fixture.
FRED_UNRATE = dict(M["F02"], adapter="fred_csv", params={"series_id": "UNRATE"})


def fixture_fetch(name):
    data = (FIX / name).read_bytes()
    return lambda url, **kw: data


class FredTests(unittest.TestCase):
    def test_parse_marks_missing_as_none(self):
        rows = fred.parse_csv((FIX / "fred_unrate.csv").read_text(), "UNRATE")
        self.assertEqual(rows[2], ("2024-03-01", None))
        self.assertEqual(rows[-1], ("2024-04-01", 3.3))

    def test_old_header_format_accepted(self):
        rows = fred.parse_csv("DATE,UNRATE\n2024-01-01,3.0\n", "UNRATE")
        self.assertEqual(rows, [("2024-01-01", 3.0)])

    def test_wrong_series_header_rejected(self):
        with self.assertRaises(base.AdapterError):
            fred.parse_csv("observation_date,PAYEMS\n2024-01-01,1\n", "UNRATE")

    def test_yoy_formula(self):
        rows = fred.parse_csv((FIX / "fred_pcepi.csv").read_text(), "PCEPI")
        out = dict(fred.yoy_pct(rows))
        self.assertAlmostEqual(out["2024-01-01"], 2.0)       # 100 x (102/100 - 1)
        self.assertIsNone(out["2024-02-01"])                  # missing index stays null, never zero

    def test_fetch_series_valid_schema(self):
        obs = fred.fetch_series(FRED_UNRATE, fetch=fixture_fetch("fred_unrate.csv"))
        self.assertEqual(validate_observations(obs), [])
        self.assertEqual(obs[0]["period_end"], "2024-01-31")
        self.assertIn("missing_in_source", obs[2]["quality_flags"])

    def test_pce_flags_derived(self):
        obs = fred.fetch_series(M["F01"], fetch=fixture_fetch("fred_pcepi.csv"))
        self.assertTrue(all("derived_by_civic_gps" in o["quality_flags"] for o in obs))
        self.assertEqual(validate_observations(obs), [])

    def test_range_keeps_only_changes(self):
        lo = b"observation_date,DFEDTARL\n2024-01-01,5.25\n2024-01-02,5.25\n2024-01-03,5.00\n2024-01-04,5.00\n"
        hi = b"observation_date,DFEDTARU\n2024-01-01,5.50\n2024-01-02,5.50\n2024-01-03,5.25\n2024-01-04,5.25\n"
        obs = fred.fetch_range(M["F04"], fetch=lambda url, **kw: lo if "DFEDTARL" in url else hi)
        self.assertEqual([o["period_start"] for o in obs], ["2024-01-01", "2024-01-03", "2024-01-04"])
        self.assertEqual((obs[1]["value_lower"], obs[1]["value"]), (5.0, 5.25))
        self.assertEqual(validate_observations(obs), [])


class BlsTests(unittest.TestCase):
    def test_parse_skips_annual_and_flags_preliminary(self):
        rows = bls.parse_response(json.loads((FIX / "bls_laus.json").read_text()), "LASST170000000000003")
        self.assertEqual([r["date"] for r in rows], ["2023-03-01", "2024-02-01", "2024-03-01"])
        self.assertIsNone(rows[1]["value"])
        self.assertTrue(rows[2]["preliminary"])
        self.assertFalse(rows[0]["preliminary"])

    def test_failed_status_raises(self):
        with self.assertRaises(base.AdapterError):
            bls.parse_response({"status": "REQUEST_NOT_PROCESSED", "message": ["limit"]}, "X")

    def test_fetch_valid(self):
        with mock.patch.dict(os.environ, {"BLS_API_KEY": ""}):
            obs = bls.fetch_series(M["S02"], fetch=fixture_fetch("bls_laus.json"))
        self.assertEqual(validate_observations(obs), [])
        self.assertEqual(obs[-1]["quality_flags"], ["preliminary"])


class TreasuryTests(unittest.TestCase):
    def test_parse_and_components(self):
        rows = treasury.parse_response(json.loads((FIX / "treasury_debt.json").read_text()))
        self.assertEqual(rows[-1]["total"], 300.5)
        self.assertEqual(rows[0]["date"], "2022-05-02")

    def test_thin_history_keeps_month_ends_before_cutoff(self):
        rows = treasury.parse_response(json.loads((FIX / "treasury_debt.json").read_text()))
        kept = treasury.thin_history(rows, today=date(2024, 3, 2))
        self.assertEqual([r["date"] for r in kept], ["2022-05-31", "2024-02-29", "2024-03-01"])

    def test_fetch_valid(self):
        obs = treasury.fetch_debt(M["F05"], fetch=fixture_fetch("treasury_debt.json"))
        self.assertEqual(validate_observations(obs), [])
        self.assertIn("debt_held_by_public", obs[-1]["components"])


class CensusTests(unittest.TestCase):
    def test_requires_key(self):
        with mock.patch.dict(os.environ, {"CENSUS_API_KEY": ""}):
            with self.assertRaises(base.AdapterError):
                census.fetch_acs5(M["L01"], fetch=fixture_fetch("census_acs5.json"))

    def test_sentinel_becomes_null(self):
        est, moe, _ = census.parse_response([["NAME", "B19013_001E", "B19013_001M"], ["x", "-666666666", "-222222222"]], "B19013_001")
        self.assertIsNone(est)
        self.assertIsNone(moe)

    def test_key_never_in_output(self):
        with mock.patch.dict(os.environ, {"CENSUS_API_KEY": "SECRET123"}):
            obs = census.fetch_acs5(M["L01"], fetch=fixture_fetch("census_acs5.json"), years=[2023])
        self.assertNotIn("SECRET123", json.dumps(obs))
        self.assertEqual(obs[0]["margin_of_error"], 50.0)
        self.assertEqual((obs[0]["period_start"], obs[0]["period_end"]), ("2019-01-01", "2023-12-31"))
        self.assertEqual(validate_observations(obs), [])


class SafetyTests(unittest.TestCase):
    def test_allowlist_refuses_other_hosts(self):
        with self.assertRaises(base.AdapterError):
            base.http_get("https://example.com/data.json")

    def test_simulated_failure(self):
        with mock.patch.dict(os.environ, {"CIVIC_GPS_SIMULATE_FAILURE": "F02"}):
            with self.assertRaises(base.SimulatedFailure):
                fred.fetch_series(FRED_UNRATE, fetch=fixture_fetch("fred_unrate.csv"))


class _Resp:
    def __init__(self, body):
        self.body = body

    def read(self, n=-1):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _forbidden(url):
    import urllib.error
    return urllib.error.HTTPError(url, 403, "Forbidden", {}, None)


class HttpRetryTests(unittest.TestCase):
    def setUp(self):
        base._last_request_at.clear()

    def test_fred_403_is_retried_then_served(self):
        url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE"
        calls = []

        def urlopen(req, timeout):
            calls.append(timeout)
            if len(calls) < 3:
                raise _forbidden(url)
            return _Resp(b"ok")

        sleeps = []
        with mock.patch("urllib.request.urlopen", urlopen):
            self.assertEqual(base.http_get(url, sleep=sleeps.append), b"ok")
        self.assertEqual(len(calls), 3)
        self.assertEqual(len([s for s in sleeps if s >= 5]), 2)  # two jittered 403 back-offs

    def test_fred_403_gives_up_after_bounded_attempts(self):
        url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE"
        calls = []

        def urlopen(req, timeout):
            calls.append(1)
            raise _forbidden(url)

        with mock.patch("urllib.request.urlopen", urlopen):
            with self.assertRaises(base.AdapterError):
                base.http_get(url, sleep=lambda s: None)
        self.assertEqual(len(calls), base.FORBIDDEN_ATTEMPTS)

    def test_403_from_other_hosts_is_not_retried(self):
        url = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
        calls = []

        def urlopen(req, timeout):
            calls.append(1)
            raise _forbidden(url)

        with mock.patch("urllib.request.urlopen", urlopen):
            with self.assertRaises(base.AdapterError):
                base.http_get(url, sleep=lambda s: None)
        self.assertEqual(len(calls), 1)

    def test_treasury_gets_longer_timeout(self):
        seen = []

        def urlopen(req, timeout):
            seen.append(timeout)
            return _Resp(b"{}")

        with mock.patch("urllib.request.urlopen", urlopen):
            base.http_get("https://api.fiscaldata.treasury.gov/x", sleep=lambda s: None)
        self.assertEqual(seen, [60])

    def test_fred_requests_are_spaced(self):
        waits = []
        now = [100.0]
        base._pace("fred.stlouisfed.org", sleep=waits.append, clock=lambda: now[0])
        now[0] += 0.5
        base._pace("fred.stlouisfed.org", sleep=waits.append, clock=lambda: now[0])
        self.assertEqual(waits, [1.5])


class FredApiTests(unittest.TestCase):
    PAYLOAD = json.dumps({"observations": [
        {"date": "2024-01-01", "value": "3.7"}, {"date": "2024-02-01", "value": "."},
        {"date": "2024-03-01", "value": "3.9"}]}).encode()

    def test_api_used_when_key_set_and_key_never_in_output(self):
        urls = []

        def fetch(url, **kw):
            urls.append(url)
            return self.PAYLOAD

        with mock.patch.dict(os.environ, {"FRED_API_KEY": "SECRETKEY123"}):
            out = fred.fetch_series(FRED_UNRATE, fetch=fetch)
        self.assertTrue(urls[0].startswith("https://api.stlouisfed.org/fred/series/observations?"))
        self.assertIn("series_id=UNRATE", urls[0])
        self.assertNotIn("SECRETKEY123", json.dumps(out))
        self.assertEqual([o["value"] for o in out], [3.7, None, 3.9])
        self.assertEqual(validate_observations(out), [])

    def test_csv_used_without_key(self):
        urls = []

        def fetch(url, **kw):
            urls.append(url)
            return (FIX / "fred_unrate.csv").read_bytes()

        with mock.patch.dict(os.environ, {"FRED_API_KEY": ""}):
            fred.fetch_series(FRED_UNRATE, fetch=fetch)
        self.assertTrue(urls[0].startswith("https://fred.stlouisfed.org/graph/fredgraph.csv"))

    def test_api_error_is_adapter_error(self):
        with self.assertRaises(base.AdapterError):
            fred.parse_api({"error_code": 400, "error_message": "Bad Request."}, "UNRATE")

    def test_api_host_allowed(self):
        self.assertIn("api.stlouisfed.org", base.ALLOWED_HOSTS)


if __name__ == "__main__":
    unittest.main()
