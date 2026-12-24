# Changelog

## V2.0 FINAL release candidate

- Guided Windows prerequisites, local consent and custom CPU targets with thermal checks.
- USD and INR projections, break-even tariff, monitoring container and private configuration recovery.
- Local simulation suite passed 103 tests in 66.85 seconds. Linux CI passed 103 tests. Windows CI passed 57 simulated tests. The Docker demo initialized as UID 10001 with networking disabled, a read-only root and no miner module.
- Security review retained hash locks, fixed local consent gaps and restricted Docker build context and runtime privileges. No credentials or personal addresses belong in Git. No public deployment or physical Windows validation was performed. The Windows acceptance checklist remains open.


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
