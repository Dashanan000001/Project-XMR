# Windows worker setup

Use a standard user on a personally owned or explicitly authorized Windows 10/11 x64 PC. Keep Windows and antivirus current. Use a supported Windows release or applicable extended security updates. Use a user-writable, private, stable checkout such as `$HOME\Project-XMR`. A logon shortcut depends on that exact location.

## 1. Prepare and enroll

Install 64-bit Python 3.11+ with its Windows py launcher. Open PowerShell 5.1+ in the checkout. Review [Worker.ps1](../setup/Worker.ps1), [installation code](../miner/install.py) and [operating policy](../miner/control.py). Follow the normal script signing and execution policy on your PC.

```powershell
.\setup\Worker.ps1 Prepare
.\setup\Worker.ps1 Identify
if (-not (Test-Path config\local.json)) {
    Copy-Item config.example.json config\local.json
}
notepad config\local.json
```

Prepare installs Python dependencies under .venv-worker. Identify generates a random local 32-character lowercase hexadecimal ID and reuses it. Keep a single master roster. Add one entry per PC, using its ID, and copy the roster to the dashboard and each worker through a trusted local process. The CLI selects its own entry by ID. No hardware serial, hostname or Windows account is needed. Never copy the device.id file or clone an enrolled Windows profile.

Use the following fields in [the template](../config.example.json).

| Field | Meaning |
| --- | --- |
| wallet | Public 95-character mainnet standard address or subaddress. Verify the address and payout support with the pool. Integrated addresses, payment IDs and wallet secrets are unsupported. |
| pool.host, pool.port | Use gulf.moneroocean.stream and 443. Other supported TLS ports are listed in [settings.py](../config/settings.py). Verify current availability at the [pool ports endpoint](https://api.moneroocean.stream/pool/ports). |
| workers[].name | 1–32 ASCII letters, digits and hyphens, starting with a letter or digit. Names are unique ignoring case. The pool receives the exact name as the identifier and worker password. Avoid personal details. |
| workers[].device_id | Paste the ID from Identify. Every name and ID must occur once. Keep names stable across history. |
| profile, threads | Choose a profile or set an explicit positive integer thread count up to the logical processor count. A null count uses the profile. |
| reserve_ram_mb | Keep this many MiB available. Launch needs an additional 2,560 MiB for RandomX. Default reserve is 1,536 MiB. |
| schedule | Use null for continuous operation or the local-time object below. The start is inclusive and the end exclusive. Overnight windows cross midnight. |
| startup | Use manual by default. Logon also requires the EnableStartup command. |
| temperature_c | Null disables software sensing. An object requires the local LibreHardwareMonitor WMI provider and at least one CPU temperature sensor. |
| watts | Measured whole-machine consumption per worker in watts. Use null while unknown. |
| electricity_usd_kwh | Price per kilowatt-hour. Null means unknown. Zero is valid. |
| pool_fee_percent | Percentage applied to estimates. Check the pool terms and change the example rate if appropriate. |
| poll_seconds, offline_minutes | Dashboard poll interval from 60 to 900 seconds and inactivity threshold from 5 to 1,440 minutes, covering at least two polls. |

Optional per-worker settings for an overnight schedule and thermal hysteresis follow. Merge them into the chosen worker entry.

```json
{
  "schedule": { "start": "22:00", "end": "06:00" },
  "temperature_c": { "stop": 82, "resume": 72 }
}
```

The thresholds illustrate the format. Select appropriate values from the hardware manufacturer's guidance. Leave at least 5 °C between stop and resume. When configured, the worker checks the hottest CPU sensor about every 10 seconds, pauses on a missing signal or excessive temperature, and waits for the resume threshold. A missing provider at preflight blocks launch. A stalled WMI query times out after five seconds and ends the supervisor and its child. Check the provider and restart manually. The software cannot detect every stale but plausible sensor reading. Sensor support varies. Keep firmware cooling and safety systems enabled.

## 2. Check, install and inspect

```powershell
.\setup\Worker.ps1 Check
.\setup\Worker.ps1 Install
.\setup\Worker.ps1 Status
Get-Content "$env:LOCALAPPDATA\Project-XMR\worker\hardware.json"
Get-Content "$env:LOCALAPPDATA\Project-XMR\worker\config.json"
Get-Content "$env:LOCALAPPDATA\Project-XMR\worker\install.json"
```

Check reports CPU model, core and thread counts, instruction flags, available RAM, OS and architecture. Intel and AMD x64 processors need SSE2. Hardware AES is recommended. A lack of memory or incompatible thread count blocks startup.

Install verifies the official [XMRig 6.27.0 Windows x64 archive](https://github.com/xmrig/xmrig/releases/tag/v6.27.0) against the SHA-256 pinned in source and published in [SHA256SUMS](https://github.com/xmrig/xmrig/releases/download/v6.27.0/SHA256SUMS). Only xmrig.exe is extracted. The archive, batch files, bundled configuration and drivers are excluded. The installer records the executable hash, rejects duplicate folders and starts no process. Review the pool, address, thread list and limits. The generated config is refreshed from config/local.json on every Run or logon.

| Profile | Target share of logical threads | i5-6300U with 4 threads |
| --- | ---: | ---: |
| ECO | 25% | 1 |
| BALANCED | 50% | 2 |
| PERFORMANCE | 75% | 3 |
| CUSTOM-80 | 80% | 3 |
| CUSTOM | target_percent | varies |
| MAXIMUM (legacy) | 100% | 4 |

The calculation rounds down with a minimum of one thread. Thread allocation cannot guarantee CPU utilization or hashrate. Cache size, background work, sustained temperatures, cooling and power limits matter. Start the Dell Latitude 7480 at ECO, measure sustained temperatures and wall power and compare BALANCED once stable. XMRig runs at low priority with GPU, HTTP API, MSR changes and huge pages disabled. Its standard 1% developer donation remains configured.

## 3. Run in the foreground

```powershell
.\setup\Worker.ps1 Run
```

This command performs real mining. Run it only on the enrolled PC. The visible XMRig console shows mining speed and share results. It reconnects after network interruptions with a 15-second retry pause. The supervisor stops mining outside the local schedule or on resource limits, and resumes when limits allow. An independent miner exit stops the supervisor. Each start or resume checks the executable and the generated configuration. Unexpected files or a changed configuration stop the session for review. Change settings in the private roster only with the supervisor stopped. Use Ctrl+C to stop both. Windows Task Manager remains available. A per-user lock prevents simultaneous runs and maintenance.

## 4. Optional sign-in startup

Stop Run. Set startup to `logon` in that worker's roster entry, then enable the shortcut.

```powershell
.\setup\Worker.ps1 EnableStartup
```

To opt out, run `.\setup\Worker.ps1 DisableStartup` and restore `manual`. EnableStartup creates **PROJECT XMR - Visible Worker.lnk** in the current user's Startup folder. Inspect it with `shell:startup` or Windows Startup Apps. It runs the normal console python.exe with `-m miner logon` in this checkout. It does not run before sign-in or while the PC is asleep or powered off. No service, automatic login, registry autorun or remote control is installed. See [maintenance](maintenance.md) before moving the checkout.

The guided setup requires a working sensor. In manual mode a target above 50% or an explicit count above half the logical threads requires configured thermal protection. The 443 TCP probe is diagnostic only. Hardware data remains local.

## Combined first run (installer-1)

From ordinary PowerShell on a fresh x64 Windows PC with WinGet and GitHub repository access, run the following. Use a new destination. Approve Git installation and sign in to GitHub as needed.

```powershell
winget install -e --id Git.Git --source winget; & "$env:ProgramFiles\Git\cmd\git.exe" clone -b installer-1 --depth 1 https://github.com/Dashanan000001/Project-XMR.git "$HOME\Project-XMR"; if ($?) { & "$HOME\Project-XMR\start.cmd" }
```

Run start.cmd directly on subsequent visits after closing both consoles. The launcher uses Python 3.12, prompts for ownership and a public receiving address and defaults new workers to ECO and 75/65 C. Review limits for your hardware. Existing settings remain in effect. If the CPU sensor is absent, SENSOR authorizes downloading SHA-256 pinned LibreHardwareMonitor 0.9.6 and requesting elevation for that monitor only. Keep it open. Three valid samples below the stop threshold are required. A blocked driver or absent WMI signal must be resolved without weakening Windows protections. Frozen readings may go undetected.

The live dashboard opens a separate console after installation verification. Set its password and visit http://127.0.0.1:8787. Confirm START separately to mine. Check each console for errors. Ctrl+C stops each independently. Exit LibreHardwareMonitor separately. If closed, a later setup may extract a fresh verified copy. Remove unused LHM-* folders under %LOCALAPPDATA%\Project-XMR\sensors after exiting the monitor. Worker uninstall leaves these and shared Git and Python installations intact. Physical installation, thermal performance and live payouts remain unverified.
