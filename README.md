# PROJECT XMR V1.0

**Monero CPU mining management and centralized worker analytics** · MR. DASHANAN

PROJECT XMR brings together a local, explicitly authorized Windows mining workflow and a separate read-only dashboard for monitoring pool-reported performance.

> **Pre-release / evaluation build:** Automated simulated tests have passed. Actual Windows installation, thermal behavior, startup and live mining/payout acceptance are still pending. Do not treat this build as production-validated.

| Component | What it does | Interface |
| --- | --- | --- |
| [Monitor CLI](dashboard_cli.py) | Set up and open the private local dashboard, including offline demo mode | Python / PowerShell |
| [Worker CLI](worker_cli.py) | Guided, locally confirmed worker configuration and visible mining session | Python / PowerShell |
| [Original Windows workflow](docs/windows.md) | Review hardware checks, individual worker commands and maintenance | PowerShell |
| [Analytics and profitability](docs/analytics.md) | Explain pool statistics, history, earnings estimates and CSV exports | Web dashboard |
| [Security and maintenance](SECURITY.md) | Document trust boundaries, local controls and privacy requirements | Documentation |

The dashboard never launches mining software. Workers are operated only on owned or expressly authorized computers, with standard Windows security protections, resource limits and a visible stop mechanism.

[Pre-release audit](docs/audit.md) · [Windows setup](docs/windows.md) · [Dashboard deployment](docs/deployment.md) · [Metrics](docs/analytics.md) · [Removal](docs/maintenance.md) · [Troubleshooting](docs/troubleshooting.md) · [Security](SECURITY.md)

![Overview with eight explicitly simulated workers](docs/dashboard.png)

[View the mobile layout](docs/mobile.png). Both screenshots use simulated data.

## CLI dashboard quick start (Windows)

On a monitoring PC with Git and 64-bit Python 3.12 installed, open normal PowerShell. No administrator privileges or ZIP extraction are needed. Sign in through your usual authenticated Git client if access is restricted.

```powershell
git clone https://github.com/Dashanan000001/Project-XMR.git
Set-Location Project-XMR
```

Review the checked-out source, including [dashboard_cli.py](dashboard_cli.py). From that directory:

```powershell
py -3.12 dashboard_cli.py --check
py -3.12 dashboard_cli.py
```

The second command installs hash-locked dashboard dependencies in a separate virtual environment, checks dependency consistency, prompts for a session password, and launches the visible read-only demo dashboard on http://127.0.0.1:8787. Open that address in your browser and sign in. Ctrl+C stops the server. The existing .env and worker setup remain untouched. Subsequent launches can use the same second command; the password is selected for each session.

For an existing private, validated monitor roster, use `py -3.12 dashboard_cli.py --mode live` to read pool statistics locally. The CLI never installs or starts a miner, registers startup tasks or performs remote worker operations. It works alongside the existing documented Windows worker workflow, rather than replacing it. For a remote dashboard, follow the separate HTTPS deployment instructions.

The original manual dashboard quick start is retained below.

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

## Interactive worker CLI (Windows)

Use a personally owned or explicitly authorized Windows 10/11 x64 computer with 64-bit Python 3.12, Git or an extracted reviewed checkout, and working CPU temperature sensors exposed by the LibreHardwareMonitor WMI provider. Review [worker_cli.py](worker_cli.py), the existing [worker guide](docs/windows.md), and official release pin before using it. Run in normal interactive PowerShell, not as Administrator.

From the reviewed repository root:

```powershell
py -3.12 worker_cli.py --check
py -3.12 worker_cli.py
```

The second command prompts before preparing dependencies, creates a local identity, and prompts for the public payout address and worker name if no local roster exists. New rosters use ECO and manual startup; choose appropriate stop/resume CPU temperature limits for the hardware. An existing roster is never overwritten. The CLI requires working thermal monitoring, checks hardware compatibility, asks before installing the checksum-verified XMRig release, and displays the exact local mining configuration before requiring a separate START confirmation. Ctrl+C stops the visible session. No remote execution, administrator elevation, background startup or auto-propagation is added. If approval or a prerequisite is missing, the workflow stops rather than overriding security protections.

Existing users can continue using the original manual worker workflow below. The dashboard CLI remains separate. Windows end-to-end and live mining acceptance tests are still required.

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
