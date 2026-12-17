# Test fixtures

These files are **test fixtures only**. They imitate the *format* of each
official source so the parsers can be tested offline. Their numbers are
not official observations and must never be shown in the dashboard or
copied into `data/`.

`census_sf_b01003.dat` is a made-up format fixture for the ACS table-based
Summary File layout (pipe-delimited, GEO_ID / _E001 / _M001). Its numbers are
not real and are never published.

`worldbank_page.json` and `worldbank_error_page.html` are made-up format
fixtures for the World Bank API v2 (one JSON page, and the HTML error page the
API sometimes returns in place of JSON). Their years and numbers are not real
and are never published.
