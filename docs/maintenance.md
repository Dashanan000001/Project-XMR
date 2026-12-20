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

Use the online backup command from the repository root. Supply the actual source path from XMR_DATABASE and a new destination on a protected volume. A running monitor can continue writing. The command opens the source read-only, includes committed WAL transactions, refuses existing destinations and checks SQLite integrity and foreign keys before reporting success.

```sh
.venv/bin/python -m backend.backup database/monitor.sqlite3 database/backup.sqlite3
```

On Windows use `.venv\Scripts\python.exe`. The backup uses a self-contained SQLite file. Keep it private, encrypted at rest and separate from demo snapshots. Store the private roster and password verifier separately. Take a backup before upgrades and on a schedule appropriate to the amount of history you can afford to lose. A CSV omits application state and cannot replace this backup.

### Restore drill

1. Stop the monitor before switching databases. Preserve the original database and its sidecars together. Avoid copying a live main file without its WAL.
2. Use the same backup command with the saved snapshot as source and a fresh restore path as destination. This checks the copy and avoids overwriting the backup or a working database. Reject damaged backups and recover an earlier verified copy.
3. Point XMR_DATABASE at the restore path with the original wallet and XMR_DEMO=0. Never reuse the demo path. Start one process. Check the last poll, recent worker history, payment count, latest transaction IDs and unpaid balance against the expected backup point. Account totals can change at the next poll.
4. If verification fails, stop the process and point back to the preserved original path. Keep the verified backup until recovery is complete.

### Retirement

Stop the process and reverse proxy route, remove deployment credentials and retire the data, CSV files and backups according to your retention needs. Removing the monitor leaves independently running workers untouched.
