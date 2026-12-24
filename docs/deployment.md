# Dashboard deployment

Use one dedicated, low-privilege monitor process. It needs no worker binaries, Windows services or inbound connections from miners. Each worker makes its own outbound Stratum TLS connection. The monitor uses HTTPS for MoneroOcean and CoinGecko. A phone connects only to the dashboard. Confirm the host permits pool analytics and store the database on persistent local disk.

## Environment

On Windows use the [PowerShell quick start](../README.md). On a Linux monitor use these commands from the checkout with Python 3.11 or newer.

```sh
umask 077
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m backend.password
test -e .env || cp .env.example .env
chmod 600 .env
```

Edit .env locally and replace the empty XMR_PASSWORD_HASH with the full generated verifier. Keep the original password in your password manager. The server refuses an absent or malformed verifier. Existing process environment variables take precedence over the env file.

| Variable | Use |
| --- | --- |
| XMR_PASSWORD_HASH | Salted scrypt verifier. Regenerate and restart to rotate access. |
| XMR_CONFIG | Path to a valid private JSON roster. Defaults to config/local.json. |
| XMR_DATABASE | Live SQLite path. Defaults to database/monitor.sqlite3. Use one database per wallet. |
| XMR_DEMO | 1 for offline simulated data with no pool requests. 0 for real read-only statistics. |
| XMR_DEMO_DATABASE | Optional separate database path. Defaults to database/demo.sqlite3. |
| XMR_LOCAL_HTTP | 1 permits local access only. 0 requires HTTPS and secure cookies. |

### Private localhost

Set XMR_LOCAL_HTTP=1. Choose the demo or configure a roster as described in [Windows setup](windows.md). In real mode the wallet and worker IDs must be valid even before the first share.

```sh
.venv/bin/python -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8787 --env-file .env --no-proxy-headers
```

Open [http://127.0.0.1:8787](http://127.0.0.1:8787) on that computer. The local mode checks both the client IP and the host name. Use a dedicated, trusted Windows account. Other local processes can reach a loopback listener. Never publish local mode through a tunnel or proxy.

### Remote HTTPS access

1. Choose a provider that permits this use, point a domain at it and deploy the source. Only backend, config, dashboard, database/schema.sql and requirements.txt are required. Keep writable data and secrets outside the web root.
2. Set XMR_LOCAL_HTTP=0 and XMR_DEMO=0, install the private roster and set the verifier. Restrict file permissions to the service account. Start one instance from the repository root, for example under a process manager with this working directory and command.

```sh
.venv/bin/python -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8787 --env-file .env --workers 1 --proxy-headers --forwarded-allow-ips=127.0.0.1
```

3. Terminate TLS at a trusted reverse proxy on the same host. An example Caddyfile follows. Replace the example domain with your own. Use standard certificate issuance or an equivalent managed TLS proxy.

```caddyfile
monitor.example.com {
    request_body {
        max_size 4KB
    }
    reverse_proxy 127.0.0.1:8787
}
```

4. Keep 8787 private. Permit external traffic only on the proxy's required ports. Ensure the proxy overrides forwarded headers, reports the original HTTPS scheme, sets a small request size limit and rate-limits login attempts. Prefer a private network or access policy for the dashboard. Never expose a worker endpoint.
5. Open your HTTPS domain from a phone, verify TLS, sign in and compare the last poll and worker names with the pool. Test sign-out. Owners accessing the dashboard from different networks use the same URL.

Sessions live in memory for up to eight hours and are invalidated on logout or restart. The app permits eight sign-in attempts per minute across the single-owner dashboard and stores up to 16 sessions. A successful repeat login invalidates that browser’s previous token. Logout revokes the server-side token. Only the fixed HTTPS origin should reach the proxy. The application rejects mismatched POST origins and sends HSTS for one year on HTTPS responses. Use a dedicated hostname with reliable certificate renewal. Multiple ASGI workers would duplicate polling and break session consistency. Keep one replica. Polling continues when browsers close.

### Deployment checks

- Keep the upstream on 127.0.0.1. Forward the public Host header unchanged and set X-Forwarded-Proto at the proxy. Do not trust arbitrary forwarding peers or allow the public to connect directly to Uvicorn. The single configured proxy and application must agree on the HTTPS origin.
- Check an unauthenticated request to /api/summary returns 401. Check a direct plain HTTP upstream request without forwarding headers returns 403 in remote mode. Confirm TLS certificate validity, HSTS, no-store, Secure and HttpOnly cookie attributes and logout invalidation through the deployed proxy.
- The app's limit of eight attempts per minute is global. Protect it with an edge allowlist or per-client limits to reduce lockouts. The example Caddyfile enforces a request body limit. Additional edge rate limiting depends on the provider.
- Use distinct filenames for XMR_DATABASE and XMR_DEMO_DATABASE. Each file is bound to a wallet or to simulation. Malformed mode flags fail startup. Values must be 0 or 1.

## Resource limits and retention

Use the default five-minute poll interval on the 8 GB development machine. Each poll makes five concurrent requests, plus at most one older payout page during backfill. HTTP read timeouts and a total request deadline bound waiting. Data is written transactionally using SQLite WAL. Observations older than 31 days are pruned. Payment records remain until the database is retired. The 24-hour, 7-day and 30-day chart queries return at most 337 buckets. Fleet availability counts are precomputed at ingestion. CSV responses stream in chunks. Avoid network file shares for SQLite. Back up as described in [maintenance](maintenance.md).

## Monitoring container on Linux

A small paid DigitalOcean Droplet with persistent storage is one option subject to current provider approval for read-only pool analytics. Compute, backup and bandwidth charges apply. Never deploy the worker there. Use a dedicated Linux host with Caddy as above. Build from reviewed source. Create a private .env.cloud with only XMR_PASSWORD_HASH, XMR_LOCAL_HTTP=0 and XMR_DEMO=0. Place the private roster at private/local.json and create a data directory. Grant UID 10001 read access to the roster and write access to data. Protect both with restrictive permissions.

```sh
docker build -t project-xmr:2 .
docker run --name xmr-monitor --network host --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,nosuid,size=32m --env-file .env.cloud -v "$PWD/private:/private:ro" -v "$PWD/data:/data:rw" project-xmr:2
```

Host networking lets Caddy reach the loopback-only listener. This shares the host network namespace and requires a trusted single-purpose host. No host ports are published. The image excludes the worker and personal files. Back up data/live.sqlite3. The optional build secret build_ca can supply an approved trusted CA bundle to pip behind a corporate proxy.
