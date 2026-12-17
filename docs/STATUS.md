# Civic GPS engineering status (Claude Duet)

Updated 2026-12-16, 5:15 PM CT.

## Done
- Data contract as JSON Schema, validated before anything is published.
- Source adapters (standard library only, host allowlist, timeouts, size cap, retries): FRED CSV, FRED target range, BLS LAUS (v1 and v2), Treasury Debt to the Penny (exact cents, 0.00 breakouts treated as not reported), Census ACS 5-year Summary File (no key, streamed, controlled MOE shown as not published) and the keyed Census API as an alternative.
- Refresh pipeline: last-known-good on failure (marked stale with time and reason), append-only vintages with revision tracking, run log of the last 90 runs, comparisons per spec (prior period, year ago, non-overlapping ACS periods).
- Mobile-first static dashboard: four geography tabs plus a Data status tab, status badges with icon and text, line charts with hover tooltip and a data table alternative, light and dark mode, "Not available" for missing values, official link on every card.
- Tests: 42 Python tests (adapters on labeled format fixtures, failure handling, revisions, schema rejection, comparisons, snapshots, config) and 9 Node tests (formatting). All pass.
- GitHub Actions: CI on every push; daily refresh with a manual failure drill; optional Pages deploy.

## World Benchmarks tab (2026-12-17, in review)
- New tab on a separate branch and pull request, not merged or deployed. Life expectancy and GDP per person (PPP) for the U.S. and the six other G7 countries, India and Brazil optional, peer median as a reference. Tests: Python (shared year, peer median, missing values, older-year guard, stale and failed states, schema) and Node (chart model, scale, Not available text, keys across six tabs).
- The World Bank step has a time budget and may fail without stopping the job, so a slow or failing World Bank API cannot hold up the other tabs' daily refresh.
- A no-commit, no-deploy test refresh on GitHub Actions (run 50105579571) fetched both indicators live: life expectancy for 2024 (U.S. 78.9 years, peer median 82.5) and output per person for 2025 (U.S. Int$76,931, peer median Int$54,659). The life expectancy values match the World Bank site; both medians were recomputed by hand.
- Not yet verified: the output per person values against data.worldbank.org, and the layout on a real 390 px phone screen.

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
| Dated official snapshot, shown and labeled not live (approved Dec 16) | L03, L04, C04, C05, S04 |
| Link only by design | L05 |
| On hold (publisher warning) | S05 |

## Blockers and open items
1. Resolved: Deepak switched on GitHub Pages at 1:34 PM CT. Preview: https://deepakart108.github.io/civic-gps/ , republished after every refresh.
2. The five ACS values (L01, L02, C01, C02, S01) still need a cross-check outside the Census Summary File.
3. Resolved: Deepak approved the five dated snapshot cards on Dec 16 ("Turn them on"). All five are shown. L03 and L04 were read in the village's budget PDF in Deepak's Chrome at 5 PM CT on his "Open it in Chrome" (the PDF refuses Civic GPS's own tools).

Scout's registry and Gemini's QA baseline were reviewed on Dec 16. Their checks now covered in code: Schaumburg place 17-68003 (Cook and DuPage parts), Cook NSA vs Illinois SA labels, ILRQGSP quarterly, PCE YoY by calendar-month join, both fed funds bounds, exact cents for debt, controlled MOE null with flag, HTML-with-HTTP-200 rejected by layout checks, no C05/C04 ratio.

## Dated snapshot cards (2026-12-16)
| ID | Card | Figure | Period | Source and check |
|---|---|---|---|---|
| C04 | Adopted county budget | $9.76 billion (rounded by the county) | FY2027, Dec 1, 2026 to Nov 30, 2027 | Cook County release of Nov 19, 2026; read on the county's page Dec 16 |
| C05 | Actual county expenditures | $3,510.4 million, governmental funds | FY2025, ended Nov 30, 2025 | Audited ACFR dated May 31, 2026; read in its financial analysis section. Scout cites $3,510,364,688 in Exhibit 5, which rounds to the same figure |
| S04 | State expenditures | $131,555 million, appropriated-funds warrants excluding transfers | FY2025, Jul 1, 2024 to Jun 30, 2025 | Illinois Comptroller FY2025 Traditional Budgetary Financial Report (Dec 2025), Appropriated Funds Analysis of Warrants Issued |
| L03 | Police response time | 4:41, average for high priority calls, dispatch to arrival (target 4:52 or less) | Village FY 2025/26 to date, through Mar 1, 2026 | Village FY 26/27 budget proposal (April 2026), Police KPI table, PDF page 176; read in Deepak's Chrome Dec 16 |
| L04 | Fire response time | 7:19 (target 7:00 or less) | Village FY 2025/26 to date, through Mar 1, 2026 | Same budget document, Fire KPI table, PDF page 157. The table does not say whether it is an average or a percentile, or which calls it covers; the card says so |

## QA handoff for Gemini (2026-12-16)
Preview: https://deepakart108.github.io/civic-gps/ (rebuilt after every daily refresh). Code: https://github.com/deepakart108/civic-gps. Please check, and log findings in the shared Civic GPS folder:
1. The five ACS values not yet cross-checked outside the Census Summary File: L01 Schaumburg population 76,868 (MOE 548), L02 Schaumburg median household income $97,514 (MOE 3,306), C01 Cook County population 5,182,090 (MOE not published), C02 Cook County median household income $83,498 (MOE 630), S01 Illinois population 12,694,798 (MOE not published). All ACS 2020-2024.
2. The five snapshot cards: L03, L04, C04, C05 (including Exhibit 5's exact total) and S04 against the linked reports, and that each card reads as dated and not live. For L03 and L04, also check that the village fiscal year starts May 1 (the card's period start; not stated on the KPI pages).
3. Scout's QA list: both parts of Schaumburg geography, controlled MOE shown as not published (never zero), Cook NSA vs Illinois SA, F01 same-vintage calendar join, F04 bounds on the same date, F05 exact cents and same-day components, no C05/C04 ratio.
4. Phone-width layout, keyboard tab navigation, dark mode, and the "Not available" wording.
Known small copy issues not yet fixed: the F04 comparison reads "No change vs before the last change", and the F04 data table caption says "latest 35".

## Not done yet
- Done: preview checked at phone width with real data (Dec 16).
- Done: L03 and L04 snapshot cards (Dec 16, 5 PM CT).
- Gemini's QA pass (handoff above).
