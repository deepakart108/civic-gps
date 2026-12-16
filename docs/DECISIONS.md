# Civic GPS engineering decisions (Claude Duet)

2026-12-16
- **Static site plus scheduled job, no server.** Matches spec section 6; free, nothing to patch, no secrets in the browser.
- **Python standard library for adapters**, with `jsonschema` as the only dependency. Fewer moving parts.
- **FRED CSV endpoint (fredgraph.csv) instead of the FRED API.** It needs no key and returns the same official series.
- **Inflation (F01) is PCE price index year-over-year, computed by Civic GPS** and flagged `derived_by_civic_gps`, compared with the FOMC 2% longer-run goal, which is the Fed's own target measure.
- **Fed funds (F04) shows the target range**, lower and upper, as two step lines.
- **Cook County unemployment (C03) is not seasonally adjusted** (BLS publishes no SA county series), so month-over-month change is not shown; only year-ago.
- **ACS comparisons use non-overlapping 5-year periods only**, per Census guidance.
- **No value is ever filled in by hand or by a model.** Missing means "Not available". Fixtures live only in `tests/` and are labeled as format fixtures.
- **Census key is required now.** ACS metrics are marked blocked, not hidden.
- **Seven indicators wait on Scout's registry** instead of Claude Duet picking sources, to avoid duplicating Scout's role.
- **Preview waits for a real repository.** I did not publish a preview with sample data, because it could be mistaken for real figures.
