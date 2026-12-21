"""Shared HTTP and observation helpers for adapters."""
from __future__ import annotations

import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

# Only official sources may be fetched. Anything else is refused.
ALLOWED_HOSTS = {
    "fred.stlouisfed.org",
    "api.stlouisfed.org",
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

# FRED's download endpoint refuses some requests from cloud runners with a
# brief 403 and then serves the same URL seconds later (seen 2026-12-19 and
# -20: four series refused, the one between them served). For these hosts a
# 403 is retried with a longer, jittered wait, and requests are spaced out.
RETRY_FORBIDDEN_HOSTS = {"fred.stlouisfed.org"}
FORBIDDEN_ATTEMPTS = 4
MIN_INTERVAL_SECONDS = {"fred.stlouisfed.org": 2.0}
# Treasury Fiscal Data sometimes answers slowly; 30 s timed out three times on 2026-12-20.
HOST_TIMEOUT_SECONDS = {"api.fiscaldata.treasury.gov": 60}

_last_request_at: dict[str, float] = {}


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


def _pace(host: str, sleep=time.sleep, clock=time.monotonic) -> None:
    """Wait so requests to the same host are at least MIN_INTERVAL_SECONDS apart."""
    gap = MIN_INTERVAL_SECONDS.get(host)
    if gap:
        last = _last_request_at.get(host)
        if last is not None:
            wait = gap - (clock() - last)
            if wait > 0:
                sleep(wait)
        _last_request_at[host] = clock()


def _retry_http_error(host: str, code: int) -> bool:
    """Server errors and rate limits are retried; a 403 only for hosts known to refuse briefly."""
    return code >= 500 or code == 429 or (code == 403 and host in RETRY_FORBIDDEN_HOSTS)


def _backoff(attempt: int, code: int | None) -> float:
    if code == 403:
        return 5 * attempt + random.uniform(0, 3)
    return 2 ** attempt


def http_get(url: str, *, data: bytes | None = None, headers: dict | None = None, sleep=time.sleep) -> bytes:
    """GET (or POST when data is given) with an allowlist, timeout, size cap and bounded retries."""
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ALLOWED_HOSTS:
        raise AdapterError(f"Host not on the source allowlist: {host}")
    hdrs = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    hdrs.update(headers or {})
    timeout = HOST_TIMEOUT_SECONDS.get(host, TIMEOUT_SECONDS)
    attempts = FORBIDDEN_ATTEMPTS if host in RETRY_FORBIDDEN_HOSTS else MAX_ATTEMPTS
    last_err: Exception | None = None
    for attempt in range(1, attempts + 1):
        code = None
        try:
            _pace(host, sleep=sleep)
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise AdapterError("Response larger than the size cap")
                return body
        except urllib.error.HTTPError as exc:
            last_err, code = exc, exc.code
            if not _retry_http_error(host, exc.code):
                break  # client errors will not fix themselves
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_err = exc
        if attempt < attempts:
            sleep(_backoff(attempt, code))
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
