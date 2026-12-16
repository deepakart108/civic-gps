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
- **ACS comes from the keyless table-based Summary File**, the route Scout tested; the keyed Census API adapter stays as an alternative.
- **Sources follow Scout's registry**, not my own picks, to avoid duplicating Scout's role. Snapshot metrics stay off until Deepak decides; S05 stays on hold; L05 stays link only.
- **Debt keeps the source's decimal string** (`value_text`) so the card can show every cent.
- **Preview waits for a real repository.** I did not publish a preview with sample data, because it could be mistaken for real figures.
