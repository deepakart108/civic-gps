"""Civic GPS World Benchmarks refresh: how does the U.S. compare with its peers?

Fetches each World Bank indicator for every configured country, picks the
latest year in which all seven default countries (the U.S. and the six other
G7 members) have a published value, and writes data/benchmarks.json for the
World Benchmarks tab.

Rules (Deepak's spec, Dec 17, 2026):
- One shared year per indicator, chosen from the default group only.
- Optional countries (India, Brazil) are shown for that same year or marked
  not available for it; another year or a zero is never substituted.
- The peer median is the median of the six non-U.S. G7 members in that year.
  It is a reference, not a target, and optional countries never change it.

Follows the main refresh's approach: validate before publishing, keep the last
verified figures on failure (marked stale, with time and reason), never move
to an older year than the one already verified, never fill in a value.

Usage:  python -m pipeline.benchmarks [--data-dir data] [--config config/benchmarks.json]
Env:    CIVIC_GPS_SIMULATE_FAILURE=W01   make that indicator fail on purpose
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jsonschema import Draft202012Validator  # noqa: E402

from adapters.base import check_simulated_failure, utc_now  # noqa: E402
from adapters.worldbank import API_URL, fetch_country_series  # noqa: E402
from pipeline.refresh import OlderPeriodError, load_json, write_json  # noqa: E402

SCHEMA_PATH = ROOT / "schema" / "benchmarks.schema.json"
YEAR_RULE = "Latest year in which all seven default countries (the U.S. and the six other G7 members) have a published value."
NOTICE = ("Values come only from the World Bank's World Development Indicators. A country without a value for the "
          "shared year is shown as not available for that year, never with another year's figure or zero.")
PAUSE_BETWEEN_CALLS_SECONDS = 1.0
# The whole World Bank step gets this many seconds, split evenly between indicators, so it can
# never hold up the main refresh (refresh.yml also caps the step and lets the job continue).
TIME_BUDGET_SECONDS = 240


class BenchmarkError(Exception):
    """The fetched data cannot produce a valid benchmark."""


# ---------------------------------------------------------------- pure rules

def default_isos(config: dict) -> list[str]:
    return [c["iso3"] for c in config["countries"] if c["group"] == "default"]


def peer_isos(config: dict) -> list[str]:
    """The reference group: default countries other than the focus country (never optional ones)."""
    return [iso for iso in default_isos(config) if iso != config["focus"]]


def latest_common_year(series_by_iso: dict[str, dict[int, float | None]], isos: list[str]) -> int | None:
    """Latest year in which every country in `isos` has a non-null value, or None."""
    years = None
    for iso in isos:
        have = {y for y, v in (series_by_iso.get(iso) or {}).items() if v is not None}
        years = have if years is None else years & have
    return max(years) if years else None


def peer_median(values: list[float]) -> float:
    if not values or any(v is None for v in values):
        raise BenchmarkError("Peer median needs a value for every peer")
    return float(statistics.median(values))


def compute_indicator(ind: dict, config: dict, series_by_iso: dict[str, dict[int, float | None]]) -> dict:
    """Shared year, every country's value in that year (or None), and the peer median."""
    year = latest_common_year(series_by_iso, default_isos(config))
    if year is None:
        raise BenchmarkError(f"{ind['indicator_code']}: no year in which all default countries have a value")
    countries = []
    for c in config["countries"]:
        value = (series_by_iso.get(c["iso3"]) or {}).get(year)
        countries.append({"iso3": c["iso3"], "name": c["name"], "group": c["group"],
                          "focus": c["iso3"] == config["focus"], "value": value})
    peers = peer_isos(config)
    by_iso = {c["iso3"]: c["value"] for c in countries}
    return {
        "year": year,
        "reference": {"label": config["reference"]["label"], "value": peer_median([by_iso[i] for i in peers]),
                      "countries": peers},
        "countries": countries,
    }


# ---------------------------------------------------------------- validation

@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text()))


def validate_indicator(entry: dict, config: dict) -> list[str]:
    """Rules the schema cannot express. Empty list means valid."""
    errs = []
    bid = entry.get("benchmark_id")
    if entry["state"] == "failed":
        if any(c["value"] is not None for c in entry["countries"]) or entry["reference"]["value"] is not None:
            errs.append(f"{bid}: a failed indicator must not carry values")
        return errs
    year = entry["year"]
    if year is None:
        return [f"{bid}: {entry['state']} indicator has no year"]
    by_iso = {c["iso3"]: c for c in entry["countries"]}
    want = [c["iso3"] for c in config["countries"]]
    if list(by_iso) != want:
        errs.append(f"{bid}: countries {list(by_iso)} do not match the config {want}")
    for iso in default_isos(config):
        v = by_iso.get(iso, {}).get("value")
        if v is None:
            errs.append(f"{bid}: default country {iso} has no value for the shared year {year}")
        elif not math.isfinite(v) or v <= 0:
            errs.append(f"{bid}: {iso} value {v} is not a positive number")
    for iso, c in by_iso.items():
        if c["focus"] != (iso == config["focus"]):
            errs.append(f"{bid}: focus flag wrong for {iso}")
    ref = entry["reference"]
    if ref["countries"] != peer_isos(config):
        errs.append(f"{bid}: reference group {ref['countries']} is not the six non-U.S. G7 peers")
    if not errs:
        expected = peer_median([by_iso[i]["value"] for i in peer_isos(config)])
        if ref["value"] is None or abs(ref["value"] - expected) > 1e-9:
            errs.append(f"{bid}: peer median {ref['value']} does not match the peers' values ({expected})")
    return errs


def validate_benchmarks(doc: dict, config: dict) -> list[str]:
    errs = [f"{'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}"
            for e in _validator().iter_errors(doc)]
    if errs:
        return errs
    if doc["focus"] != config["focus"]:
        errs.append("focus country does not match the config")
    ids = [i["benchmark_id"] for i in doc["indicators"]]
    if ids != [i["benchmark_id"] for i in config["indicators"]]:
        errs.append(f"indicators {ids} do not match the config")
    for entry in doc["indicators"]:
        errs.extend(validate_indicator(entry, config))
    return errs


# ---------------------------------------------------------------- run

def _fetch_all(ind: dict, config: dict, fetch, pause) -> tuple[dict, str | None]:
    series_by_iso, updated = {}, set()
    for n, c in enumerate(config["countries"]):
        if n:
            pause(PAUSE_BETWEEN_CALLS_SECONDS)
        got = fetch(ind["indicator_code"], c["iso3"])
        series_by_iso[c["iso3"]] = got["series"]
        if got.get("last_updated"):
            updated.add(got["last_updated"])
    return series_by_iso, (max(updated) if updated else None)


def _meta(ind: dict) -> dict:
    return {k: ind[k] for k in ("benchmark_id", "indicator_code", "title", "unit", "unit_label", "decimals",
                                "definition", "source_owner", "source_url")} | {
        "api_url_template": API_URL.replace("{code}", ind["indicator_code"]).replace("&page={page}", ""),
        "year_rule": YEAR_RULE,
    }


def run(config: dict, data_dir: Path, fetch=None, now: str | None = None,
        pause=time.sleep, budget_seconds: float = TIME_BUDGET_SECONDS, clock=time.monotonic) -> dict:
    now = now or utc_now()
    per_indicator = budget_seconds / max(1, len(config["indicators"]))
    out_path = data_dir / "benchmarks.json"
    previous = {i["benchmark_id"]: i for i in load_json(out_path, {}).get("indicators", [])}
    entries = []
    for ind in config["indicators"]:
        bid = ind["benchmark_id"]
        prev = previous.get(bid)
        prev_ok = prev if prev and prev.get("state") in ("live", "stale") and prev.get("year") else None
        deadline = clock() + per_indicator
        get_series = fetch or (lambda code, iso3, _d=deadline: fetch_country_series(code, iso3, deadline=_d, clock=clock))
        try:
            check_simulated_failure(bid)
            series_by_iso, last_updated = _fetch_all(ind, config, get_series, pause)
            computed = compute_indicator(ind, config, series_by_iso)
            if prev_ok and computed["year"] < prev_ok["year"]:
                raise OlderPeriodError(f"Shared year {computed['year']} is older than verified {prev_ok['year']}")
            entry = _meta(ind) | computed | {
                "state": "live", "source_last_updated": last_updated, "retrieved_at": now,
                "last_attempt_at": now, "last_success_at": now, "failure_reason": None}
            errs = validate_indicator(entry, config)
            if errs:
                raise BenchmarkError("; ".join(errs[:5]))
        except Exception as exc:  # noqa: BLE001 - every failure is recorded, never raised
            reason = f"{type(exc).__name__}: {exc}"[:500]
            if prev_ok:
                entry = dict(prev_ok, **_meta(ind), state="stale", last_attempt_at=now, failure_reason=reason)
            else:
                entry = _meta(ind) | {
                    "state": "failed", "year": None,
                    "reference": {"label": config["reference"]["label"], "value": None, "countries": peer_isos(config)},
                    "countries": [{"iso3": c["iso3"], "name": c["name"], "group": c["group"],
                                   "focus": c["iso3"] == config["focus"], "value": None} for c in config["countries"]],
                    "source_last_updated": None, "retrieved_at": None, "last_attempt_at": now,
                    "last_success_at": None, "failure_reason": reason}
        entries.append(entry)
    doc = {"generated_at": now, "spec_version": "1.0", "question": config["question"], "notice": NOTICE,
           "focus": config["focus"], "reference": config["reference"], "indicators": entries}
    errs = validate_benchmarks(doc, config)
    if errs:
        # Should never happen: each entry was checked above. Refuse to publish rather than guess.
        raise BenchmarkError("Benchmarks failed validation: " + "; ".join(errs[:5]))
    write_json(out_path, doc)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    ap.add_argument("--config", default=str(ROOT / "config" / "benchmarks.json"))
    args = ap.parse_args(argv)
    config = json.loads(Path(args.config).read_text())
    doc = run(config, Path(args.data_dir))
    for i in doc["indicators"]:
        line = f"{i['benchmark_id']} {i['indicator_code']}: {i['state']}, year {i['year']}"
        print(line)
        # Every value in the run log, so a reviewer can check it against data.worldbank.org.
        for c in i["countries"]:
            print(f"  {c['iso3']}: {c['value']}")
        if i["reference"]["value"] is not None:
            print(f"  peer median: {i['reference']['value']}")
        if i["failure_reason"]:
            print(f"  {i['failure_reason']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
