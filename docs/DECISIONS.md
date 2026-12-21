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
- **Dated snapshot cards (added 2026-12-16, after Deepak said "Turn them on").** A snapshot is an official figure copied by hand from a published report, kept in `config/metrics.json` with its period, publication date, the wording as published and who checked it, and flagged `reviewed_snapshot`. The card says "Dated official figure, not live", shows no trend or comparison, and changes only when the config is updated from a newer report. This narrows the earlier "no value filled in by hand" rule: nothing is estimated, and a snapshot is shown only after it was read in the official report itself. L03 and L04 were read in the village's budget PDF in Deepak's Chrome on Dec 16 and turned on. Response times show as minutes and seconds, as the village publishes them.
- **Preview waits for a real repository.** I did not publish a preview with sample data, because it could be mistaken for real figures.

2026-12-17
- **World Benchmarks is a separate tab and file** (`data/benchmarks.json`), so the existing dashboards, `latest.json` and the health check are untouched. The site loads it only when the tab opens, and says so plainly if it is missing.
- **One shared year per indicator, picked from the seven default countries only.** Optional countries are shown for that same year or as "Not available for [year]"; another year or a zero is never used.
- **Peer median = median of the six non-U.S. G7 members** in the shared year (even count, so the average of the middle two). It is recomputed by the validator, and India and Brazil can never enter it.
- **Each country is fetched on its own** from the World Bank API v2, because multi-country requests failed every time in testing and the API often answers with an HTML error page. If any country fails, the whole indicator keeps its last verified figures (marked stale) so a gap is never shown as a different year.
- **The World Bank step can never hold up the daily refresh.** It has a 4-minute time budget, split between the indicators and checked before every call and retry, an 8-minute step limit, and `continue-on-error`. A test run on 2026-12-17 showed the API answering slowly with errors for over 10 minutes, which without these limits could have pushed the whole job past its 20-minute limit and stopped the other tabs from being committed and deployed.
- **The bar scale uses every country in the file**, shown or not, so bars do not jump when India or Brazil is added. Bars start at zero.

2026-12-21
- **FRED's keyless fredgraph.csv began refusing GitHub's runners (HTTP 403) on 2026-12-19**, and retries did not help. F02 unemployment now comes straight from the BLS API (CPS series LNS14000000, the same series FRED redistributes as UNRATE). S03, F01, F03 and F04 use the official FRED API when the `FRED_API_KEY` secret is set, and fall back to fredgraph.csv without it.
- **F01 stays PCE, not CPI**, even though CPI is on the working BLS route: the FOMC's 2% goal is defined on PCE, so switching would change what the card measures.
