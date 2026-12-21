"""Civic GPS refresh job.

Runs every adapter, validates the output against the observation schema,
keeps an append-only vintage log of every new or revised observation, and
writes the summary the dashboard reads (data/latest.json) plus a refresh
log (data/status.json).

On any failure the last verified observations are kept, marked stale, with
the failure time and reason. Nothing is ever filled in with a guess:
missing values stay null.

Usage:  python -m pipeline.refresh [--data-dir data] [--config config/metrics.json]
Env:    CIVIC_GPS_SIMULATE_FAILURE=F02,F05   make those adapters fail on purpose
        CENSUS_API_KEY, BLS_API_KEY, FRED_API_KEY   optional source keys (never written to disk)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from adapters import REGISTRY  # noqa: E402
from adapters.base import utc_now  # noqa: E402
from pipeline.validate import validate_observations  # noqa: E402

DISPLAY_POINTS = {"M": 121, "Q": 41, "A": 15, "D": 260, "E": 40}
RUN_LOG_LIMIT = 90
_DOLLAR_YEAR = re.compile(r"^(\d{4}) inflation-adjusted dollars\b")


class OlderPeriodError(Exception):
    """The source answered with an older period than the one already verified."""


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=False) + "\n")
    tmp.replace(path)


def freq_of(metric: dict) -> str:
    c = metric.get("cadence", "")
    if c.startswith("monthly"):
        return "M"
    if c.startswith("quarterly"):
        return "Q"
    if c.startswith("annual"):
        return "A"
    if c.startswith("daily"):
        return "D"
    if c.startswith("event"):
        return "E"
    return "M"


# ---------------------------------------------------------------- comparisons

def _shift(d: str, years: int = 0, months: int = 0) -> str:
    y, m, day = (int(x) for x in d.split("-"))
    total = y * 12 + (m - 1) + years * 12 + months
    ny, nm = divmod(total, 12)
    return f"{ny:04d}-{nm + 1:02d}-{day:02d}"


def _find(obs_by_start: dict, start: str):
    o = obs_by_start.get(start)
    return o if o and o.get("value") is not None else None


def _nearest_on_or_before(obs: list[dict], target: str):
    best = None
    for o in obs:
        if o["period_start"] <= target and o.get("value") is not None:
            best = o
    return best


def needs_common_dollar_year(metric: dict) -> bool:
    """Inflation-adjusted dollar series (ACS income) are in a different dollar year per vintage."""
    return metric.get("unit") == "USD" and "inflation-adjusted" in (metric.get("price_basis") or "")


def dollar_year(o: dict) -> int | None:
    """The explicitly documented dollar year of one observation, or None."""
    m = _DOLLAR_YEAR.match(o.get("price_basis") or "")
    return int(m.group(1)) if m else None


def latest_period_end(obs: list[dict]) -> str | None:
    ends = [o["period_end"] for o in obs if o.get("value") is not None]
    return max(ends) if ends else None


def comparisons(metric: dict, obs: list[dict]) -> list[dict]:
    """Like-for-like comparisons for the latest non-null observation."""
    valid = [o for o in obs if o.get("value") is not None]
    if not valid:
        return []
    latest = valid[-1]
    by_start = {o["period_start"]: o for o in obs}
    kind = metric.get("kind")
    points = kind in ("rate", "range")
    freq = freq_of(metric)
    refs = []
    if freq == "M":
        if "not seasonally" not in (metric.get("adjustment") or ""):
            refs.append(("previous month", _find(by_start, _shift(latest["period_start"], months=-1))))
        refs.append(("same month a year earlier", _find(by_start, _shift(latest["period_start"], years=-1))))
    elif freq == "Q":
        refs.append(("previous quarter", _find(by_start, _shift(latest["period_start"], months=-3))))
        refs.append(("same quarter a year earlier", _find(by_start, _shift(latest["period_start"], years=-1))))
    elif freq == "A":
        # ACS 5-year: only non-overlapping periods are compared.
        refs.append(("previous non-overlapping 5-year period", _find(by_start, _shift(latest["period_start"], years=-5))))
    elif freq == "D":
        refs.append(("about one year earlier", _nearest_on_or_before(valid, _shift(latest["period_start"], years=-1))))
    elif freq == "E":
        if len(valid) >= 2:
            refs.append(("before the last change", valid[-2]))
    out = []
    for label, ref in refs:
        if not ref:
            continue
        if needs_common_dollar_year(metric):
            # Dollar and percentage changes only when both figures share an explicit dollar year.
            yr = dollar_year(latest)
            if yr is None or yr != dollar_year(ref):
                continue
        change = round(latest["value"] - ref["value"], 6)
        item = {"label": label, "from_period_start": ref["period_start"], "from_period_end": ref["period_end"],
                "from_value": ref["value"], "change": change,
                "change_unit": "percentage points" if points else metric["unit"]}
        if not points and ref["value"]:
            item["relative_change_pct"] = round(100.0 * change / abs(ref["value"]), 4)
        if kind == "range":
            item["from_value_lower"] = ref.get("value_lower")
        out.append(item)
    return out


# ---------------------------------------------------------------- vintages

def record_vintages(vintage_path: Path, previous: list[dict], current: list[dict], seen_at: str) -> dict:
    """Append every new or revised observation to an append-only JSONL log. Returns counts."""
    prev_by_start = {o["period_start"]: o["revision_id"] for o in previous}
    new, revised = 0, 0
    lines = []
    for o in current:
        old = prev_by_start.get(o["period_start"])
        if old == o["revision_id"]:
            continue
        kind = "new" if old is None else "revision"
        new += kind == "new"
        revised += kind == "revision"
        lines.append(json.dumps({"first_seen_at": seen_at, "change": kind, "replaces_revision_id": old,
                                 "observation": o}, sort_keys=True))
    if lines:
        vintage_path.parent.mkdir(parents=True, exist_ok=True)
        with vintage_path.open("a") as fh:
            fh.write("\n".join(lines) + "\n")
    return {"new_observations": new, "revised_observations": revised}


# ---------------------------------------------------------------- main run

def run(config: dict, data_dir: Path, registry=REGISTRY, now: str | None = None) -> dict:
    now = now or utc_now()
    status = load_json(data_dir / "status.json", {"runs": [], "metrics": {}})
    run_entry = {"started_at": now, "results": {}}
    summary_metrics = []

    for metric in config["metrics"]:
        mid = metric["metric_id"]
        obs_path = data_dir / "observations" / f"{mid}.json"
        previous = load_json(obs_path, [])
        mstat = status["metrics"].get(mid, {})
        adapter = registry.get(metric.get("adapter")) if metric.get("adapter") else None
        result = {"attempted": adapter is not None}

        if adapter is None:
            state = "pending_source"
            result.update(outcome="not_integrated", reason=metric.get("blocker"))
        else:
            mstat["last_attempt_at"] = now
            try:
                current = adapter(metric)
                errors = validate_observations(current)
                if errors:
                    raise ValueError("Schema validation failed: " + "; ".join(errors[:5]))
                if not any(o.get("value") is not None for o in current):
                    raise ValueError("Source returned no non-null values")
                verified, returned = latest_period_end(previous), latest_period_end(current)
                if verified and returned < verified:
                    # Never let an older valid response replace the latest verified observation.
                    raise OlderPeriodError(f"Source returned older period {returned} than verified {verified}")
                counts = record_vintages(data_dir / "vintages" / f"{mid}.jsonl", previous, current, now)
                write_json(obs_path, current)
                prev_latest = previous[-1]["period_end"] if previous else None
                new_release = prev_latest != current[-1]["period_end"] or counts["revised_observations"] > 0
                mstat.update(last_success_at=now, last_failure_at=mstat.get("last_failure_at"),
                             failure_reason=None, consecutive_failures=0)
                previous = current
                state = "snapshot" if metric.get("status") == "snapshot" else "live"
                result.update(outcome="success", **counts,
                              latest_period_end=current[-1]["period_end"],
                              new_data_since_last_run=bool(new_release))
            except Exception as exc:  # noqa: BLE001 - every failure is recorded, never raised
                reason = f"{type(exc).__name__}: {exc}"
                mstat.update(last_failure_at=now, failure_reason=reason,
                             consecutive_failures=int(mstat.get("consecutive_failures", 0)) + 1)
                if previous:
                    state = "stale"
                elif metric.get("status") == "blocked":
                    state = "blocked"
                else:
                    state = "failed"
                result.update(outcome="failure", reason=reason, kept_last_known_good=bool(previous),
                              new_data_since_last_run=False)
        status["metrics"][mid] = mstat
        run_entry["results"][mid] = result

        display = previous[-DISPLAY_POINTS[freq_of(metric)]:] if previous else []
        latest = next((o for o in reversed(previous) if o.get("value") is not None), None)
        if latest and state == "stale":
            latest = dict(latest, ingestion_status="stale")
        summary_metrics.append({
            "metric_id": mid, "name": metric["name"], "geography_id": metric["geography_id"],
            "geography_name": config["geographies"][metric["geography_id"]]["name"],
            "level": config["geographies"][metric["geography_id"]]["level"],
            "unit": metric["unit"], "kind": metric["kind"], "cadence": metric["cadence"],
            "adjustment": metric.get("adjustment"), "price_basis": metric.get("price_basis"),
            "methodology": metric.get("methodology"), "source_owner": metric.get("source_owner"),
            "source_url": metric.get("source_url"), "dataset_id": metric.get("dataset_id"),
            "target": metric.get("target"),
            "snapshot": ({k: metric["snapshot"].get(k) for k in ("period_label", "as_published", "report", "scope_note")}
                         if metric.get("status") == "snapshot" and metric.get("snapshot") else None),
            "state": state, "blocker": metric.get("blocker") if state in ("blocked", "pending_source") else None,
            "last_success_at": mstat.get("last_success_at"), "last_attempt_at": mstat.get("last_attempt_at"),
            "failure_reason": mstat.get("failure_reason") if state in ("stale", "failed", "blocked") else None,
            "latest": latest,
            "comparisons": comparisons(metric, previous) if previous and metric.get("status") != "snapshot" else [],
            "history": [{"period_start": o["period_start"], "period_end": o["period_end"], "value": o["value"],
                         **({"value_lower": o["value_lower"]} if "value_lower" in o else {}),
                         **({"price_basis": o.get("price_basis")} if needs_common_dollar_year(metric) else {}),
                         **({"preliminary": True} if "preliminary" in o["quality_flags"] else {})}
                        for o in display],
        })

    run_entry["finished_at"] = utc_now()
    counts = {}
    for m in summary_metrics:
        counts[m["state"]] = counts.get(m["state"], 0) + 1
    run_entry["state_counts"] = counts
    status["runs"] = (status.get("runs", []) + [run_entry])[-RUN_LOG_LIMIT:]
    write_json(data_dir / "status.json", status)
    latest_doc = {
        "generated_at": now, "spec_version": "1.0", "state_counts": counts,
        "notice": "Values come only from official sources. Missing data is shown as not available, never as zero.",
        "metrics": summary_metrics,
    }
    write_json(data_dir / "latest.json", latest_doc)
    return latest_doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    ap.add_argument("--config", default=str(ROOT / "config" / "metrics.json"))
    args = ap.parse_args(argv)
    config = json.loads(Path(args.config).read_text())
    doc = run(config, Path(args.data_dir))
    print(json.dumps({"generated_at": doc["generated_at"], "state_counts": doc["state_counts"]}))
    for m in doc["metrics"]:
        if m["state"] in ("stale", "failed"):
            print(f"  {m['metric_id']} {m['state']}: {m['failure_reason']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
