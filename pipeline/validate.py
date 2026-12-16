"""Schema validation for observations (JSON Schema draft 2020-12)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "observation.schema.json"


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text()))


def validate_observations(observations: list[dict]) -> list[str]:
    """Return a list of human-readable errors (empty when everything is valid)."""
    errors = []
    v = _validator()
    seen = set()
    for i, o in enumerate(observations):
        for e in v.iter_errors(o):
            path = "/".join(str(p) for p in e.absolute_path) or "(root)"
            errors.append(f"#{i} {path}: {e.message}")
        key = (o.get("metric_id"), o.get("period_start"))
        if key in seen:
            errors.append(f"#{i} duplicate period {key}")
        seen.add(key)
        if o.get("period_end", "") < o.get("period_start", ""):
            errors.append(f"#{i} period_end before period_start")
    return errors
