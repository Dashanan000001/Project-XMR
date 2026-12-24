import asyncio
import json

import httpx
import pytest
from test_monitor import NAME, NOW, reply

from backend.app import create_app
from backend.password import encode

PASSWORD = "simulated-only-test-value"
HEADERS = {"X-Project-XMR": "1"}


@pytest.fixture
def app(tmp_path, raw, monkeypatch):
    config = tmp_path / "config.json"
    config.write_text(json.dumps(raw))
    monkeypatch.setenv("XMR_CONFIG", str(config))
    monkeypatch.setenv("XMR_DATABASE", str(tmp_path / "dashboard.sqlite"))
    monkeypatch.setenv("XMR_PASSWORD_HASH", encode(PASSWORD))
    monkeypatch.setenv("XMR_LOCAL_HTTP", "0")
    monkeypatch.setenv("XMR_DEMO", "0")
    return create_app(transport=httpx.MockTransport(reply), clock=lambda: NOW)


def test_missing_password_fails_closed(monkeypatch):
    monkeypatch.delenv("XMR_PASSWORD_HASH", raising=False)
    with pytest.raises(ValueError, match="PASSWORD_HASH"):
        create_app()


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_protection_and_throttle(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://testserver"
    ) as c:
        assert (await c.get("http://testserver/")).status_code == 403
        assert (await c.get("/")).status_code == 307
        for path in [
            "/api/summary",
            "/api/history",
            "/api/export/workers",
            "/assets/app.js",
        ]:
            assert (await c.get(path)).status_code == 401
        assert (
            await c.post("/api/login", json={"password": PASSWORD})
        ).status_code == 403
        for _ in range(8):
            response = await c.post(
                "/api/login", json={"password": "incorrect"}, headers=HEADERS
            )
            assert response.status_code == 401
        response = await c.post(
            "/api/login", json={"password": PASSWORD}, headers=HEADERS
        )
        assert response.status_code == 429


@pytest.mark.anyio
async def test_local_http_requires_loopback_and_local_host(app, monkeypatch):
    monkeypatch.setenv("XMR_LOCAL_HTTP", "1")
    local = create_app(transport=httpx.MockTransport(reply))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=local), base_url="http://localhost"
    ) as c:
        assert (await c.get("/login")).status_code == 200
        assert (await c.get("http://untrusted.example/login")).status_code == 403
    remote = httpx.ASGITransport(app=local, client=("192.0.2.15", 8888))
    async with httpx.AsyncClient(transport=remote, base_url="http://localhost") as c:
        assert (await c.get("/login")).status_code == 403


@pytest.mark.anyio
async def test_end_to_end(app, settings):
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="https://testserver",
            headers=HEADERS,
        ) as c,
    ):
        login = await c.post("/api/login", json={"password": PASSWORD})
        assert login.status_code == 200
        cookie = login.headers["set-cookie"]
        assert all(
            s in cookie for s in ["HttpOnly", "Secure", "SameSite=strict", "__Host-"]
        )
        assert "PROJECT XMR V2.0 FINAL" in (await c.get("/")).text
        for _ in range(50):
            result = await c.get("/api/summary")
            if result.json()["ts"]:
                break
            await asyncio.sleep(0.02)
        assert result.json()["workers"][0]["status"] == "active"
        assert settings.wallet not in result.text and "device_id" not in result.text
        assert result.headers["cache-control"] == "no-store"
        assert (await c.get("/api/history?window=all")).status_code == 422
        assert (await c.get("/api/history?worker=other")).status_code == 404
        assert (await c.get(f"/api/history?worker={NAME}")).json()[-1]["rate"] == 500
        assert (await c.post("/api/calculate", json={})).status_code == 422
        for name, expected in [
            ("workers", NAME),
            ("account", "due_atomic"),
            ("payouts", "paid_atomic"),
        ]:
            response = await c.get(f"/api/export/{name}")
            assert expected in response.text
            assert response.headers["content-type"].startswith("text/csv")
        assert (await c.get("/api/export/bogus")).status_code == 422
        assert (await c.get("/openapi.json")).status_code == 404
        assert (await c.post("/api/logout", json={})).status_code == 200
        replay = await c.get("/api/summary", headers={"Cookie": cookie.split(";")[0]})
        assert replay.status_code == 401


@pytest.mark.anyio
async def test_transport_and_login_boundaries(app):
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    proxy = ProxyHeadersMiddleware(app, trusted_hosts=["127.0.0.1"])
    for peer, expected in [("192.0.2.2", 403), ("127.0.0.1", 200)]:
        transport = httpx.ASGITransport(app=proxy, client=(peer, 5000))
        async with httpx.AsyncClient(
            transport=transport, base_url="http://monitor.example"
        ) as c:
            r = await c.get("/login", headers={"X-Forwarded-Proto": "https"})
            assert r.status_code == expected
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="https://monitor.example",
        headers=HEADERS,
    ) as c:
        assert (
            await c.post(
                "/api/login",
                headers={"Origin": "https://other.example"},
                json={"password": PASSWORD},
            )
        ).status_code == 403
        assert (
            await c.post("/api/login", json={"password": "x" * 5000})
        ).status_code == 413
        invalid = await c.post("/api/login", json={"password": PASSWORD, "extra": True})
        assert invalid.status_code == 422 and PASSWORD not in invalid.text
        for endpoint in [
            "/api/export/account",
            "/api/export/payouts",
            "/api/history",
            "/api/summary",
            "/assets/app.js",
        ]:
            assert (await c.get(endpoint)).status_code == 401
        assert (await c.post("/api/calculate", json={})).status_code == 401
        login = await c.post(
            "/api/login",
            headers={"Origin": "https://monitor.example"},
            json={"password": PASSWORD},
        )
        assert login.status_code == 200
        assert login.headers["strict-transport-security"] == "max-age=31536000"
        assert "frame-ancestors 'none'" in login.headers["content-security-policy"]
        assert "access-control-allow-origin" not in login.headers
        old = login.headers["set-cookie"].split(";")[0]
        rotated = await c.post("/api/login", json={"password": PASSWORD})
        assert rotated.headers["set-cookie"].split(";")[0] != old
        assert (await c.get("/api/summary", headers={"Cookie": old})).status_code == 401
        assert (await c.get("/api/summary")).status_code == 200
        for kind in ["account", "workers", "payouts"]:
            r = await c.get(f"/api/export/{kind}")
            assert f"project-xmr-live-{kind}.csv" in r.headers["content-disposition"]
            assert r.headers["x-project-xmr-data"] == "live"
            assert r.text.splitlines()[0].endswith(",source")


def test_session_expiry_capacity_and_restart(monkeypatch):
    from types import SimpleNamespace

    from fastapi import HTTPException, Request

    from backend import auth

    verifier = encode(PASSWORD)
    sessions = auth.Sessions(verifier, False)
    now = 1000
    monkeypatch.setattr(auth, "time", SimpleNamespace(monotonic=lambda: now))
    monkeypatch.setattr(auth, "derive", lambda *_: sessions.digest)

    def request(token):
        return Request(
            {
                "type": "http",
                "headers": [(b"cookie", f"{sessions.key}={token}".encode())],
            }
        )

    first = sessions.login(PASSWORD)
    for _ in range(16):
        now += 61
        token = sessions.login(PASSWORD)
    assert len(sessions.tokens) == 16
    with pytest.raises(HTTPException):
        sessions.require(request(first))
    with pytest.raises(HTTPException):
        auth.Sessions(verifier, False).require(request(token))
    now += 8 * 3600 - 1
    assert sessions.require(request(token)) == token
    now += 1
    with pytest.raises(HTTPException) as expired:
        sessions.require(request(token))
    assert expired.value.status_code == 401 and token not in sessions.tokens


def test_mode_and_store_separation(app, monkeypatch, tmp_path):
    monkeypatch.setenv("XMR_DEMO", "yes")
    with pytest.raises(ValueError, match="XMR_DEMO"):
        create_app()
    monkeypatch.setenv("XMR_DEMO", "1")
    live = app.state.store.path
    monkeypatch.setenv("XMR_DEMO_DATABASE", str(live))
    with pytest.raises(ValueError, match="separate"):
        create_app()
    demo = tmp_path / "demo.sqlite"
    monkeypatch.setenv("XMR_DEMO_DATABASE", str(demo))
    create_app()
    monkeypatch.setenv("XMR_DEMO", "0")
    monkeypatch.setenv("XMR_DATABASE", str(demo))
    monkeypatch.setenv("XMR_DEMO_DATABASE", str(tmp_path / "other.sqlite"))
    with pytest.raises(ValueError, match="different wallet"):
        create_app(transport=httpx.MockTransport(reply))
    monkeypatch.setenv("CI", "true")
    with pytest.raises(RuntimeError, match="simulated"):
        create_app()
