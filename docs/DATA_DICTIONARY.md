# Civic GPS data dictionary

Generated from `config/metrics.json` (spec v1.0, 20 MVP indicators). Status meanings: **live** = adapter built and tested, fetched by the refresh job; **blocked** = adapter built, needs a free key; **pending_source** = no verified official source yet (waiting on Scout's source registry), the dashboard shows the official link only.

## Observation fields (data contract)

See `schema/observation.schema.json`. Every published value carries: metric_id, geography_id, period_start, period_end, value (null when missing, never zero), unit, source_owner, dataset_id, source_url, retrieved_at, release_date when published, quality_flags (preliminary, missing_in_source, derived_by_civic_gps, five_year_estimate), margin_of_error for ACS, revision_id (hash of the source record) and ingestion_status (ok or stale).

## Indicators

### L01 Population
- **geography_id:** 1768003
- **status:** blocked
- **unit:** people
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year B01003_001E
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5
- **methodology:** American Community Survey 5-year estimate of total population with 90% margin of error (B01003_001M). Compare non-overlapping 5-year periods only.
- **blocker:** Census Data API now requires a free API key. Add it as the CENSUS_API_KEY repository secret.
- **params:** `{"variable": "B01003_001", "geo": "place:68003", "in": "state:17"}`

### L02 Median household income
- **geography_id:** 1768003
- **status:** blocked
- **unit:** USD
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year B19013_001E
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5
- **methodology:** ACS 5-year median household income with 90% margin of error (B19013_001M). Dollar vintage is the last year of the period, so periods are not directly comparable without inflation adjustment.
- **blocker:** Census Data API now requires a free API key. Add it as the CENSUS_API_KEY repository secret.
- **params:** `{"variable": "B19013_001", "geo": "place:68003", "in": "state:17"}`

### L03 Police emergency response time
- **geography_id:** 1768003
- **status:** pending_source
- **unit:** minutes
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Village of Schaumburg Police Department
- **source_url:** https://www.villageofschaumburg.com/government/general-government/monthly-reports
- **methodology:** Not integrated. The village publishes department KPI dashboards and monthly reports; the definition (dispatch-to-arrival, call-to-arrival, priority level) must be verified before any value is shown.
- **blocker:** Waiting for Scout's source registry: exact KPI definition, cadence and a machine-readable source are not yet verified.

### L04 Fire emergency response time
- **geography_id:** 1768003
- **status:** pending_source
- **unit:** minutes
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Village of Schaumburg Fire Department
- **source_url:** https://www.villageofschaumburg.com/government/general-government/monthly-reports
- **methodology:** Not integrated. Exact metric (percentile or average, call types included) must be verified before any value is shown.
- **blocker:** Waiting for Scout's source registry: exact KPI definition, cadence and a machine-readable source are not yet verified.

### L05 Snow and ice service status
- **geography_id:** 1768003
- **status:** pending_source
- **unit:** status
- **cadence:** event-driven
- **adjustment:** not applicable
- **source_owner:** Village of Schaumburg Public Works
- **source_url:** https://www.villageofschaumburg.com/government
- **methodology:** Service information link only. Civic GPS does not show live clearance status.
- **blocker:** Link only. No official timestamped road-level feed has been verified; plowed roads are never inferred from vehicle positions.

### C01 Population
- **geography_id:** 17031
- **status:** blocked
- **unit:** people
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year B01003_001E
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5
- **methodology:** ACS 5-year total population with 90% margin of error.
- **blocker:** Census Data API now requires a free API key. Add it as the CENSUS_API_KEY repository secret.
- **params:** `{"variable": "B01003_001", "geo": "county:031", "in": "state:17"}`

### C02 Median household income
- **geography_id:** 17031
- **status:** blocked
- **unit:** USD
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year B19013_001E
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5
- **methodology:** ACS 5-year median household income with 90% margin of error.
- **blocker:** Census Data API now requires a free API key. Add it as the CENSUS_API_KEY repository secret.
- **params:** `{"variable": "B19013_001", "geo": "county:031", "in": "state:17"}`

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
- **source_url:** https://www.cookcountyil.gov/Budget
- **methodology:** Not integrated. Appropriations (adopted budget) must be kept separate from actual expenditures (C05).
- **blocker:** Waiting for Scout's source registry: fund scope and a machine-readable source are not yet verified.

### C05 Actual county expenditures
- **geography_id:** 17031
- **status:** pending_source
- **unit:** USD
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Cook County
- **source_url:** https://datacatalog.cookcountyil.gov/
- **methodology:** Not integrated. No budget-utilization figure is shown until C04 and C05 use the same fiscal year, fund scope and reporting basis.
- **blocker:** Waiting for Scout's source registry and a fiscal-year and fund-scope reconciliation with C04.

### S01 Population
- **geography_id:** 17
- **status:** blocked
- **unit:** people
- **cadence:** annual (ACS 5-year)
- **adjustment:** not applicable
- **source_owner:** U.S. Census Bureau
- **dataset_id:** ACS 5-year B01003_001E
- **source_url:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **adapter:** census_acs5
- **methodology:** ACS 5-year total population with 90% margin of error.
- **blocker:** Census Data API now requires a free API key. Add it as the CENSUS_API_KEY repository secret.
- **params:** `{"variable": "B01003_001", "geo": "state:17", "in": null}`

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
- **source_url:** https://par.illinoiscomptroller.gov/
- **methodology:** Not integrated. State-funds and all-funds measures must be labeled separately.
- **blocker:** Waiting for Scout's source registry: state funds versus all funds, and a machine-readable source.

### S05 State payment backlog
- **geography_id:** 17
- **status:** pending_source
- **unit:** USD
- **cadence:** to verify
- **adjustment:** not applicable
- **source_owner:** Illinois Office of the Comptroller
- **source_url:** https://par.illinoiscomptroller.gov/
- **methodology:** Not integrated. Not all obligations in a backlog are overdue; the official definition will be quoted when integrated.
- **blocker:** Waiting for Scout's source registry: the Comptroller's backlog definition and cadence must be verified.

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
