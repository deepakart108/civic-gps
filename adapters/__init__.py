"""Civic GPS source adapters.

Each adapter takes a metric config dict and returns a list of observation
dicts that follow schema/observation.schema.json. Adapters never invent
values: a missing or suppressed official value becomes None (null).
"""
from .base import AdapterError, SimulatedFailure  # noqa: F401
from . import fred, bls, treasury, census, census_sf, snapshot

REGISTRY = {
    "fred_csv": fred.fetch_series,
    "fred_range": fred.fetch_range,
    "bls_timeseries": bls.fetch_series,
    "treasury_debt_to_penny": treasury.fetch_debt,
    "census_acs5": census.fetch_acs5,
    "census_acs5_sf": census_sf.fetch_acs5_sf,
    "official_snapshot": snapshot.fetch_snapshot,
}
