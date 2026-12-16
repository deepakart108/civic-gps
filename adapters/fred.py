"""FRED adapter (Federal Reserve Bank of St. Louis).

Uses the public fredgraph.csv download, which needs no API key. FRED
redistributes official BEA, BLS and Federal Reserve series; the original
owner is recorded in metrics.json as source_owner.
"""
from __future__ import annotations

import csv
import io

from .base import AdapterError, check_simulated_failure, http_get, make_observation, utc_now
from .periods import infer_freq, period_end

CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"


def parse_csv(text: str, series_id: str) -> list[tuple[str, float | None]]:
    """Return [(date, value or None)] in date order. FRED marks missing values with '.'."""
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration as exc:
        raise AdapterError("Empty FRED response") from exc
    if len(header) < 2 or header[1].strip() != series_id:
        raise AdapterError(f"Unexpected FRED header {header!r} for {series_id}")
    rows = []
    for row in reader:
        if len(row) < 2 or not row[0]:
            continue
        d, v = row[0].strip(), row[1].strip()
        if v in ("", "."):
            rows.append((d, None))
            continue
        try:
            rows.append((d, float(v)))
        except ValueError as exc:
            raise AdapterError(f"Non-numeric FRED value {v!r} on {d}") from exc
    rows.sort(key=lambda r: r[0])
    if not rows:
        raise AdapterError(f"No observations in FRED series {series_id}")
    return rows


def yoy_pct(rows: list[tuple[str, float | None]]) -> list[tuple[str, float | None]]:
    """100 x (index_t / index_t-12 - 1) for monthly rows; None if either side is missing."""
    by_date = dict(rows)
    out = []
    for d, v in rows:
        y, m, day = d.split("-")
        prior = f"{int(y) - 1:04d}-{m}-{day}"
        if prior not in by_date:
            continue
        p = by_date[prior]
        out.append((d, None if (v is None or p in (None, 0)) else round(100.0 * (v / p - 1.0), 4)))
    return out


def _series_obs(metric, rows, sid, retrieved, freq, flags=()):
    url = CSV_URL.format(sid=sid)
    return [
        make_observation(metric, value=v, period_start=d, period_end=period_end(d, freq),
                         retrieved_at=retrieved, source_url=url, raw_vintage=f"FRED {sid} retrieved {retrieved}",
                         quality_flags=list(flags) + ([] if v is not None else ["missing_in_source"]))
        for d, v in rows
    ]


def fetch_series(metric: dict, *, fetch=http_get) -> list[dict]:
    check_simulated_failure(metric["metric_id"])
    sid = metric["params"]["series_id"]
    retrieved = utc_now()
    rows = parse_csv(fetch(CSV_URL.format(sid=sid)).decode("utf-8"), sid)
    freq = infer_freq([d for d, _ in rows])
    flags = []
    if metric["params"].get("transform") == "yoy_pct":
        rows = yoy_pct(rows)
        flags.append("derived_by_civic_gps")
    return _series_obs(metric, rows, sid, retrieved, freq, flags)


def fetch_range(metric: dict, *, fetch=http_get) -> list[dict]:
    """Federal funds target range: keep only the days the range changed, plus the latest day."""
    check_simulated_failure(metric["metric_id"])
    lo_id, hi_id = metric["params"]["lower_series_id"], metric["params"]["upper_series_id"]
    retrieved = utc_now()
    lo = dict(parse_csv(fetch(CSV_URL.format(sid=lo_id)).decode("utf-8"), lo_id))
    hi = dict(parse_csv(fetch(CSV_URL.format(sid=hi_id)).decode("utf-8"), hi_id))
    dates = sorted(set(lo) & set(hi))
    if not dates:
        raise AdapterError("No overlapping dates for the target range bounds")
    out, prev = [], None
    for i, d in enumerate(dates):
        pair = (lo[d], hi[d])
        if pair != prev or i == len(dates) - 1:
            out.append(make_observation(
                metric, value=pair[1], value_lower=pair[0], period_start=d, period_end=d,
                retrieved_at=retrieved, source_url=CSV_URL.format(sid=hi_id),
                raw_vintage=f"FRED {lo_id}+{hi_id} retrieved {retrieved}",
                quality_flags=[] if None not in pair else ["missing_in_source"]))
            prev = pair
    return out
