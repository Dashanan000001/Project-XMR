# Security policy

Use PROJECT XMR only on personally owned or explicitly authorized computers. Follow local laws, electricity agreements, pool rules and provider terms. Never run miners in development clouds, CI, GitHub Actions or on the dashboard host.

## Trust boundaries

- The Windows operator prepares, installs and starts locally. The program uses a visible console and optional visible per-user logon shortcut. It never alters antivirus, firewall policy, execution policy, registry autoruns, UAC or Windows services.
- XMRig is downloaded only on Install. A pinned SHA-256 authenticates the expected release bytes against the reviewed source pin. The local executable digest detects later changes. The installer does not independently verify the upstream signing key. Protect the checkout, virtual environment and local manifest from other users with Windows ACLs. An attacker able to replace local code can also replace its checks.
- The public receiving address and worker name go to the pool. The monitoring API never accepts mining commands. Random local enrollment IDs prevent accidental reuse within a consistent roster. They cannot authenticate an external miner or prevent spoofing at the pool. The roster, generated configuration, logs, CSV and payment history are privacy-sensitive.
- Never provide wallet secrets. Keep .env, machine files and databases outside version control. Protect backups and restrict server logs. Avoid verbose HTTP client logging because a pool URL contains the public address.
- Dashboard authentication uses a salted scrypt verifier and random server-side sessions. The default requires HTTPS. Remote cookies are Secure, HttpOnly and SameSite Strict. All POST requests require a custom header, with no cross-origin permissions. Login throttling is global. Limit access at the network edge to reduce denial-of-service risk.
- Rotate passwords with the [deployment instructions](docs/deployment.md) and restart the monitor to invalidate sessions. Review [maintenance and removal](docs/maintenance.md) after unexpected configuration or binary changes.

## Reporting

Privately contact the repository owner, MR. DASHANAN, through an established trusted channel. Include the affected commit, platform, impact and minimal reproduction with synthetic data. Omit wallets, real worker names, credentials, local database contents and live payment identifiers.
