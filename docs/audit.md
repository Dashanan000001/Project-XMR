# PROJECT XMR V1.0 pre-release audit

**Decision — hold release for owner review.** The development branch is project-xmr-v1. This review started at 0855209. The last runtime and test changes in this pass are at 0550e09. The [acceptance checklist](verification.md#outstanding-acceptance-checklist) tracks the remaining hardware, network and deployment evidence. No merge to main is part of this audit.

## Evidence

| Check | Observed result |
| --- | --- |
| Baseline on the original checkout | 56 passed in 69.01 s |
| Clean CPython 3.12.14 environment installed from the pinned, hash-enforced browser and test lock | pip check found no broken requirements |
| Dependency metadata | All 30 locked releases checked against public PyPI version metadata. No yanked releases or non-withdrawn advisories reported at review time. This is a point-in-time metadata check, not a guarantee of safety. |
| Windows dependency availability | All eight CPython 3.12 x64 worker and shared wheels resolved and passed hash verification. No Windows execution was attempted. |
| Workflow validation | actionlint 1.7.12 passed. The [initial hosted run](https://github.com/Dashanan000001/Project-XMR/actions/runs/50590622478) verified the isolated job with 59 passing tests in 17.88 s before the later audit fixes. See [Actions](https://github.com/Dashanan000001/Project-XMR/actions/workflows/simulated-tests.yml) for the result at each pushed commit. |
| Final local simulated suite | **95 passed, 0 failed, 0 skipped in 82.50 s**. This includes 49 worker, 38 monitoring and accounting, 7 API and authentication tests, and one Chromium browser test. |
| Other local checks | Ruff checks and format verification passed on 22 Python files. Both JavaScript files passed Node syntax checks. PowerShell 7.7.1 parsed Worker.ps1 and the unsupported OS guard rejected execution on Linux. |

The local host denied network namespace creation. Local tests ran with the same CI flags, a Python socket allowlist for loopback and Unix sockets, in-process provider mocks and an isolated demo database. Hosted Actions exercised the network namespace. A local Chromium run timed out at the original 10-second navigation limit. The browser test now waits for DOM readiness and the dashboard controls with a 30-second per-action timeout. The individual rerun and the complete local suite passed. No miner was downloaded or executed, no live wallet was queried and no hosted dashboard was deployed.

## Findings and corrections

| Area | Finding | Correction and evidence |
| --- | --- | --- |
| Dependency and CI controls | Version ranges allowed drift. A direct call to the downloader or process launcher did not enforce the CLI guard. | Direct and transitive dependencies have exact pins and hashes, including Windows and browser dependencies. CI runs simulated tests offline after installation. Tests verify cloud and CI refusal at the side-effect boundaries. |
| Login and session handling | A repeat login left the previous token valid. The expensive password check held the session lock. | Rotate the client's prior token after successful login. Serialize scrypt separately from session access. Tests cover rejection, throttling, token replay, eight-hour expiry, session limits and restart. |
| HTTPS | A secure deployment depends on the original origin and trustworthy proxy headers. | Reject mismatched browser POST origins, send HSTS over HTTPS and retain Secure, HttpOnly and SameSite Strict cookies. Tests cover trusted and untrusted forwarding peers, plain HTTP rejection, local mode and request limits. Real certificate and proxy checks remain open. |
| Simulation | Demo CSVs looked like live exports. A mistyped demo flag selected the live path. A database could be replaced after startup. | Validate flags, reject shared paths, check wallet or simulation binding on every connection and label the UI, response header, CSV filename and source column. The browser test reads back the simulated export. |
| Payouts and malformed input | Duplicate hashes with changed values were silently ignored. Saved receipts were not compared with the pool total. | Preserve the first receipt, warn on conflicts and compare exact integers when counts match. Label incomplete and unavailable records separately. Reject oversized pages, imprecise atomic floats and malformed payloads. Test outages, partial failures, recovery, pagination and deduplication. |
| Calculator | A second implementation was needed to check scaling, fees and zero cost. | Decimal reference cases agree across all five periods. A zero rate gives zero cost, including unknown wattage. Unknown cost leaves net profit unset. No formula change was needed. |
| Backups | The example could overwrite an existing snapshot and did not check references. | Use an exclusive destination, online SQLite backup, integrity and foreign-key checks. Restore tests preserve exact payouts and committed WAL data while subsequent writes stay outside the snapshot. |
| Worker protection | A stalled WMI query could indefinitely delay safety checks. Configuration could change during a pause. A product label alone was enough to identify a managed folder. | Bound WMI waits to five seconds, stop on timeout, pause for missing or invalid readings, and check the generated configuration and executable at every resume. Reject non-HTTPS redirects, unexpected files, weak manifests and redirected installation folders. Preserve normal shutdown and removal. |

## Remaining risk

- No Windows installation or real monitoring acceptance has been completed. Windows process, COM, sensor and startup tests use substitutes. A plausible but stale sensor reading can evade software detection. Keep cooling and firmware protections active.
- A pinned digest depends on a trustworthy source revision. Anyone able to replace local code and the manifest can also replace the checks. Verify the signed release separately. The pool can receive a spoofed identifier from an unrelated miner.
- Auth is single-owner and single-process. Global throttling can temporarily lock out the owner. Restrict proxy access and protect local configuration, backup files and cookies.
- Reconciliation depends on complete pool records. An API report does not establish on-chain confirmation. Pool accounts, provider availability, wall power, difficulty and fees still require independent verification.
- Network isolation covers the Actions test step. Repository changes to the workflow and dependency locks remain review-sensitive. The hosted browser and runner image receive external updates.

Follow the [verification guide](verification.md) to reproduce the tests and record acceptance evidence.
