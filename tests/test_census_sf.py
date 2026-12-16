import json
import unittest
from pathlib import Path
from unittest import mock

from adapters import base, census_sf, treasury
from pipeline.validate import validate_observations

FIX = Path(__file__).parent / "fixtures"
CONFIG = json.loads((Path(__file__).parent.parent / "config" / "metrics.json").read_text())
M = {m["metric_id"]: m for m in CONFIG["metrics"]}


def lines_from(name, fail_years=()):
    text = (FIX / name).read_text().splitlines()

    def fetch(url):
        if any(f"/{y}/" in url for y in fail_years):
            raise base.AdapterError("404")
        return iter(text)
    return fetch


class CensusSummaryFileTests(unittest.TestCase):
    def setUp(self):
        census_sf._CACHE.clear()

    def test_place_estimate_and_moe(self):
        obs = census_sf.fetch_acs5_sf(M["L01"], fetch_lines=lines_from("census_sf_b01003.dat"), years=[2024])
        latest = obs[-1]
        self.assertEqual((latest["value"], latest["margin_of_error"]), (80.0, 5.0))
        self.assertEqual((latest["period_start"], latest["period_end"]), ("2020-01-01", "2024-12-31"))
        self.assertEqual(validate_observations(obs), [])

    def test_controlled_moe_is_null_with_flag_not_zero(self):
        obs = census_sf.fetch_acs5_sf(M["S01"], fetch_lines=lines_from("census_sf_b01003.dat"), years=[2024])
        self.assertIsNone(obs[-1]["margin_of_error"])
        self.assertIn("moe_controlled", obs[-1]["quality_flags"])

    def test_non_overlapping_earlier_vintage(self):
        obs = census_sf.fetch_acs5_sf(M["C01"], fetch_lines=lines_from("census_sf_b01003.dat"), years=[2024])
        self.assertEqual([o["period_end"] for o in obs], ["2019-12-31", "2024-12-31"])

    def test_falls_back_to_previous_year(self):
        obs = census_sf.fetch_acs5_sf(M["L01"], fetch_lines=lines_from("census_sf_b01003.dat", fail_years=[2025]),
                                      years=[2025, 2024])
        self.assertEqual(obs[-1]["period_end"], "2024-12-31")

    def test_html_or_wrong_layout_rejected(self):
        with self.assertRaises(base.AdapterError):
            census_sf.parse_lines(iter(["<html>Missing Key</html>"]), "B01003")

    def test_other_host_refused(self):
        with self.assertRaises(base.AdapterError):
            list(base.http_lines("https://example.com/x.dat"))


class TreasuryExactnessTests(unittest.TestCase):
    def test_exact_cents_and_zero_guard(self):
        rows = treasury.parse_response({"data": [{"record_date": "2026-12-14",
                                                  "tot_pub_debt_out_amt": "40813138718473.76",
                                                  "debt_held_public_amt": "0.00",
                                                  "intragov_hold_amt": "null"}]})
        self.assertEqual(rows[0]["total_text"], "40813138718473.76")
        self.assertEqual(f"{rows[0]['total']:.2f}", "40813138718473.76")
        self.assertIsNone(rows[0]["public"])      # legacy 0.00 breakout is not zero debt
        self.assertIsNone(rows[0]["intragov"])


if __name__ == "__main__":
    unittest.main()
