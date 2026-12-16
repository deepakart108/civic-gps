"""BLS Public Data API adapter (Local Area Unemployment Statistics)."""
from __future__ import annotations

import json
import os

from .base import AdapterError, check_simulated_failure, http_get, make_observation, utc_now
from .periods import month_end

V1_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/{sid}"
V2_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"


def parse_response(payload: dict, series_id: str) -> list[dict]:
    """Return [{'date','value','preliminary'}] for monthly periods M01-M12, oldest first."""
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise AdapterError(f"BLS status {payload.get('status')}: {payload.get('message')}")
    series = (payload.get("Results") or {}).get("series") or []
    match = [s for s in series if s.get("seriesID") == series_id]
    if not match:
        raise AdapterError(f"BLS response has no series {series_id}")
    rows = []
    for item in match[0].get("data", []):
        period = item.get("period", "")
        if not (period.startswith("M") and period != "M13"):
            continue  # skip annual averages
        raw = (item.get("value") or "").strip()
        try:
            value = float(raw)
        except ValueError:
            value = None  # e.g. "-" for unavailable
        codes = {f.get("code") for f in item.get("footnotes", []) if f}
        rows.append({
            "date": f"{int(item['year']):04d}-{int(period[1:]):02d}-01",
            "value": value,
            "preliminary": "P" in codes,
        })
    rows.sort(key=lambda r: r["date"])
    if not rows:
        raise AdapterError(f"No monthly observations for {series_id}")
    return rows


def fetch_series(metric: dict, *, fetch=http_get) -> list[dict]:
    check_simulated_failure(metric["metric_id"])
    sid = metric["params"]["series_id"]
    retrieved = utc_now()
    key = os.environ.get("BLS_API_KEY", "").strip()
    if key:
        # v2 with a registration key: up to 20 years per request.
        from datetime import date
        end = date.today().year
        body = json.dumps({"seriesid": [sid], "startyear": str(end - 15), "endyear": str(end),
                           "registrationkey": key}).encode()
        raw = fetch(V2_URL, data=body, headers={"Content-Type": "application/json"})
        source_url = f"https://data.bls.gov/timeseries/{sid}"
    else:
        raw = fetch(V1_URL.format(sid=sid))
        source_url = V1_URL.format(sid=sid)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise AdapterError(f"Invalid JSON from BLS: {exc}") from exc
    rows = parse_response(payload, sid)
    out = []
    for r in rows:
        y, m, _ = (int(x) for x in r["date"].split("-"))
        flags = []
        if r["preliminary"]:
            flags.append("preliminary")
        if r["value"] is None:
            flags.append("missing_in_source")
        out.append(make_observation(metric, value=r["value"], period_start=r["date"], period_end=month_end(y, m),
                                    retrieved_at=retrieved, source_url=source_url,
                                    raw_vintage=f"BLS {sid} retrieved {retrieved}", quality_flags=flags))
    return out
