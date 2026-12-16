# Civic GPS engineering status (Claude Duet)

Updated 2026-12-16, 1:45 PM CT.

## Done
- Data contract as JSON Schema, validated before anything is published.
- Source adapters (standard library only, host allowlist, timeouts, size cap, retries): FRED CSV, FRED target range, BLS LAUS (v1 and v2), Treasury Debt to the Penny (exact cents, 0.00 breakouts treated as not reported), Census ACS 5-year Summary File (no key, streamed, controlled MOE shown as not published) and the keyed Census API as an alternative.
- Refresh pipeline: last-known-good on failure (marked stale with time and reason), append-only vintages with revision tracking, run log of the last 90 runs, comparisons per spec (prior period, year ago, non-overlapping ACS periods).
- Mobile-first static dashboard: four geography tabs plus a Data status tab, status badges with icon and text, line charts with hover tooltip and a data table alternative, light and dark mode, "Not available" for missing values, official link on every card.
- Tests: 40 Python tests (adapters on labeled format fixtures, failure handling, revisions, schema rejection, comparisons, config) and 7 Node tests (formatting). All pass.
- GitHub Actions: CI on every push; daily refresh with a manual failure drill; optional Pages deploy.

## Repository and first live refresh (2026-12-16)
- Code is on GitHub: https://github.com/deepakart108/civic-gps (public, by Deepak's choice). CI passed on the first push.
- First live refresh ran on GitHub Actions at 19:27 UTC: tests passed, all 13 wired metrics fetched from their official sources, data validated, site built, data committed (`data: refresh 2026-12-16T19:28Z`).

### First values, checked against the official sources
| ID | Metric | Value | Period | Check |
|---|---|---|---|---|
| F01 | US PCE inflation, year over year | 3.8% | Oct 2026 | Matches FRED PCEPI (132.703 vs 127.790) |
| F02 | US unemployment rate | 4.0% | Nov 2026 | Matches FRED UNRATE |
| F03 | US real GDP growth, annualized | 4.3% | Q3 2026 | Matches FRED A191RL1Q225SBEA |
| F04 | Fed funds target range, upper bound | 4.25% | Dec 16, 2026 | Matches FRED DFEDTARU |
| F05 | Federal debt outstanding | $40,813,138,718,473.76 | Dec 14, 2026 | Matches Treasury Debt to the Penny, to the cent |
| S02 | Illinois unemployment rate (SA) | 4.5% | Oct 2026 | Matches FRED ILUR (same BLS LAUS series) |
| C03 | Cook County unemployment rate (NSA) | 4.4% | Oct 2026 | Matches FRED ILCOOK1URN (same BLS LAUS series) |
| S03 | Illinois real GDP (SAAR, chained 2017 $M) | 967,139.3 | Q2 2026 | Matches FRED ILRQGSP |
| L01 | Schaumburg population | 76,868 (MOE 548) | ACS 2020-2024 | From the Census Summary File; not yet cross-checked |
| L02 | Schaumburg median household income | $97,514 (MOE 3,306) | ACS 2020-2024 | From the Census Summary File; not yet cross-checked |
| C01 | Cook County population | 5,182,090 (MOE not published) | ACS 2020-2024 | From the Census Summary File; not yet cross-checked |
| C02 | Cook County median household income | $83,498 (MOE 630) | ACS 2020-2024 | From the Census Summary File; not yet cross-checked |
| S01 | Illinois population | 12,694,798 (MOE not published) | ACS 2020-2024 | From the Census Summary File; not yet cross-checked |
BLS's own API blocks automated readers outside the workflow, so S02 and C03 were checked against FRED's copy of the same BLS series. The five ACS values could not be cross-checked from this session (the Census Data API needs a key and QuickFacts did not load); suggested for Gemini's QA pass.

## Indicator coverage
| State | Metrics |
|---|---|
| Wired to tested official routes (Scout's registry) | L01, L02, C01, C02, S01, C03, S02, S03, F01, F02, F03, F04, F05 |
| Dated official snapshot, pending Deepak's decision on snapshot cards | L03, L04, C04, C05, S04 |
| Link only by design | L05 |
| On hold (publisher warning) | S05 |

## Blockers and open items
1. Resolved: Deepak switched on GitHub Pages at 1:34 PM CT. Preview: https://deepakart108.github.io/civic-gps/ , republished after every refresh.
2. The five ACS values (L01, L02, C01, C02, S01) still need a cross-check outside the Census Summary File.
3. Product decision (Deepak / ChatGPT): show the five dated snapshot cards (L03, L04, C04, C05, S04), or only the 13 machine-readable metrics plus the SnowStat link. Engineering default: off.

Scout's registry and Gemini's QA baseline were reviewed on Dec 16. Their checks now covered in code: Schaumburg place 17-68003 (Cook and DuPage parts), Cook NSA vs Illinois SA labels, ILRQGSP quarterly, PCE YoY by calendar-month join, both fed funds bounds, exact cents for debt, controlled MOE null with flag, HTML-with-HTTP-200 rejected by layout checks, no C05/C04 ratio.

## Not done yet
- Done: preview checked at phone width with real data (Dec 16).
- Gemini QA handoff (after the preview URL exists).
