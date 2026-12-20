# PROJECT XMR V1.0

**Distributed CPU Mining & Analytics** · MR. DASHANAN

Manage personally owned or explicitly authorized Windows 10/11 x64 computers from PowerShell. Monitor them through one password-protected dashboard on a computer or phone. The worker runs the official XMRig console locally. The dashboard reads MoneroOcean and CoinGecko over HTTPS and never launches mining software.

[Pre-release audit](docs/audit.md) · [Windows setup](docs/windows.md) · [Dashboard deployment](docs/deployment.md) · [Metrics](docs/analytics.md) · [Removal](docs/maintenance.md) · [Troubleshooting](docs/troubleshooting.md) · [Security](SECURITY.md)

![Overview with eight explicitly simulated workers](docs/dashboard.png)

[View the mobile layout](docs/mobile.png). Both screenshots use simulated data.

## Try the dashboard without mining

Use 64-bit Python 3.12 for the tested dependency set. Run the following from the repository root. These PowerShell commands set up an isolated dashboard environment and prompt for a unique password. They leave any existing .env file untouched.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.password
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Paste the printed **hash line** in place of the blank XMR_PASSWORD_HASH line. Set XMR_LOCAL_HTTP=1 and XMR_DEMO=1. Save, close the editor and launch one process.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app:create_app --factory --env-file .env --host 127.0.0.1 --port 8787 --no-proxy-headers
```

Open [127.0.0.1:8787](http://127.0.0.1:8787) and sign in with the password you chose. The simulation is visibly labeled and uses its own SQLite file. Ctrl+C stops the dashboard. For Linux and TLS hosting see [Deployment](docs/deployment.md).

## Connect real computers

1. On each authorized PC run `.\setup\Worker.ps1 Prepare` and `.\setup\Worker.ps1 Identify`. Reserve a different name and generated ID for each PC.
2. Make a private copy of [config.example.json](config.example.json) as `config/local.json`. Replace the placeholders with the **public** mainnet receiving address, the supported host `gulf.moneroocean.stream` and enrolled IDs. Use TLS port 443. Never enter wallet secrets.
3. Follow the [worker guide](docs/windows.md) to check hardware, install, inspect and run. Startup is manual until the owner explicitly enables logon startup. No inbound worker port is needed across networks.
4. Place the same roster on the monitor. Set XMR_DEMO=0 and restart it. For remote viewing use the [HTTPS configuration](docs/deployment.md). Keep the database on persistent local storage.

## What is measured

- The pool reports wallet hashrate, share counts, paid and unpaid amounts, payouts and the latest share for each worker when available. Unavailable readings appear as dashes or chart gaps.
- Compare workers over 24 hours, 7 days and 30 days. Choose a worker in the table, select another under **Compare with**, then change the metric or time range. CSV exports preserve raw observations.
- The calculator models hourly through annual returns and optional electricity charges. Set the electricity rate to zero for free power. Confirmed payout records and forecasts have separate views. Pool payment records do not verify blockchain confirmations.
- V1.0 supports MoneroOcean. The roster is local and owner-managed. Other providers require a new data adapter and verified worker settings. See [Metric definitions](docs/analytics.md).

## Development and verification

```powershell
.\.venv\Scripts\python.exe -m pip install -r tests/requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

The [simulated workflow](.github/workflows/simulated-tests.yml) also exercises the browser. See [verification](docs/verification.md) for pinned test dependencies, release checks and the outstanding Windows acceptance checklist.

Tests use temporary databases, synthetic addresses, fake release archives, mocked processes and HTTP responses. Never start mining in Codex, CI, GitHub Actions or on a monitoring host.

| Directory | Responsibility |
| --- | --- |
| setup, miner | PowerShell entry point, visible Windows console, verified installer, limits and removal |
| config | Shared JSON validation and private local roster |
| backend | Read-only statistics collector, authentication, exports and financial calculations |
| dashboard | Dependency-free HTML, CSS, SVG and JavaScript |
| database | Schema and ignored local SQLite files |
| tests, docs | Simulation tests and operating guides |

See [PLAN.md](PLAN.md) and [CHANGELOG.md](CHANGELOG.md) for scope and release notes.
