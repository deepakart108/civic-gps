"""Census ACS 5-year table-based Summary File adapter (no key).

Scout's source registry (Dec 16, 2026) tested these pipe-delimited files on
www2.census.gov: header row with GEO_ID and <TABLE>_E001 / <TABLE>_M001
columns. Each file is roughly 17-18 MB, so it is streamed and only the rows
for Illinois geographies are kept, cached for the rest of the run.
The keyed Census Data API adapter (census.py) remains as an alternative.
"""
from __future__ import annotations

from datetime import date

from .base import AdapterError, check_simulated_failure, http_lines, make_observation, utc_now

URL = ("https://www2.census.gov/programs-surveys/acs/summary_file/{year}/table-based-SF/"
       "data/5YRData/acsdt5y{year}-{table}.dat")
SENTINELS = {-999999999, -888888888, -666666666, -555555555, -333333333, -222222222}
CONTROLLED = -555555555
_CACHE: dict[str, dict[str, dict]] = {}


def _num(v):
    if v is None or str(v).strip() == "":
        return None
    try:
        f = float(v)
    except ValueError:
        return None
    return None if int(f) in SENTINELS else f


def parse_lines(lines, table: str, keep=lambda geo: "US17" in geo) -> dict[str, dict]:
    it = iter(lines)
    try:
        header = next(it).split("|")
    except StopIteration:
        raise AdapterError("Summary file was empty") from None
    header = [h.strip().upper() for h in header]
    need = ["GEO_ID", f"{table.upper()}_E001", f"{table.upper()}_M001"]
    if any(n not in header for n in need):
        raise AdapterError(f"Summary file header is not the expected {table} layout")
    idx = {h: i for i, h in enumerate(header)}
    rows = {}
    for line in it:
        parts = line.split("|")
        if len(parts) < len(header):
            continue
        geo = parts[idx["GEO_ID"]]
        if keep(geo):
            rows[geo] = {"E": parts[idx[need[1]]], "M": parts[idx[need[2]]]}
    if not rows:
        raise AdapterError("Summary file had no Illinois rows")
    return rows


def _rows_for(year: int, table: str, fetch_lines) -> dict[str, dict]:
    url = URL.format(year=year, table=table.lower())
    if url not in _CACHE:
        _CACHE[url] = parse_lines(fetch_lines(url), table)
    return _CACHE[url]


def fetch_acs5_sf(metric: dict, *, fetch_lines=http_lines, years: list[int] | None = None) -> list[dict]:
    """Latest available 5-year vintage plus the non-overlapping one five years earlier."""
    check_simulated_failure(metric["metric_id"])
    p = metric["params"]
    table, geo_id = p["table"], p["sf_geo_id"]
    retrieved = utc_now()
    candidates = years or list(range(date.today().year - 1, date.today().year - 4, -1))
    latest = None
    out = []
    for y in candidates:
        try:
            rows = _rows_for(y, table, fetch_lines)
        except AdapterError:
            continue
        latest = y
        break
    if latest is None:
        raise AdapterError("No ACS 5-year summary file could be retrieved")
    for y in (latest - 5, latest):
        try:
            rows = _rows_for(y, table, fetch_lines)
        except AdapterError:
            continue  # older vintage not in this file layout; comparison stays unavailable
        row = rows.get(geo_id)
        if row is None:
            if y == latest:
                raise AdapterError(f"{geo_id} not found in the {y} summary file")
            continue
        est, raw_moe = _num(row["E"]), row["M"]
        moe = _num(raw_moe)
        flags = ["five_year_estimate"]
        if est is None:
            flags.append("missing_in_source")
        try:
            if int(float(raw_moe)) == CONTROLLED:
                flags.append("moe_controlled")
        except ValueError:
            pass
        o = make_observation(
            metric, value=est, moe=moe, period_start=f"{y - 4}-01-01", period_end=f"{y}-12-31",
            retrieved_at=retrieved, source_url=URL.format(year=y, table=table.lower()),
            raw_vintage=f"ACS 5-year {y - 4}-{y} summary file", quality_flags=flags)
        if metric.get("unit") == "USD":
            # ACS dollar figures are in the dollars of the final year of each 5-year period,
            # so every observation carries its own explicit dollar year.
            o["price_basis"] = f"{y} inflation-adjusted dollars"
        out.append(o)
    out.sort(key=lambda o: o["period_end"])
    return out
