# PROJECT XMR V1.0 implementation plan

Owner MR. DASHANAN · Target Windows 10/11 x64 · Baseline d165134

1. Inspect the repository. The initial main branch has a two-line README, no application and no build tooling.
2. Separate the local Windows CLI from the read-only FastAPI monitor. Workers connect outbound to the pool. Only the server polls HTTPS statistics and stores history. Browsers query the server. No command channel connects them.
3. Validate shared JSON, public addresses, explicit per-machine names, resources, local schedules, startup and thermal settings. Keep local state and credentials out of Git.
4. Select a documented pool API, map its units and timestamps, isolate partial failures, and retrieve XMR/USD independently. Preserve missing values.
5. Implement authenticated monitoring with bounded background polling, read-only API routes and protected dashboard assets.
6. Build responsive black and gold HTML, CSS and JavaScript with worker status, financial data and interactive charts.
7. Store UTC snapshots, worker history and distinct pool payments in SQLite. Aggregate time windows, retain gaps and support CSV.
8. Calculate expected production, fees, costs and net returns separately from pool accounting. Validate scenarios including free electricity.
9. Implement a visible, opt-in Windows PowerShell workflow for preflight, verified official XMRig installation, manual operation, logon startup and safe removal.
10. Use pytest with mock network responses, simulated workers, temporary files and a disposable database. Never mine in cloud development or CI.
11. Review authentication, network boundaries, download integrity, file ownership, startup, query cost and failure behavior. Exercise the UI on desktop and narrow viewports.
12. Fix findings and document deployment, limitations, troubleshooting, maintenance, removal and Windows acceptance checks.

## Acceptance boundaries

The server never installs or runs a miner. Pool silence and unsuccessful observations must be distinguishable. The owner selects every worker locally. No elevated privileges, security exclusions or hidden startup. Never handle wallet secrets. A real Windows hardware and pool acceptance run belongs on an authorized dedicated computer and remains separate from automated validation.

## Implementation status

The source, simulated tests, UI checks and operating guides for phases 1–12 are on the implementation branch. The selected integrations are MoneroOcean and CoinGecko. See [verification](docs/verification.md) for test scope and the outstanding Windows, live pool and remote deployment checks.
