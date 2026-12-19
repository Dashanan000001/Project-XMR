# V1.0 verification

## Repeatable checks

Run the following from the repository root with the dashboard virtual environment active. The only test environment dependencies are in tests/requirements.txt. The optional browser test additionally uses Playwright and Chromium.

```sh
python -m pip install -r tests/requirements.txt
python -m pip check
python -m pytest -q
```

To exercise the dashboard end to end, use an installed Chromium on PATH or install Playwright's browser with the second command below. No browser is needed on a production monitor.

```sh
python -m pip install "playwright>=1.50,<2"
python -m playwright install chromium
python -m pytest tests/browser_smoke.py -q
```

The browser test starts a disposable loopback server with a randomly generated password and the offline demo. It checks sign-in, responsive widths, worker comparison, availability filtering, export, zero-cost calculations and sign-out. It shuts down the server when finished.

## Linux development results

- Python 3.12 and pytest exercised 55 core cases with synthetic addresses, simulated workers, HTTP mocks, fake archive bytes, in-memory process substitutes and temporary SQLite databases. No wallet was used to query a live mining account.
- Headless Chromium exercised the UI at desktop and mobile widths from 320 to 1,440 pixels. The screenshots in this directory are simulations.
- SQLite reported integrity_check ok. On an eight-worker simulation with about 69,000 readings, the median of five 30-day fleet queries was about 18 ms after storing availability counts per poll. The same local check previously measured about 126 ms. These timings are specific to the development host.
- PowerShell 7 on Linux parsed Worker.ps1 and verified refusal on a non-Windows host. The public release archive digest in the GitHub metadata matched the published checksum file. The live public pool ports, network statistics, pool configuration and price endpoint were inspected. Pool-specific worker and payment tests used mocks based on the public provider code.
- No miner was downloaded or run in cloud development. Windows installation, Windows PowerShell 5.1 execution, live sensors, actual startup behavior, remote TLS hosting, real worker statistics and payout reconciliation have not been verified on hardware.

## Pending acceptance on an authorized Windows computer

1. Review the exact revision, provider rules, wallet, release digest, cooling and local security controls. Use a standard account. Run Prepare twice and confirm Identify remains stable.
2. Run Check with an enrolled ECO worker. Compare its reported architecture, instruction flags, CPU, cores and available memory with Windows. Confirm a mismatched enrollment fails.
3. Run Install and inspect the manifest, executable digest and generated configuration. Confirm a second Install refuses to overwrite the existing directory.
4. Only on the dedicated worker, start Run. Confirm one visible process, expected thread count and TLS pool login. Compare the exact name, outbound TLS connection, hashrate and shares with the pool. Verify Ctrl+C and Task Manager stop the session.
5. Test a short local schedule and a controlled network disconnect. Confirm reconnection and distinguish unavailable pool requests from old shares. Check configured sensor loss and cooling behavior without deliberately overheating hardware.
6. Verify manual startup leaves the Startup folder unchanged. Opt into logon startup, inspect the shortcut and verify visible launch after signing in. Disable it, sign in again and verify absence.
7. Inspect the remote dashboard through the intended HTTPS proxy, verify authentication on a phone and compare real pool totals and any payout IDs with the receiving wallet.
8. Run Uninstall and verify the managed directory and shortcut are gone, unrelated files remain intact and normal Windows protections are unchanged.
