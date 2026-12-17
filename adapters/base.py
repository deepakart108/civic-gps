"""Shared HTTP and observation helpers for adapters."""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

# Only official sources may be fetched. Anything else is refused.
ALLOWED_HOSTS = {
    "fred.stlouisfed.org",
    "api.bls.gov",
    "api.fiscaldata.treasury.gov",
    "api.census.gov",
    "www2.census.gov",
    "api.worldbank.org",
}

USER_AGENT = "CivicGPS/1.0 (open-source public-data dashboard; +https://github.com/deepakart108/civic-gps)"
TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 3
MAX_BYTES = 20 * 1024 * 1024


class AdapterError(Exception):
    """A source could not be fetched or parsed."""


class SimulatedFailure(AdapterError):
    """Raised on purpose to test last-known-good handling."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def check_simulated_failure(metric_id: str) -> None:
    wanted = {m.strip() for m in os.environ.get("CIVIC_GPS_SIMULATE_FAILURE", "").split(",") if m.strip()}
    if metric_id in wanted or "ALL" in wanted:
        raise SimulatedFailure(f"Simulated source failure for {metric_id} (CIVIC_GPS_SIMULATE_FAILURE)")


def http_get(url: str, *, data: bytes | None = None, headers: dict | None = None) -> bytes:
    """GET (or POST when data is given) with an allowlist, timeout, size cap and bounded retries."""
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ALLOWED_HOSTS:
        raise AdapterError(f"Host not on the source allowlist: {host}")
    hdrs = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    hdrs.update(headers or {})
    last_err: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
                body = resp.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise AdapterError("Response larger than the size cap")
                return body
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code < 500 and exc.code != 429:
                break  # client errors will not fix themselves
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_err = exc
        if attempt < MAX_ATTEMPTS:
            time.sleep(2 ** attempt)
    raise AdapterError(f"Fetch failed for {host}: {last_err}")


def http_lines(url: str, *, max_bytes: int = 80 * 1024 * 1024):
    """Stream a large text file line by line (allowlist, timeout, size cap, retries before the first byte)."""
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ALLOWED_HOSTS:
        raise AdapterError(f"Host not on the source allowlist: {host}")
    last_err: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}),
                                          timeout=TIMEOUT_SECONDS)
            break
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code < 500 and exc.code != 429:
                raise AdapterError(f"Fetch failed for {host}: {exc}") from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_err = exc
        if attempt < MAX_ATTEMPTS:
            time.sleep(2 ** attempt)
    else:
        raise AdapterError(f"Fetch failed for {host}: {last_err}")
    read = 0
    with resp:
        for raw in resp:
            read += len(raw)
            if read > max_bytes:
                raise AdapterError("Response larger than the size cap")
            yield raw.decode("utf-8", errors="replace").rstrip("\r\n")


def http_json(url: str, **kw) -> dict:
    try:
        return json.loads(http_get(url, **kw).decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise AdapterError(f"Invalid JSON from source: {exc}") from exc


def revision_id(metric_id: str, geography_id: str, period_start: str, value, extra=None) -> str:
    raw = json.dumps([metric_id, geography_id, period_start, value, extra], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def make_observation(metric: dict, *, value, period_start: str, period_end: str, retrieved_at: str,
                     source_url: str, raw_vintage: str, source_release_at=None, moe=None,
                     quality_flags=None, value_lower=None, components=None, value_text=None) -> dict:
    obs = {
        "metric_id": metric["metric_id"],
        "geography_id": metric["geography_id"],
        "value": value,
        "unit": metric["unit"],
        "period_start": period_start,
        "period_end": period_end,
        "source_release_at": source_release_at,
        "retrieved_at": retrieved_at,
        "source_url": source_url,
        "dataset_id": metric.get("dataset_id"),
        "raw_vintage": raw_vintage,
        "revision_id": revision_id(metric["metric_id"], metric["geography_id"], period_start, value,
                                   [value_lower, moe, components]),
        "adjustment": metric.get("adjustment"),
        "methodology": metric.get("methodology"),
        "price_basis": metric.get("price_basis"),
        "margin_of_error": moe,
        "ingestion_status": "ok",
        "quality_flags": sorted(set(quality_flags or [])),
    }
    if value_lower is not None:
        obs["value_lower"] = value_lower
    if components:
        obs["components"] = components
    if value_text is not None:
        obs["value_text"] = value_text
    return obs
