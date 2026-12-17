# Civic GPS repository operations

This document defines proposed repository security and operational controls.
It does not change GitHub repository settings.

## Repository hardening

### Main branch

1. Require a pull request for normal code changes.
2. Require the `CI / test` status check and CodeQL checks before merging.
3. Require at least one approving review for code changes.
4. Require linear history and reject force pushes and deletions.
5. Allow the automated refresh bot to push only data commits.

The refresh workflow commits `data/` directly to `main`. If branch protection
requires pull requests, the workflow needs an explicitly authorized GitHub App
or deploy-key bypass. Otherwise, preserve a direct-push policy for the
`civic-gps-bot` identity while enforcing status checks and blocking force pushes.
Using a personal access token for bypass is not recommended.

### Release and merge policy

- Use squash merges for human pull requests.
- Keep release and deployment changes separate from data refresh commits.
- Keep workflow changes reviewable and require CodeQL plus CI.
- Require Dependabot pull requests to pass CI before merge.

## Dependency management

`requirements.txt` is a version-pinned runtime lock. `requirements.in` declares
the direct dependency. Python upgrades should be performed in a clean Python
3.12 environment and reviewed with `pip check` and the test suites.

Dependabot monitors:

- Direct and transitive Python packages under `requirements.txt`.
- GitHub Actions used in workflows.

For stronger supply-chain guarantees, add a SHA-256 requirement file or migrate
to a lock workflow with `pip-tools` or PEP 751 tooling. Adding hashes may require
a separate implementation review because it can affect refresh workflows.

## Immutable Actions

Existing workflows should reference immutable commit SHAs:

| Action | Tag | Commit |
|---|---|---|
| actions/checkout | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| actions/setup-python | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| actions/setup-node | v7.2.0 | `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` |
| actions/upload-artifact | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| actions/upload-pages-artifact | v5.0.1 | `184611a949513b20f61dfa428290541c8711cfdf` |
| actions/deploy-pages | v5.0.1 | `368f82528645a54fb793d4d04e342629a3f51346` |
| github/codeql-action | v4.39.7 | `536ab0cf61cdc964bbc218ac93b5274e7c297b2c` |

Dependabot updates the SHA and its inline version comment.

## Operational monitoring

The read-only deployment-health workflow runs after the scheduled refresh and:

- Checks the GitHub Pages root.
- Checks `data/latest.json` and `data/status.json`.
- Warns when the snapshot is older than 36 hours.
- Reports metrics in `stale` or `failed` state.
- Fails the monitor job when deployment health or data freshness is unacceptable.

GitHub Actions notifications or repository status alerts should be configured
by the repository owner. The workflow does not change data or deployment state.

The refresh workflow should also publish a run summary that distinguishes source
failures from deployment failures. A later approved enhancement may add issue
creation or external paging, but is not required for this public MVP.

## CI and security

- CI runs Python and JavaScript tests and `pip check`.
- CI compiles Python sources to catch syntax/import-time issues.
- CodeQL scans JavaScript/TypeScript and Python on pushes, pull requests and a
  weekly schedule.
- Secret scanning and push protection should remain enabled.
- Dependabot alerts and security updates should be enabled for public-code
  dependency risk review.

## Free versus paid

The following are available for this public repository without additional paid
service charges:

- GitHub Actions.
- GitHub Pages.
- CodeQL for public repositories.
- Secret scanning and push protection.
- Dependabot alerts and version updates.
- Repository rules and required status checks.
- Workflow artifacts and scheduled monitoring.

Additional commercial services would be needed only for:

- Advanced private-repository security or enterprise policy management.
- Long-term external metrics, logs and incident paging.
- SLO dashboards or centralized uptime monitoring.
- A managed secret vault beyond GitHub Actions secrets.
- A custom domain or enterprise hosting outside GitHub Pages.

No paid service or production setting is proposed by this change.
