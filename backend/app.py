import asyncio
import csv
import io
import logging
import os
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    RedirectResponse,
    StreamingResponse,
)
from pydantic import Field

from backend import demo
from backend.auth import LIFETIME_SECONDS, Sessions
from backend.finance import Scenario
from backend.pool import Collector
from backend.store import WINDOWS, Store
from config.settings import Strict, load

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "dashboard"
Window = Literal["24h", "7d", "30d"]
logger = logging.getLogger("project-xmr")


class Login(Strict):
    password: str = Field(min_length=1, max_length=256)


def csv_stream(rows, source):
    output = io.StringIO()
    writer = csv.writer(output)
    for index, row in enumerate(rows):
        writer.writerow([*row, "source" if index == 0 else source])
        if output.tell() >= 32768:
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)
    yield output.getvalue()


def flag(name):
    value = os.getenv(name, "0")
    if value not in ("0", "1"):
        raise ValueError(f"{name} must be 0 or 1")
    return value == "1"


def create_app(*, transport=None, clock=time.time):
    auth = Sessions(os.getenv("XMR_PASSWORD_HASH", ""), flag("XMR_LOCAL_HTTP"))
    simulated = flag("XMR_DEMO")
    source = "simulated" if simulated else "live"
    live_path = Path(os.getenv("XMR_DATABASE", "database/monitor.sqlite3"))
    demo_path = Path(os.getenv("XMR_DEMO_DATABASE", "database/demo.sqlite3"))
    if live_path.resolve() == demo_path.resolve() or (
        demo_path.exists() and live_path.exists() and demo_path.samefile(live_path)
    ):
        raise ValueError("Use separate files for demo and live databases")
    if simulated:
        settings = None
        store = Store(
            demo_path,
            "simulation",
            demo.roster(),
            0,
            0.09,
            300,
        )
    else:
        if (os.getenv("CI") or os.getenv("GITHUB_ACTIONS")) and not isinstance(
            transport, httpx.MockTransport
        ):
            raise RuntimeError("CI requires demo data or a simulated pool transport")
        settings = load(Path(os.getenv("XMR_CONFIG", "config/local.json")))
        store = Store(
            live_path,
            settings.wallet,
            settings.workers,
            settings.pool_fee_percent,
            settings.electricity_usd_kwh,
            settings.poll_seconds,
        )

    async def loop():
        async with httpx.AsyncClient(
            timeout=10, transport=transport, headers={"User-Agent": "Project-XMR/1.0"}
        ) as client:
            collector = Collector(settings, client) if settings else None
            while True:
                try:
                    now = int(clock())
                    if collector:
                        snap = await collector.collect(
                            now, await asyncio.to_thread(store.previous)
                        )
                    else:
                        snap = demo.sample(now, store.workers)
                    await asyncio.to_thread(store.append, [snap])
                except Exception as exc:  # noqa: BLE001 - keep the independent polling loop alive
                    # Exception messages from network clients may include the wallet URL.
                    logger.error(
                        "Poll failed (%s). Retrying next interval", type(exc).__name__
                    )
                await asyncio.sleep(store.interval)

    @asynccontextmanager
    async def lifespan(app):
        if simulated:
            now = int(clock())
            await asyncio.to_thread(
                store.append,
                (
                    demo.sample(t, store.workers)
                    for t in range(now - now % 300 - 30 * 86400, now + 1, 300)
                ),
            )
        task = asyncio.create_task(loop())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if auth.secure:
            if request.url.scheme != "https":
                return Response("HTTPS required", status_code=403)
        elif (
            not request.client
            or request.client.host not in {"127.0.0.1", "::1"}
            or request.url.hostname not in {"127.0.0.1", "localhost", "::1"}
        ):
            return Response("Loopback only", status_code=403)
        if request.method == "POST" and request.headers.get("x-project-xmr") != "1":
            return Response(status_code=403)
        if request.method == "POST":
            origin = request.headers.get("origin")
            if (
                origin is not None
                and origin != f"{request.url.scheme}://{request.headers.get('host')}"
            ):
                return Response(status_code=403)
            size = request.headers.get("content-length", "")
            if (
                len(size) > 5
                or not size.isascii()
                or not size.isdigit()
                or int(size) > 4096
            ):
                return Response(status_code=413)
        response = await call_next(request)
        if auth.secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["X-Project-XMR-Data"] = source
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse(
            {"detail": "Invalid input. Check the field values and ranges."},
            status_code=422,
        )

    @app.get("/")
    def home(request: Request):
        try:
            auth.require(request)
        except HTTPException:
            return RedirectResponse("/login")
        return FileResponse(UI / "index.html")

    @app.get("/login")
    def signin():
        return FileResponse(UI / "login.html")

    @app.get("/assets/{filename}")
    def files(filename: str, request: Request):
        if filename not in {
            "style.css",
            "app.js",
            "login.js",
            "brand.svg",
            "icons.svg",
        }:
            raise HTTPException(404)
        if filename == "app.js":
            auth.require(request)
        return FileResponse(UI / filename)

    @app.post("/api/login")
    def login(body: Login, response: Response, request: Request):
        token = auth.login(body.password, request.cookies.get(auth.key))
        response.set_cookie(
            auth.key,
            token,
            httponly=True,
            secure=auth.secure,
            samesite="strict",
            max_age=LIFETIME_SECONDS,
            path="/",
        )
        return {"ok": True}

    @app.post("/api/logout")
    def logout(response: Response, request: Request):
        token = auth.require(request)
        auth.revoke(token)
        response.delete_cookie(
            auth.key, secure=auth.secure, httponly=True, samesite="strict"
        )
        return {"ok": True}

    @app.get("/api/summary", dependencies=[Depends(auth.require)])
    def summary():
        return dict(
            **store.summary(int(clock())), demo=simulated, poll_seconds=store.interval
        )

    @app.get("/api/history", dependencies=[Depends(auth.require)])
    def history(window: Window = "24h", worker: str | None = None):
        if worker is not None and worker not in {w.name for w in store.workers}:
            raise HTTPException(404, "Unknown worker")
        return store.history(int(clock()), window, worker)

    @app.post("/api/calculate", dependencies=[Depends(auth.require)])
    def calculator(body: Scenario):
        return body.calculate()

    @app.get("/api/export/{kind}", dependencies=[Depends(auth.require)])
    def export(kind: Literal["workers", "account", "payouts"], window: Window = "30d"):
        since = 0 if kind == "payouts" else int(clock()) - WINDOWS[window][0]
        return StreamingResponse(
            csv_stream(store.export(kind, since), source),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="project-xmr-{source}-{kind}.csv"'
            },
        )

    return app
