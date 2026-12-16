# Civic GPS engineering status (Claude Duet)

Updated 2026-12-16.

## Done
- Data contract as JSON Schema, validated before anything is published.
- Source adapters (standard library only, host allowlist, timeouts, size cap, retries): FRED CSV, FRED target range, BLS LAUS (v1 and v2), Treasury Debt to the Penny (exact cents, 0.00 breakouts treated as not reported), Census ACS 5-year Summary File (no key, streamed, controlled MOE shown as not published) and the keyed Census API as an alternative.
- Refresh pipeline: last-known-good on failure (marked stale with time and reason), append-only vintages with revision tracking, run log of the last 90 runs, comparisons per spec (prior period, year ago, non-overlapping ACS periods).
- Mobile-first static dashboard: four geography tabs plus a Data status tab, status badges with icon and text, line charts with hover tooltip and a data table alternative, light and dark mode, "Not available" for missing values, official link on every card.
- Tests: 40 Python tests (adapters on labeled format fixtures, failure handling, revisions, schema rejection, comparisons, config) and 7 Node tests (formatting). All pass.
- GitHub Actions: CI on every push; daily refresh with a manual failure drill; optional Pages deploy.

## Integrations checked against the live sources (2026-12-16, from a cloud browser)
- Treasury Fiscal Data, Debt to the Penny: API answers; latest record 2026-12-14.
- FRED: UNRATE table answers; latest observation 2026-11 (updated 2026-12-04). ILRQGSP CSV download answers.
- Census Data API: answers "Missing Key". Scout's registry found the keyless ACS Summary File route, now used.
- BLS: not checked yet from the browser; the adapter uses the public v1 API, which needs no key.
No value has been published yet. The first real values will come from the first workflow run.

## Indicator coverage
| State | Metrics |
|---|---|
| Wired to tested official routes (Scout's registry) | L01, L02, C01, C02, S01, C03, S02, S03, F01, F02, F03, F04, F05 |
| Dated official snapshot, pending Deepak's decision on snapshot cards | L03, L04, C04, C05, S04 |
| Link only by design | L05 |
| On hold (publisher warning) | S05 |

## Blockers
1. No GitHub repository yet. This session can't create one (GitHub refused with "Resource not accessible by integration"). The refresh can't run, so there is no live data and no preview URL yet. Needs Deepak.
2. GitHub Pages needs a public repo on the free plan. Needs Deepak's yes to make it public.
3. Product decision (Deepak / ChatGPT): show the five dated snapshot cards (L03, L04, C04, C05, S04), or only the 13 machine-readable metrics plus the SnowStat link. Engineering default: off.

Scout's registry and Gemini's QA baseline were reviewed on Dec 16. Their checks now covered in code: Schaumburg place 17-68003 (Cook and DuPage parts), Cook NSA vs Illinois SA labels, ILRQGSP quarterly, PCE YoY by calendar-month join, both fed funds bounds, exact cents for debt, controlled MOE null with flag, HTML-with-HTTP-200 rejected by layout checks, no C05/C04 ratio.

## Not done yet
- Mobile screenshot with real data (after the first refresh).
- Gemini QA handoff (after the preview URL exists).
