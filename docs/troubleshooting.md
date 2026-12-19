# Troubleshooting

| Symptom | Checks and recovery |
| --- | --- |
| PowerShell blocks the script | Check the script origin and signature and follow your Windows execution policy. Use an approved signed copy if needed. Do not override security controls. |
| Missing py launcher, module or virtual environment | Install supported x64 Python with the Windows launcher. From the checkout root rerun Prepare. For the monitor use the interpreter from .venv and install requirements.txt. |
| Invalid wallet, device or pool | Use the public mainnet address from your wallet's receive screen. Check the checksum, host, numeric TLS port and exact ID printed by Identify. Remove placeholder values and duplicate names or IDs. Never enter a seed or private key. |
| Already installed or locked | Check Status, then inspect the visible running processes. Stop Run before changes. The operation.lock file can remain when the OS lock has been released. Avoid copying worker directories between computers. |
| Download failed or hash mismatch | Stop. Confirm the official release, proxy, TLS trust, checksum and system time. Use a reviewed release pin. Never run an unverified binary. |
| Antivirus alert | Leave protection enabled. Verify provenance and follow the vendor's review process. If blocked, keep the worker uninstalled. |
| Low memory or high temperature | Stop mining, close other workloads and verify cooling, free memory and sensor support. Use ECO. The configured CPU sensor requires a running local LibreHardwareMonitor WMI provider. Allow the resume temperature to be reached. |
| No launch at sign-in | Check logon in the enrolled entry, Startup Apps, shell:startup, current user and shortcut path. Run Check and then Run visibly to diagnose. Recreate the shortcut if the checkout moved. |
| No accepted shares | Check the visible XMRig output for pool rejection, TLS errors, network interruptions and RandomX speed. Confirm the pool supports the address, port and worker ID. Low hashrate can mean long gaps between shares. |
| Workers unavailable | Check the last poll, internet access from the monitor and the provider's availability. Confirm exact case of names, wallet and roster. Allow time for a first share and at least one complete poll. Distinguish an unavailable API from an actual stale share. |
| Some earnings fields are blank | Pool and price APIs fail independently. Check CoinGecko limits and quote freshness, network difficulty, measured watts and the electricity rate. Use zero only for a genuinely free cost scenario. |
| Login rejected or HTTPS required | Check password, clock, host and .env selection. Wait a minute after multiple failed attempts. For local use bind to loopback with XMR_LOCAL_HTTP=1 and no proxy headers. For remote use ensure the trusted proxy forwards HTTPS. Regenerate the hash and restart to reset the password. |
| History is empty or has gaps | Live history begins with collection. Confirm the database location, free space, service account permissions, clock and selected time range. Do not reuse a database for a different wallet. |
| Database busy or damaged | Stop extra server replicas. Preserve the database and sidecar files, check integrity and restore a verified backup to a fresh path. Do not discard payment records during troubleshooting. |
