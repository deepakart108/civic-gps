# Civic GPS data dictionary

Generated from `config/metrics.json` (spec v1.0, 20 MVP indicators; sources per Scout's source-registry.csv, Dec 16, 2026). Status: **live** = adapter built and tested, fetched by the refresh job; **pending_source** = no value shown (dated snapshot awaiting a product decision, link only, or on hold); the reason is in `blocker`.

## Observation fields (data contract)

See `schema/observation.schema.json`. Every published value carries: metric_id, geography_id, period_start, period_end, value (null when missing, never zero), unit, source_url, dataset_id, retrieved_at, source_release_at when known, raw_vintage, revision_id, adjustment, methodology, price_basis, margin_of_error (ACS), ingestion_status (ok or stale), quality_flags (preliminary, missing_in_source, derived_by_civic_gps, five_year_estimate, moe_controlled), and optional value_lower (range), components (debt split) and value_text (exact decimal from source).

## Indicators

### L01 Population
- **geography_id:** 1768003
- **status:** live
- **unit:** people
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year table-based Summary File B01003
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5_sf
- **methodology:** American Community Survey 5-year estimate of total population with 90% margin of error (B01003_001M). Compare non-overlapping 5-year periods only. Fetched from the keyless ACS table-based Summary File (route tested in Scout's source registry, Dec 16, 2026). A controlled estimate has no published margin of error (shown as not published, never zero).
- **params:** `{"table": "B01003", "sf_geo_id": "1600000US1768003", "api_variable": "B01003_001", "api_geo": "place:68003", "api_in": "state:17"}`

### L02 Median household income
- **geography_id:** 1768003
- **status:** live
- **unit:** USD
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year table-based Summary File B19013
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5_sf
- **methodology:** ACS 5-year median household income with 90% margin of error (B19013_001M). Dollar vintage is the last year of the period, so periods are not directly comparable without inflation adjustment. Fetched from the keyless ACS table-based Summary File (route tested in Scout's source registry, Dec 16, 2026). A controlled estimate has no published margin of error (shown as not published, never zero).
- **params:** `{"table": "B19013", "sf_geo_id": "1600000US1768003", "api_variable": "B19013_001", "api_geo": "place:68003", "api_in": "state:17"}`

### L03 Police emergency response time
- **geography_id:** 1768003
- **status:** pending_source
- **unit:** minutes
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Village of Schaumburg Police Department
- **source_url:** https://www.villageofschaumburg.com/home/showpublisheddocument/6465/639155657466800000#page=176
- **methodology:** Not integrated. The village publishes department KPI dashboards and monthly reports; the definition (dispatch-to-arrival, call-to-arrival, priority level) must be verified before any value is shown.
- **blocker:** Scout's registry: official value is a dated budget KPI (average dispatch-to-arrival, top-priority calls), not a live feed. Shown as a dated snapshot only if Deepak approves snapshot cards.

### L04 Fire emergency response time
- **geography_id:** 1768003
- **status:** pending_source
- **unit:** minutes
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Village of Schaumburg Fire Department
- **source_url:** https://www.villageofschaumburg.com/home/showpublisheddocument/6465/639155657466800000#page=157
- **methodology:** Not integrated. Exact metric (percentile or average, call types included) must be verified before any value is shown.
- **blocker:** Scout's registry: dated budget KPI 'Fire Response Time'; current percentile and clock boundaries not restated. Snapshot card only if approved; no trend across methods.

### L05 Snow and ice service status
- **geography_id:** 1768003
- **status:** pending_source
- **unit:** status
- **cadence:** event-driven
- **adjustment:** not applicable
- **source_owner:** Village of Schaumburg Public Works
- **source_url:** https://www.schaumburg.com/snowstat
- **methodology:** Service information link only. Civic GPS does not show live clearance status.
- **blocker:** Link only by design: SnowStat covers village-maintained roads during activated operations and has no timestamped road-level feed. No value is shown.

### C01 Population
- **geography_id:** 17031
- **status:** live
- **unit:** people
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year table-based Summary File B01003
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5_sf
- **methodology:** ACS 5-year total population with 90% margin of error. Fetched from the keyless ACS table-based Summary File (route tested in Scout's source registry, Dec 16, 2026). A controlled estimate has no published margin of error (shown as not published, never zero).
- **params:** `{"table": "B01003", "sf_geo_id": "0500000US17031", "api_variable": "B01003_001", "api_geo": "county:031", "api_in": "state:17"}`

### C02 Median household income
- **geography_id:** 17031
- **status:** live
- **unit:** USD
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year table-based Summary File B19013
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5_sf
- **methodology:** ACS 5-year median household income with 90% margin of error. Fetched from the keyless ACS table-based Summary File (route tested in Scout's source registry, Dec 16, 2026). A controlled estimate has no published margin of error (shown as not published, never zero).
- **params:** `{"table": "B19013", "sf_geo_id": "0500000US17031", "api_variable": "B19013_001", "api_geo": "county:031", "api_in": "state:17"}`

### C03 Unemployment rate
- **geography_id:** 17031
- **status:** live
- **unit:** percent
- **cadence:** monthly
- **adjustment:** not seasonally adjusted
- **source_owner:** U.S. Bureau of Labor Statistics
- **dataset_id:** BLS LAUS LAUCN170310000000003
- **source_url:** https://data.bls.gov/timeseries/LAUCN170310000000003
- **adapter:** bls_timeseries
- **methodology:** Local Area Unemployment Statistics, Cook County. County data are not seasonally adjusted, so compare the same month across years. The latest month is often preliminary.
- **params:** `{"series_id": "LAUCN170310000000003"}`

### C04 Adopted county budget
- **geography_id:** 17031
- **status:** pending_source
- **unit:** USD
- **cadence:** annual
- **adjustment:** not applicable
- **source_owner:** Cook County Department of Budget and Management Services
- **source_url:** https://www.cookcountyil.gov/news/cook-countys-strong-fiscal-leadership-delivers-balanced-976-billion-budget
- **methodology:** Not integrated. Appropriations (adopted budget) must be kept separate from actual expenditures (C05).
- **blocker:** Scout's registry: adopted FY2027 total (Dec 1, 2026 to Nov 30, 2027) is a rounded figure in an official announcement, not a feed. Snapshot card only if approved.

### C05 Actual county expenditures
- **geography_id:** 17031
- **status:** pending_source
- **unit:** USD
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Cook County
- **source_url:** https://www.cookcountyil.gov/sites/g/files/ywwepo161/files/documents/2026-07/Annual%20Comprehensive%20Financial%20Report%202025.pdf#page=55
- **methodology:** Not integrated. No budget-utilization figure is shown until C04 and C05 use the same fiscal year, fund scope and reporting basis.
- **blocker:** Scout's registry: audited FY2025 governmental-funds expenditures from the ACFR (PDF). Never divided by C04. Snapshot card only if approved.

### S01 Population
- **geography_id:** 17
- **status:** live
- **unit:** people
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year table-based Summary File B01003
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5_sf
- **methodology:** ACS 5-year total population with 90% margin of error. Fetched from the keyless ACS table-based Summary File (route tested in Scout's source registry, Dec 16, 2026). A controlled estimate has no published margin of error (shown as not published, never zero).
- **params:** `{"table": "B01003", "sf_geo_id": "0400000US17", "api_variable": "B01003_001", "api_geo": "state:17"}`

### S02 Unemployment rate
- **geography_id:** 17
- **status:** live
- **unit:** percent
- **cadence:** monthly
- **adjustment:** seasonally adjusted
- **source_owner:** U.S. Bureau of Labor Statistics
- **dataset_id:** BLS LAUS LASST170000000000003
- **source_url:** https://data.bls.gov/timeseries/LASST170000000000003
- **adapter:** bls_timeseries
- **methodology:** Local Area Unemployment Statistics, Illinois statewide, seasonally adjusted. The latest month is often preliminary.
- **params:** `{"series_id": "LASST170000000000003"}`

### S03 Real state GDP
- **geography_id:** 17
- **status:** live
- **unit:** millions of chained 2017 USD (SAAR)
- **cadence:** quarterly
- **adjustment:** seasonally adjusted annual rate
- **source_owner:** U.S. Bureau of Economic Analysis (distributed by FRED, Federal Reserve Bank of St. Louis)
- **dataset_id:** FRED ILRQGSP (BEA regional accounts)
- **source_url:** https://fred.stlouisfed.org/series/ILRQGSP
- **adapter:** fred_csv
- **methodology:** BEA real GDP by state, quarterly level. Change is shown against the prior quarter and the same quarter a year earlier.
- **params:** `{"series_id": "ILRQGSP"}`

### S04 State expenditures
- **geography_id:** 17
- **status:** pending_source
- **unit:** USD
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Illinois Office of the Comptroller
- **source_url:** https://illinoiscomptroller.gov/__media/sites/comptroller/assets/File/TradBudg/FY2025TraditionalBudgetary.pdf#page=17
- **methodology:** Not integrated. State-funds and all-funds measures must be labeled separately.
- **blocker:** Scout's registry: FY2025 appropriated-funds warrants excluding transfers, from an annual PDF. Snapshot card only if approved.

### S05 State payment backlog
- **geography_id:** 17
- **status:** pending_source
- **unit:** USD
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Illinois Office of the Comptroller
- **source_url:** https://www.illinoiscomptroller.gov/Index.cfm
- **methodology:** Not integrated. Not all obligations in a backlog are overdue; the official definition will be quoted when integrated.
- **blocker:** On hold: the Comptroller's site warns some online data may be inaccurate during system outage recovery. No value until the warning clears and the definition is confirmed.

### F01 PCE inflation, year over year
- **geography_id:** US
- **status:** live
- **unit:** percent
- **cadence:** monthly
- **adjustment:** seasonally adjusted index
- **source_owner:** U.S. Bureau of Economic Analysis (distributed by FRED)
- **dataset_id:** FRED PCEPI (BEA)
- **source_url:** https://fred.stlouisfed.org/series/PCEPI
- **adapter:** fred_csv
- **methodology:** Calculated by Civic GPS from the official PCE price index: 100 x (index this month / index same month a year earlier - 1). Rounded for display only.
- **params:** `{"series_id": "PCEPI", "transform": "yoy_pct"}`
- **target:** `{"value": 2.0, "unit": "percent", "label": "FOMC longer-run inflation goal (PCE)", "owner": "Federal Open Market Committee", "source_url": "https://www.federalreserve.gov/monetarypolicy/files/FOMC_LongerRunGoals.pdf", "as_of": "Statement on Longer-Run Goals and Monetary Policy Strategy"}`

### F02 Unemployment rate
- **geography_id:** US
- **status:** live
- **unit:** percent
- **cadence:** monthly
- **adjustment:** seasonally adjusted
- **source_owner:** U.S. Bureau of Labor Statistics (distributed by FRED)
- **dataset_id:** FRED UNRATE (BLS CPS LNS14000000)
- **source_url:** https://fred.stlouisfed.org/series/UNRATE
- **adapter:** fred_csv
- **methodology:** Civilian unemployment rate from the Current Population Survey, seasonally adjusted.
- **params:** `{"series_id": "UNRATE"}`

### F03 Real GDP growth (annualized)
- **geography_id:** US
- **status:** live
- **unit:** percent
- **cadence:** quarterly
- **adjustment:** seasonally adjusted annual rate
- **source_owner:** U.S. Bureau of Economic Analysis (distributed by FRED)
- **dataset_id:** FRED A191RL1Q225SBEA (BEA NIPA Table 1.1.1)
- **source_url:** https://fred.stlouisfed.org/series/A191RL1Q225SBEA
- **adapter:** fred_csv
- **methodology:** Percent change from the preceding quarter, expressed at an annual rate, as published by BEA. Estimates are revised; every vintage is kept.
- **params:** `{"series_id": "A191RL1Q225SBEA"}`

### F04 Federal funds target range
- **geography_id:** US
- **status:** live
- **unit:** percent
- **cadence:** event-driven (FOMC decisions)
- **adjustment:** not applicable
- **source_owner:** Board of Governors of the Federal Reserve System (distributed by FRED)
- **dataset_id:** FRED DFEDTARL / DFEDTARU (Federal Reserve)
- **source_url:** https://fred.stlouisfed.org/series/DFEDTARU
- **adapter:** fred_range
- **methodology:** Lower and upper bounds of the FOMC target range. The value field holds the upper bound and value_lower holds the lower bound. History keeps only the days the range changed.
- **params:** `{"lower_series_id": "DFEDTARL", "upper_series_id": "DFEDTARU"}`

### F05 Federal debt outstanding
- **geography_id:** US
- **status:** live
- **unit:** USD
- **cadence:** daily (business days)
- **adjustment:** not applicable
- **source_owner:** U.S. Department of the Treasury, Bureau of the Fiscal Service
- **dataset_id:** Treasury Fiscal Data: Debt to the Penny
- **source_url:** https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/
- **adapter:** treasury_debt_to_penny
- **methodology:** Total public debt outstanding (gross debt). Debt held by the public and intragovernmental holdings are kept as separate components. Daily values are kept for the latest year; month-end values before that.
