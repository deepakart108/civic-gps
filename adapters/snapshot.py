"""Dated official snapshots: a reviewed figure copied by hand from an official report.

There is no network fetch. The figure, its period, the report's publication date
and who checked it against the report live in the metric's "snapshot" block in
config/metrics.json. Each one is marked with the reviewed_snapshot flag so the
dashboard always labels it as a dated figure, never as live data.
"""
from __future__ import annotations

from .base import AdapterError, check_simulated_failure, make_observation

REQUIRED = ("value", "period_start", "period_end", "reviewed_at", "source_url", "source_published", "as_published")


def fetch_snapshot(metric: dict) -> list[dict]:
    check_simulated_failure(metric["metric_id"])
    snap = metric.get("snapshot") or {}
    missing = [k for k in REQUIRED if snap.get(k) in (None, "")]
    if missing:
        raise AdapterError(f"Snapshot is missing {', '.join(missing)}")
    if not str(snap["source_url"]).startswith("https://"):
        raise AdapterError("Snapshot source must be an https link")
    obs = make_observation(
        metric, value=snap["value"], period_start=snap["period_start"], period_end=snap["period_end"],
        retrieved_at=snap["reviewed_at"], source_url=snap["source_url"],
        raw_vintage=f"reviewed snapshot: {snap['as_published']}",
        source_release_at=snap["source_published"], quality_flags=["reviewed_snapshot"])
    return [obs]
