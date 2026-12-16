"""Census Data API adapter: ACS 5-year estimates.

As of December 2026 the Census Data API answers "Missing Key" without a (free) key. Without
CENSUS_API_KEY the adapter raises AdapterError and the metric stays
'blocked' with no value shown.
"""
from __future__ import annotations

import json
import os
import urllib.parse
from datetime import date

from .base import AdapterError, check_simulated_failure, http_get, make_observation, utc_now

API = "https://api.census.gov/data/{year}/acs/acs5"
# Census uses large negative sentinels for suppressed or unavailable estimates.
SENTINELS = {-999999999, -888888888, -666666666, -555555555, -333333333, -222222222}


def _num(v):
    if v is None:
        return None
    try:
        f = float(v)
    except ValueError:
        return None
    return None if int(f) in SENTINELS else f


def parse_response(payload: list, variable: str) -> tuple[float | None, float | None, str]:
    if not isinstance(payload, list) or len(payload) < 2:
        raise AdapterError("Census returned no rows")
    header, row = payload[0], payload[1]
    idx = {h: i for i, h in enumerate(header)}
    for need in (f"{variable}E", f"{variable}M", "NAME"):
        if need not in idx:
            raise AdapterError(f"Census response missing {need}")
    return _num(row[idx[f"{variable}E"]]), _num(row[idx[f"{variable}M"]]), row[idx["NAME"]]


def fetch_acs5(metric: dict, *, fetch=http_get, years: list[int] | None = None) -> list[dict]:
    check_simulated_failure(metric["metric_id"])
    key = os.environ.get("CENSUS_API_KEY", "").strip()
    if not key:
        raise AdapterError("CENSUS_API_KEY is not set; the Census Data API requires a key")
    p = metric["params"]
    var = p.get("api_variable") or p["variable"]
    retrieved = utc_now()
    this_year = date.today().year
    years = years or list(range(this_year - 1, 2009, -1))
    out = []
    for y in years:
        q = {"get": f"NAME,{var}E,{var}M", "for": p.get("api_geo") or p["geo"], "key": key}
        if p.get("api_in") or p.get("in"):
            q["in"] = p.get("api_in") or p["in"]
        public_q = {k: v for k, v in q.items() if k != "key"}
        public_url = API.format(year=y) + "?" + urllib.parse.urlencode(public_q, safe=":,")
        url = API.format(year=y) + "?" + urllib.parse.urlencode(q, safe=":,")
        try:
            payload = json.loads(fetch(url).decode("utf-8"))
        except (AdapterError, json.JSONDecodeError):
            continue  # that vintage is not published (yet) for this geography
        est, moe, _name = parse_response(payload, var)
        out.append(make_observation(
            metric, value=est, moe=moe, period_start=f"{y - 4}-01-01", period_end=f"{y}-12-31",
            retrieved_at=retrieved, source_url=public_url, raw_vintage=f"ACS 5-year {y - 4}-{y}",
            quality_flags=["five_year_estimate"] + ([] if est is not None else ["missing_in_source"])))
    if not out:
        raise AdapterError("No ACS 5-year vintages could be retrieved")
    out.sort(key=lambda o: o["period_end"])
    return out
