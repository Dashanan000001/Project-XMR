# Maintenance and removal

## Pause and change a worker

Use Ctrl+C in the visible console. In an emergency stop the worker's python.exe supervisor and xmrig.exe in Windows Task Manager. Match the executable path and command line before ending a process. A Windows Job Object ties the miner to the supervisor. An independent miner exit ends supervision. Use DisableStartup to prevent launch at the next sign-in.

Back up the private config/local.json. Edit it on the owner-controlled master copy, distribute the revised roster locally, run Check, then Run. A dashboard restart loads roster changes. If the name or device ID changes, uninstall the old managed worker before reinstalling. A new worker name starts a separate series. Avoid reusing retired names. To change the wallet, verify the address independently and select a new XMR_DATABASE path.

## Upgrade XMRig

Check the [official releases](https://github.com/xmrig/xmrig/releases). Review release notes, verify the signed checksum manifest against an independently trusted upstream signing key and compare the Windows x64 archive checksum to the release metadata. Review and change VERSION, URL if necessary and SHA256 together in miner/install.py. Keep the previous source revision for rollback. Never replace the checksum with a value from a failed download.

Stop Run, uninstall the existing worker, update the checkout after reviewing the diff, then repeat Prepare, Check and Install. Inspect the new generated configuration and run in the foreground. Re-enable startup only if desired. If antivirus prevents installation, leave it active and follow the [troubleshooting guide](troubleshooting.md).

## Uninstall a worker

Stop the visible session under the same Windows account and use the same checkout.

```powershell
.\setup\Worker.ps1 Uninstall
.\setup\Worker.ps1 Status
```

Uninstall removes the matching current-user Startup shortcut and the managed xmrig.exe, hardware.json, config.json and install.json under %LOCALAPPDATA%\Project-XMR\worker. Missing or unrecognized manifests, links, redirected directories and extra files are treated conservatively. Review unexpected content before retrying. Check `shell:startup` and Task Manager. If the checkout moved, manually inspect and remove only the shortcut whose target, arguments and working directory match this installation.

For complete retirement remove the PC from the private roster and restart the monitor. Inspect and remove the retained device.id and operation.lock in %LOCALAPPDATA%\Project-XMR, the .venv-worker folder, private roster copy and checkout if no longer needed. Retaining device.id allows reinstallation under the same identity. Keep any other users' or dashboard files intact. No driver, service or security exception needs removal.

## Monitor backup and retirement

Stop the monitor before copying its SQLite database and any associated -wal and -shm files together, or use SQLite's online backup interface. This example creates a new offline-readable backup of the default live path from the repository root. Choose a fresh destination for each backup.

```sh
.venv/bin/python -c "import sqlite3; s=sqlite3.connect('file:database/monitor.sqlite3?mode=ro',uri=True); d=sqlite3.connect('database/backup.sqlite3'); s.backup(d); print(d.execute('PRAGMA integrity_check').fetchone()); d.close(); s.close()"
```

Expect an ok result. On Windows substitute .venv\Scripts\python.exe. Keep the backup, private roster and secret file protected. Test restores with the server stopped and a fresh database path, using the original wallet. To retire the monitor stop its process and reverse proxy route, remove deployment credentials and retire the data, CSV files and backups according to your retention needs. Removing the monitor leaves independently running workers untouched.
