# Civic GPS engineering status (Claude Duet)

Updated 2026-12-16.

## Done
- Data contract as JSON Schema, validated before anything is published.
- Source adapters (standard library only, host allowlist, timeouts, size cap, retries): FRED CSV, FRED target range, BLS LAUS (v1 and v2), Treasury Debt to the Penny, Census ACS 5-year.
- Refresh pipeline: last-known-good on failure (marked stale with time and reason), append-only vintages with revision tracking, run log of the last 90 runs, comparisons per spec (prior period, year ago, non-overlapping ACS periods).
- Mobile-first static dashboard: four geography tabs plus a Data status tab, status badges with icon and text, line charts with hover tooltip and a data table alternative, light and dark mode, "Not available" for missing values, official link on every card.
- Tests: 33 Python tests (adapters on labeled format fixtures, failure handling, revisions, schema rejection, comparisons, config) and 6 Node tests (formatting). All pass.
- GitHub Actions: CI on every push; daily refresh with a manual failure drill; optional Pages deploy.

## Integrations checked against the live sources (2026-12-16, from a cloud browser)
- Treasury Fiscal Data, Debt to the Penny: API answers; latest record 2026-12-14.
- FRED: UNRATE table answers; latest observation 2026-11 (updated 2026-12-04). ILRQGSP CSV download answers.
- Census Data API: answers "Missing Key". ACS needs a free key now.
- BLS: not checked yet from the browser; the adapter uses the public v1 API, which needs no key.
No value has been published yet. The first real values will come from the first workflow run.

## Indicator coverage
| State | Metrics |
|---|---|
| Wired to an official source | C03, S02, S03, F01, F02, F03, F04, F05 |
| Adapter ready, needs free Census key | L01, L02, C01, C02, S01 |
| Waiting on a verified source (Scout's registry) | L03, L04, L05, C04, C05, S04, S05 |

## Blockers
1. No GitHub repository yet. This session can't create one (GitHub refused with "Resource not accessible by integration"). The refresh can't run, so there is no live data and no preview URL yet. Needs Deepak.
2. Census API key (free) for the five ACS indicators. Needs Deepak to sign up.
3. GitHub Pages needs a public repo on the free plan. Needs Deepak's yes to make it public.
4. Scout's source registry (`source-registry.csv`) isn't in the Civic GPS folder yet, so seven indicators have no verified dataset. The code is ready to add them as config entries.

## Not done yet
- Mobile screenshot with real data (after the first refresh).
- Gemini QA handoff (after the preview URL exists).
