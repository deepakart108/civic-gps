"""Check Civic GPS public deployment health for external monitoring.

This script is read-only. It reports metrics marked stale or failed and
requires the public snapshot and status payloads to remain reachable.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

DEFAULT_BASE = "https://deepakart108.github.io/civic-gps"


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"{url} returned HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    base = os.environ.get("CIVIC_GPS_BASE_URL", DEFAULT_BASE).rstrip("/")
    try:
        latest = fetch_json(f"{base}/data/latest.json")
        status = fetch_json(f"{base}/data/status.json")
        urllib.request.urlopen(f"{base}/", timeout=30).close()
    except Exception as exc:
        print(f"DEPLOYMENT_UNAVAILABLE: {exc}")
        return 1

    metrics = latest.get("metrics", [])
    stale = [m["metric_id"] for m in metrics if m.get("state") == "stale"]
    failed = [m["metric_id"] for m in metrics if m.get("state") == "failed"]
    state_counts = latest.get("state_counts", {})

    generated_at = latest.get("generated_at")
    age = None
    fresh = True
    if generated_at:
        try:
            generated = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
            age = datetime.now(timezone.utc) - generated
            fresh = age <= timedelta(hours=36)
        except ValueError:
            fresh = False
    else:
        fresh = False

    print(f"Snapshot generated: {generated_at or 'missing'}")
    print(f"Snapshot age: {age or 'unknown'}")
    print(f"State counts: {json.dumps(state_counts, sort_keys=True)}")
    print(f"Stale metrics: {', '.join(stale) if stale else 'none'}")
    print(f"Failed metrics: {', '.join(failed) if failed else 'none'}")
    print(f"Refresh runs logged: {len(status.get('runs', []))}")

    if stale or failed or not fresh:
        print("HEALTH_CHECK_FAILED")
        return 1
    print("HEALTH_CHECK_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
