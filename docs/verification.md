# V2.0 FINAL verification and release gates

See the [pre-release audit](audit.md) for scope, results and limitations. The development branch stays separate from main pending owner review of the acceptance evidence.

## Reproduce the automated checks

Use a fresh virtual environment from the repository root. GitHub Actions uses CPython 3.12.14 on Ubuntu 24.04. Core tests need no browser.

```sh
python -m pip install --only-binary=:all: --require-hashes -r tests/requirements.txt
python -m pip check
python -m pytest -q --disable-socket --allow-unix-socket
```

To include the browser test, install the optional Python lock. Use Chrome or Chromium on PATH, or install Playwright's Chromium locally with `python -m playwright install chromium`. CI uses Chrome already present on the hosted runner. No browser runs on a production monitor.

```sh
python -m pip install --only-binary=:all: --require-hashes -r tests/browser-requirements.txt
python -m pip check
python -m pytest -q --disable-socket --allow-unix-socket --allow-hosts=127.0.0.1 tests/test_*.py tests/browser_smoke.py
```

The final command uses POSIX shell glob expansion. In PowerShell run the core command followed by `python -m pytest -q --disable-socket --allow-unix-socket --allow-hosts=127.0.0.1 tests/browser_smoke.py`. The browser test creates a temporary demo database, generates a throwaway password, starts a loopback server and shuts it down. It exercises authentication, 320–1,440 pixel viewports, worker comparisons, availability filtering, labeled CSV download, zero-cost calculations and logout.

### Dependency policy

The shared config, server, Windows worker, core tests and browser tests have separate, composable wheel locks. Install with pip from the relevant requirements file. They enforce exact versions, hashes and binary distributions. Never remove hashes to resolve an installation problem. Python 3.11 is the code minimum. Wheel availability depends on platform and interpreter. The CI runner image and its browser can still change.

For an upgrade use a clean environment, review package release notes and advisories and update the relevant direct requirements and their transitive closure together. Resolve candidate pins for Linux and Windows. During this audit the resolver was uv 0.13.9 with `uv pip compile --universal --python-version 3.11 --only-binary=:all: --generate-hashes` on candidate inputs. Keep shared packages in config/requirements.txt, Windows-only markers in setup/requirements.txt and optional tooling in tests. Review the resulting distribution hashes. Recheck each supported platform, rerun the commands above and review the diff before accepting new pins.

### CI boundaries

The additional Windows job parses PowerShell and runs worker and V2 tests with sockets disabled and synthetic files. The Linux job uses network isolation. The [workflow](../.github/workflows/simulated-tests.yml) runs on pushes and pull requests targeting project-xmr-v2. It has read-only repository access, uses pinned actions and disables persisted checkout credentials. Only checkout, interpreter provisioning and verified Python dependency installation require external access. It parses PowerShell syntax without invoking the worker. Tests run as the original unprivileged runner inside a Linux network namespace with only loopback enabled. Failure to set up isolation fails the job. Test code uses HTTP mocks and fake non-executable archives. The worker rejects CI at its CLI, downloader and process launcher. The monitor rejects live CI polling unless supplied an HTTP mock transport. Never add real wallet data, mining downloads or worker execution to CI.

## Outstanding acceptance checklist

Every item below is **pending**. Perform worker checks only on personally owned or explicitly authorized dedicated Windows hardware. Keep normal protections enabled. Record the commit, Windows build, PowerShell and Python versions, CPU model, profile, expected and observed outcome, operator and date. Redact addresses, host identifiers and credentials. Mark partial platform coverage explicitly. Stop if protections block a step.

| Area | Evidence needed before review |
| --- | --- |
| Platform and privileges | Exercise Windows 10 and 11 x64 using standard accounts, Windows PowerShell 5.1 and any additional shell intended for deployment. Include Intel and AMD systems and the target i5-6300U laptop with 8 GB RAM where available. Confirm normal signing, antivirus, ACL and execution policies remain in force. |
| Preparation and identity | Run Prepare twice, verify dependencies, check stable Identify results, test a wrong roster and duplicate names and verify two authorized PCs receive distinct names through the pool. Check a path containing spaces. |
| Hardware and resource limits | Compare WMI core counts, architecture, RAM and instruction flags to the OS. Start at ECO, then verify supported profiles and explicit thread caps. Record sustained wall power, temperatures and speed. Check memory reserve pause and restart using safe configured limits. |
| Installation and integrity | Independently verify the upstream signed checksum, inspect the pinned release, extracted executable and visible configuration. Test duplicate installation, blocked or missing executable and interrupted installation recovery without weakening protections. |
| Thermal response | Validate the local WMI provider against firmware or trusted readings. With conservative safe thresholds verify pause, resume hysteresis, sensor loss, delayed response and safe process termination. Never induce overheating. Host firmware protections must remain enabled. |
| Schedule and lifecycle | Check normal and overnight boundaries, local time changes, sleep, resume, power loss and reboot. Confirm a single visible session, concurrent-run lock, Ctrl+C, Task Manager, Job Object cleanup after supervisor failure and no automatic relaunch after an independent miner exit. |
| Sign-in and removal | Check manual mode creates no startup entry. Inspect the optional visible shortcut, test the next sign-in, disable it, sign in again and check removal. Verify Uninstall, retained owner files, unrelated files, missing managed files and a clean reinstall. |
| Pool and connectivity | On authorized hardware only, verify real TLS pool login, accepted and rejected shares when reported, worker labels, hashrate, disconnect and reconnect, stale versus unavailable status and activity across separate internet connections. |
| Remote dashboard | Verify the real domain, TLS chain, forwarded headers, direct upstream rejection, cookie properties, logout, expiry and access from a phone. Check cloud host permissions, persistence and backup restore with the intended service account. |
| Accounting | Compare real pool balance, maturity, fees, transaction hashes, exact payout amounts and receipts in the owner’s wallet. Check measured electricity costs and compare CSV totals with the source. Review any incomplete or conflicting history. |

Complete the checklist or explicitly record unresolved exceptions for the owner's review. Passing simulated tests alone does not approve release.
