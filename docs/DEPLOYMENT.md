# Civic GPS deployment guide

Everything here uses free tiers only. Nothing touches deepaknair.com or its WordPress hosting.

## 1. Repository (Deepak's step)
1. On GitHub (account deepakart108), create an empty repository named `civic-gps`.
   - Public: GitHub Pages and Actions minutes are free. Making it public publishes the code and data, so it is Deepak's decision.
   - Private: Actions still work within the free minutes, but Pages on a private repo needs a paid plan, so the preview would be the workflow artifact only.
2. Give Claude access to it (Claude GitHub App or attach the repo to the session), or push the code yourself:
   `git remote add origin https://github.com/deepakart108/civic-gps.git && git push -u origin main`

## 2. Free keys (optional but recommended)
- `CENSUS_API_KEY`: free signup at https://api.census.gov/data/key_signup.html . Optional alternative route for the ACS metrics; the keyless Summary File is used by default.
- `BLS_API_KEY`: free registration at https://data.bls.gov/registrationEngine/ . Gives 20 years of BLS history instead of 3.
Add each under Settings > Secrets and variables > Actions > Secrets. Keys are only read by the workflow and are never written to the site or the repo.

## 3. First refresh
Actions > "Refresh official data" > Run workflow. It runs tests, fetches every live source, validates, builds `dist/`, uploads it as an artifact and commits `data/` (history and vintages).
The schedule then runs daily at 15:23 UTC (9:23 AM Central in winter).

## 4. Preview on GitHub Pages (public repo only)
1. Settings > Pages > Source: GitHub Actions.
2. Settings > Secrets and variables > Actions > Variables: add `PAGES_ENABLED` = `true`.
3. Run the refresh workflow again. The site appears at https://deepakart108.github.io/civic-gps/ .
No custom domain or DNS change is used.

## 5. Failure drill (Gate C)
Run the workflow with `simulate_failure` = `F02,F05`. Those metrics stay at their last verified value, show as stale with the time and reason, and nothing is committed.
