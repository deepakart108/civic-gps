"""World Bank World Development Indicators (WDI) API v2, one country at a time.

Used only by the World Benchmarks tab (pipeline/benchmarks.py). The API needs
no key. Multi-country requests ("USA;CAN;...") proved unreliable in testing,
so each country is fetched on its own, with a short pause between calls and
an extra retry round because the API intermittently answers with an HTML
error page. A missing official value stays None; nothing is filled in.
"""
from __future__ import annotations

import json
import math
import re
import time

from .base import AdapterError, http_get

API_URL = "https://api.worldbank.org/v2/country/{iso3}/indicator/{code}?format=json&per_page=100&page={page}"
MAX_PAGES = 5
RETRY_ROUNDS = 2
RETRY_PAUSE_SECONDS = 10
_YEAR = re.compile(r"^\d{4}$")


class TimeBudgetExceeded(AdapterError):
    """The refresh's time budget ran out; stop instead of retrying."""


def _check_deadline(deadline, clock, iso3, code):
    if deadline is not None and clock() > deadline:
        raise TimeBudgetExceeded(f"{iso3} {code}: time budget for the World Bank refresh used up")


def api_url(code: str, iso3: str, page: int = 1) -> str:
    return API_URL.format(iso3=iso3, code=code, page=page)


def parse_page(payload, code: str, iso3: str) -> tuple[dict, dict[int, float | None]]:
    """Check one API page and return (header, {year: value or None})."""
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], dict):
        raise AdapterError("World Bank API answered in an unexpected layout")
    header = payload[0]
    if "message" in header:
        raise AdapterError(f"World Bank API error: {json.dumps(header['message'])[:300]}")
    if len(payload) < 2 or payload[1] is None:
        return header, {}
    if not isinstance(payload[1], list):
        raise AdapterError("World Bank API rows are not a list")
    out: dict[int, float | None] = {}
    for row in payload[1]:
        if not isinstance(row, dict):
            raise AdapterError("World Bank API row is not an object")
        if row.get("countryiso3code") != iso3:
            raise AdapterError(f"World Bank API returned country {row.get('countryiso3code')!r}, expected {iso3}")
        if (row.get("indicator") or {}).get("id") != code:
            raise AdapterError(f"World Bank API returned indicator {(row.get('indicator') or {}).get('id')!r}, expected {code}")
        date = str(row.get("date", ""))
        if not _YEAR.match(date):
            raise AdapterError(f"World Bank API returned a non-annual period {date!r}")
        value = row.get("value")
        if value is not None:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise AdapterError(f"World Bank API returned a non-numeric value for {iso3} {date}")
            value = float(value)
        year = int(date)
        if year in out:
            raise AdapterError(f"World Bank API returned {iso3} {date} twice")
        out[year] = value
    return header, out


def fetch_country_series(code: str, iso3: str, *, get=None, sleep=time.sleep,
                         deadline: float | None = None, clock=time.monotonic) -> dict:
    """Every annual value the API publishes for one country and indicator.

    `deadline` (a `clock()` value) stops further calls and retries once passed, so a slow or
    failing API can never hold up the rest of the daily refresh.

    Returns {"series": {year: value or None}, "last_updated": "YYYY-MM-DD" or None, "url": first page URL}.
    """
    get = get or http_get
    last_err: Exception | None = None
    for round_no in range(1, RETRY_ROUNDS + 1):
        try:
            series: dict[int, float | None] = {}
            last_updated = None
            page, pages = 1, 1
            while page <= pages:
                _check_deadline(deadline, clock, iso3, code)
                body = get(api_url(code, iso3, page))
                try:
                    payload = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise AdapterError("World Bank API answered with something other than JSON "
                                       "(often its temporary error page)") from exc
                header, rows = parse_page(payload, code, iso3)
                pages = int(header.get("pages") or 1)
                if pages > MAX_PAGES:
                    raise AdapterError(f"World Bank API reports {pages} pages, more than expected")
                last_updated = header.get("lastupdated") or last_updated
                overlap = set(rows) & set(series)
                if overlap:
                    raise AdapterError(f"World Bank API repeated years across pages: {sorted(overlap)[:3]}")
                series.update(rows)
                page += 1
            return {"series": series, "last_updated": last_updated, "url": api_url(code, iso3, 1)}
        except TimeBudgetExceeded:
            raise
        except AdapterError as exc:
            last_err = exc
            if round_no < RETRY_ROUNDS:
                _check_deadline(deadline, clock, iso3, code)
                sleep(RETRY_PAUSE_SECONDS * round_no)
    raise AdapterError(f"{iso3} {code}: {last_err}")
