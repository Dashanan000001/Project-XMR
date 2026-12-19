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
        assert "PROJECT XMR V1.0" in (await c.get("/")).text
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
