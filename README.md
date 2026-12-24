# PROJECT XMR V2.0 FINAL

**Monero CPU mining management and centralized worker analytics** · MR. DASHANAN

PROJECT XMR brings together a local, explicitly authorized Windows mining workflow and a separate read-only dashboard for monitoring pool-reported performance.

> **Pre-release / evaluation build:** Automated simulated tests have passed. Actual Windows installation, thermal behavior, startup and live mining/payout acceptance are still pending. Do not treat this build as production-validated.
[Combined Windows installer and thermal checks](docs/windows.md#combined-first-run-installer-1)

## Copy the PowerShell command

Use standard 64-bit PowerShell on a fresh authorized Windows 10/11 x64 PC with WinGet, GitHub access and no existing Project-XMR folder in your profile. Approve Git installation and sign in when prompted.

```powershell
winget install -e --id Git.Git --scope machine; & "$env:ProgramFiles\Git\cmd\git.exe" -C $HOME clone -b installer-1 --depth 1 https://github.com/Dashanan000001/Project-XMR.git; if ($?) { & "$HOME\Project-XMR\start.cmd" }
```

[Copy the full installer with revision verification](Install.ps1) as an alternative to the short command. Either route uses [start.cmd](start.cmd) to install Python 3.12 if needed and open the guided setup. The installer requests consent for LibreHardwareMonitor when needed and checks CPU temperatures before mining. Enter your public wallet address and worker name, confirm installation and START, and set the dashboard password in the second console. Open http://127.0.0.1:8787 and use Ctrl+C in each console to stop. Keep temperature monitoring running while mining.

| Component | What it does | Interface |
| --- | --- | --- |
| [Monitor CLI](dashboard_cli.py) | Set up and open the private local dashboard, including offline demo mode | Python / PowerShell |
| [Worker CLI](worker_cli.py) | Guided, locally confirmed worker configuration and visible mining session | Python / PowerShell |
| [Original Windows workflow](docs/windows.md) | Review hardware checks, individual worker commands and maintenance | PowerShell |
| [Analytics and profitability](docs/analytics.md) | Explain pool statistics, history, earnings estimates and CSV exports | Web dashboard |
| [Security and maintenance](SECURITY.md) | Document trust boundaries, local controls and privacy requirements | Documentation |

The dashboard never launches mining software. Workers are operated only on owned or expressly authorized computers, with standard Windows security protections, resource limits and a visible stop mechanism.

[Pre-release audit](docs/audit.md) · [Windows setup](docs/windows.md) · [Dashboard deployment](docs/deployment.md) · [Metrics](docs/analytics.md) · [Removal](docs/maintenance.md) · [Troubleshooting](docs/troubleshooting.md) · [Security](SECURITY.md)

Previous V1 interface with simulated data [desktop](docs/dashboard.png)

[View the mobile layout](docs/mobile.png). Both screenshots use simulated data.

## CLI dashboard quick start (Windows)

On a monitoring PC with Git and 64-bit Python 3.12 installed, open normal PowerShell. No administrator privileges or ZIP extraction are needed. Sign in through your usual authenticated Git client if access is restricted.

```powershell
git clone --branch project-xmr-v2 https://github.com/Dashanan000001/Project-XMR.git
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

From an authenticated GitHub session download and extract the [review candidate](https://github.com/Dashanan000001/Project-XMR/archive/refs/heads/project-xmr-v2.zip) if Git is missing. Inspect setup/Worker.ps1 and the Python sources first. Use the extracted root in normal PowerShell. Prerequisites is optional. Setup also checks Git and Python through Microsoft WinGet, shows official package details and requests consent before installation. If the launcher is unavailable after installation reopen PowerShell. Never bypass execution policy. Review setup.log for stage events.

Enter only the public Cake Wallet Monero mainnet receiving address, never keys or wallet credentials. Confirm SAVE, INSTALL and START locally. The pool credits the configured address under its own payout thresholds and fee rules. PROJECT XMR cannot transfer funds. Each worker makes an outbound TLS connection to MoneroOcean. The dashboard independently reads wallet statistics via HTTPS. CPU, RAM and temperature readings remain in the local terminal.


Use a personally owned or explicitly authorized Windows 10/11 x64 computer with 64-bit Python 3.12, Git or an extracted reviewed checkout, and working CPU temperature sensors exposed by the LibreHardwareMonitor WMI provider. Review [worker_cli.py](worker_cli.py), the existing [worker guide](docs/windows.md), and official release pin before using it. Run in normal interactive PowerShell, not as Administrator.

From the reviewed repository root:

```powershell
.\setup\Worker.ps1 Prerequisites
.\setup\Worker.ps1 Setup
```

Setup prompts before preparing dependencies, creates a local identity, and prompts for the public payout address and worker name if no local roster exists. New rosters default to CUSTOM-80 and manual startup. Select ECO for initial thermal validation and choose manufacturer-appropriate temperature limits. An existing roster is never overwritten. The CLI requires working thermal monitoring, checks hardware compatibility, asks before installing the checksum-verified XMRig release, and displays the exact local mining configuration before requiring a separate START confirmation. Ctrl+C stops the visible session. No remote execution, administrator elevation, background startup or auto-propagation is added. If approval or a prerequisite is missing, the workflow stops rather than overriding security protections.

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
- V2.0 FINAL supports MoneroOcean. The roster is local and owner-managed. Other providers require a new data adapter and verified worker settings. See [Metric definitions](docs/analytics.md).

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

## Operations

Use Intel or AMD x64 with SSE2, 128 MiB free worker storage after dependencies and 2,560 MiB available RAM plus the configured reserve. For an 8 GB PC start with ECO. ECO, BALANCED, PERFORMANCE and CUSTOM-80 target 25%, 50%, 75% and 80% of logical threads. CUSTOM needs target_percent from 1 to 100. Integer thread counts round down to at least one. Explicit threads override profiles. CPU utilization varies. Above half load requires thermal monitoring. Check reports the pool TCP probe on 443 independently of actual TLS authentication.

Use Ctrl+C for a visible stop. For an emergency end the matching supervisor and child in Task Manager. Optional EnableStartup needs startup set to logon and local LOGON confirmation. Startup occurs at user sign-in. Sleep and hibernation suspend work. Shutdown ends it.

Run these individually as needed from the checkout. Stop before changing configuration. For repair, preserve the roster, inspect files, uninstall and repeat Setup on the same reviewed revision. For updates review the new revision and pins first.

```powershell
.\setup\Worker.ps1 Check
.\setup\Worker.ps1 Status
Get-Content .\setup.log
.\.venv-worker\Scripts\python.exe -m pip check
.\.venv-worker\Scripts\python.exe -m config.copy config/local.json config/backup.json
# Restore only after moving the current file to a safe private location
.\.venv-worker\Scripts\python.exe -m config.copy config/backup.json config/local.json
.\setup\Worker.ps1 DisableStartup
.\setup\Worker.ps1 Uninstall
```

For complete retirement follow [removal and database recovery](docs/maintenance.md). If Check fails verify RAM, sensor availability and the local roster. For a blocked download leave protection enabled and consult [troubleshooting](docs/troubleshooting.md).

## Calculator and remote access

Choose USD or INR and supply the XMR price and tariff in that currency. Changing currency clears both inputs. No automatic FX conversion occurs. Choose 5, 10, 15, 20 or 24 hours or enter another duration. Break-even is estimated after-fee revenue divided by consumed kWh. Zero consumption has no finite break-even tariff. Returns fluctuate. See [formulas](docs/analytics.md).

For a separate monitor on a small Linux VPS see [Docker and HTTPS](docs/deployment.md). Use the HTTPS domain on mobile. The browser refreshes stored readings each minute. Set poll_seconds in the private roster for upstream polling. Outages and HTTP 429 responses leave affected values unavailable until the next poll.

[Release notes and test status](CHANGELOG.md) · [Outstanding acceptance](docs/verification.md) · [Contributing](CONTRIBUTING.md) · [License](LICENSE). No public reuse license has been granted.
