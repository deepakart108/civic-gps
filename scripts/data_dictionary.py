"""Write docs/DATA_DICTIONARY.md from config/metrics.json.

Usage: python scripts/data_dictionary.py [config] [out]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

HEADER = """# Civic GPS data dictionary

Generated from `config/metrics.json` (spec v1.0, 20 MVP indicators; sources per Scout's source-registry.csv, Dec 16, 2026). Status: **live** = adapter built and tested, fetched by the refresh job; **snapshot** = a dated official figure copied from a published report and checked by hand, always labeled as not live (approved by Deepak, Dec 16, 2026); **pending_source** = no value shown (awaiting a check against the source, link only, or on hold); the reason is in `blocker`.

## Observation fields (data contract)

See `schema/observation.schema.json`. Every published value carries: metric_id, geography_id, period_start, period_end, value (null when missing, never zero), unit, source_url, dataset_id, retrieved_at, source_release_at when known, raw_vintage, revision_id, adjustment, methodology, price_basis, margin_of_error (ACS), ingestion_status (ok or stale), quality_flags (preliminary, missing_in_source, derived_by_civic_gps, five_year_estimate, moe_controlled, reviewed_snapshot), and optional value_lower (range), components (debt split) and value_text (exact decimal from source).

## Indicators
"""


def render(config: dict) -> str:
    out = [HEADER]
    for m in config["metrics"]:
        lines = [f"### {m['metric_id']} {m['name']}"]
        for key in ("geography_id", "status", "unit", "cadence", "adjustment", "source_owner"):
            lines.append(f"- **{key}:** {m.get(key)}")
        if m.get("dataset_id"):
            lines.append(f"- **dataset_id:** {m['dataset_id']}")
        lines.append(f"- **source_url:** {m['source_url']}")
        if m.get("adapter"):
            lines.append(f"- **adapter:** {m['adapter']}")
        lines.append(f"- **methodology:** {m.get('methodology')}")
        if m.get("params"):
            lines.append(f"- **params:** `{json.dumps(m['params'], ensure_ascii=False)}`")
        if m.get("target"):
            lines.append(f"- **target:** `{json.dumps(m['target'], ensure_ascii=False)}`")
        if m.get("snapshot"):
            lines.append(f"- **snapshot:** `{json.dumps(m['snapshot'], ensure_ascii=False)}`")
        if m.get("blocker"):
            lines.append(f"- **blocker:** {m['blocker']}")
        out.append("\n".join(lines) + "\n")
    return "\n".join(out)


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    cfg = Path(argv[0]) if argv else ROOT / "config" / "metrics.json"
    dest = Path(argv[1]) if len(argv) > 1 else ROOT / "docs" / "DATA_DICTIONARY.md"
    dest.write_text(render(json.loads(cfg.read_text())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
