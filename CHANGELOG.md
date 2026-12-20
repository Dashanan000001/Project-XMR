# Changelog

## V1.0 pre-release audit

- Pinned Python wheels by version and SHA-256 and added an isolated simulation-only GitHub Actions job.
- Hardened authentication, worker safety checks, release verification and removal.
- Labeled simulated exports, checked payout reconciliation and added verified SQLite backups.
- Expanded regression tests and documented open acceptance checks in the [audit](docs/audit.md).

## V1.0

- Added a private JSON roster, mainnet address validation, CPU profiles, schedules, thermal thresholds and memory limits.
- Added local PowerShell setup, pinned XMRig x64 download verification, manual operation, opt-in sign-in launch and conservative removal.
- Added read-only MoneroOcean and CoinGecko polling, authenticated FastAPI access, SQLite history and CSV export.
- Added a responsive dashboard with worker comparisons, availability, revenue estimates, pool payments and an electricity-aware calculator.
- Added offline simulations, automated tests, operating guides and a Windows acceptance checklist.

Windows hardware and live mining acceptance remain pending. See [verification](docs/verification.md).
