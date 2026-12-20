import asyncio
import sqlite3
from dataclasses import replace

import httpx
import pytest
from pydantic import ValidationError

from backend.finance import Scenario
from backend.pool import ATOMIC, Collector, Reading, Snapshot, number, parse_payments
from backend.store import DAY, Store

NOW = 1800000000
NAME = "XMR-PC-001"
TX = "ac" * 32


def reply(request):
    assert request.method == "GET" and request.url.scheme == "https"
    path = request.url.path
    if path == "/network/stats":
        result = {"difficulty": 600000000000, "value": 600000000000}
    elif path.endswith("/allWorkers"):
        result = {
            "global": {"hash": 500},
            NAME: {"hash": 500, "lts": NOW - 12, "validShares": 10, "invalidShares": 0},
        }
    elif path.endswith("/stats"):
        result = {
            "hash": 500,
            "validShares": 11,
            "invalidShares": 1,
            "amtPaid": str(ATOMIC),
            "amtDue": ATOMIC // 4,
            "txnCount": 1,
        }
    elif path.endswith("/payments"):
        result = [{"txnHash": TX, "ts": NOW - 5000, "amount": str(ATOMIC)}]
    else:
        assert request.url.host == "api.coingecko.com"
        result = {"monero": {"usd": 250, "last_updated_at": NOW - 5}}
    return httpx.Response(200, json=result)


def poll(settings, handler=reply, previous=None):
    async def collect():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await Collector(settings, client).collect(NOW, previous or {})

    return asyncio.run(collect())


@pytest.fixture
def store(settings, tmp_path):
    return Store(tmp_path / "example.db", settings.wallet, settings.workers, 0, 0, 300)


def test_account_and_status(settings, store):
    snap = poll(settings)
    assert snap.workers == [Reading(NAME, "active", 500, 10, 0, NOW - 12)]
    assert snap.issues == []
    store.append([snap, replace(snap, ts=NOW + 300)])
    summary = store.summary(NOW + 300)
    assert (
        summary["paid"] == 1
        and summary["mined"] == 1.25
        and summary["mined_usd"] == 312.5
    )
    assert summary["accepted"] == 11 and summary["average"] == 500
    assert summary["payments"] == [{"tx": TX, "ts": NOW - 5000, "xmr": 1.0}]
    assert summary["estimates"]["day"]["xmr"] == pytest.approx(0.0000432)
    assert store.previous() == {NAME: NOW - 12}


@pytest.mark.parametrize(
    ("payload", "status"),
    [
        ({"global": {}, "XMR-PC-001": {"lts": NOW - 1500, "hash": 0}}, "inactive"),
        ({"global": {}, "XMR-PC-001": {"lts": False, "hash": False}}, "unavailable"),
        ({"global": {}, "XMR-PC-001": {"lts": NOW + 600}}, "unavailable"),
        ({"global": {"hash": 100}}, "inactive"),
        ({"global": {}}, "unavailable"),
        ({}, "unavailable"),
        ([], "unavailable"),
    ],
)
def test_missing_stale_and_malformed_workers(settings, payload, status):
    def respond(req):
        if req.url.path.endswith("allWorkers"):
            return httpx.Response(200, json=payload)
        return reply(req)

    snap = poll(settings, respond, {NAME: NOW - 2000})
    assert snap.workers[0].status == status
    if status == "unavailable":
        assert snap.workers[0].rate is None
    assert snap.price == 250


def test_timeout_preserves_last_activity(settings, store):
    def timeout(req):
        raise httpx.ReadTimeout("timeout")

    snap = poll(settings, timeout, {NAME: NOW - 2000})
    assert len(snap.issues) == 5 and snap.price is None and snap.paid is None
    assert snap.workers[0] == Reading(NAME, last=NOW - 2000)
    store.append([snap])
    assert store.summary(NOW)["estimates"]["day"]["usd"] is None


@pytest.mark.parametrize(
    "bad",
    [
        httpx.Response(429),
        httpx.Response(200, text="oops"),
        httpx.Response(
            200, json={"monero": {"usd": 20, "last_updated_at": NOW - 2000}}
        ),
    ],
)
def test_price_outage(settings, bad):
    snap = poll(
        settings, lambda r: bad if r.url.host == "api.coingecko.com" else reply(r)
    )
    assert snap.issues == ["XMR price"]
    assert snap.price is None and snap.rate == 500


def test_atomic_conversion_and_bad_payments():
    assert parse_payments([{"txnHash": "bad", "ts": NOW, "amount": 45}], NOW) is None
    assert number(0) == 0 and number(False) is None
    for value in [float("nan"), -1, None, [], 1e100, "NaN", "1e999", "-5"]:
        assert number(value) is None


def test_history_buckets_retention_and_database_integrity(store, settings):
    current = poll(settings)
    old = Snapshot(NOW - 32 * DAY, [Reading(NAME, "active")])
    offline = Snapshot(NOW - 600, [Reading(NAME, "inactive", 0)], rate=0)
    missing = Snapshot(NOW - 300, [Reading(NAME)])
    store.append([old, offline, missing, current])
    assert store.summary(NOW)["workers"][0]["availability"] == 0.5
    for window in ["24h", "7d", "30d"]:
        history = store.history(NOW, window)
        # The 3-hour bucket includes a known zero and 500. Unknown polls do not dilute it.
        assert len(history) <= 337
        assert history[-1]["rate"] == (250 if window == "30d" else 500)
        assert history[-1]["credited"] == 1.25
    assert store.history(NOW, "24h", NAME)[-2]["rate"] is None
    assert store.summary(NOW + 900)["workers"][0]["status"] == "unavailable"
    assert store.summary(NOW + 900)["rate"] is None
    with store.connect() as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM readings").fetchone()[0] == 3
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO readings(ts,name,status) VALUES(1,'other','active')"
            )
    with pytest.raises(ValueError, match="different wallet"):
        Store(store.path, "other", settings.workers, 0, None, 300)


def test_snapshot_rollback(store):
    broken = Snapshot(NOW, [Reading(NAME, "unexpected")])
    with pytest.raises(sqlite3.IntegrityError):
        store.append([broken])
    assert store.summary(NOW)["ts"] is None


def test_forecast():
    args = {
        "computers": 3,
        "per_worker": 1000,
        "hours": 8,
        "price": 200,
        "difficulty": 1e9,
        "reward": 0.6,
        "fee": 1,
        "watts": 100,
        "cost": 0.10,
    }
    results = Scenario(**args).calculate()
    assert results["rate"] == 3000
    day = results["periods"]["day"]
    assert day["xmr"] == pytest.approx(0.0513216)
    assert day["electricity"] == pytest.approx(0.24)
    assert day["net"] == pytest.approx(10.02432)
    for label, scale in [("hour", 1 / 24), ("week", 7), ("month", 30), ("year", 365)]:
        assert results["periods"][label]["net"] == pytest.approx(day["net"] * scale)
    free = Scenario(**args | {"cost": 0, "combined": 1500}).calculate()["periods"][
        "day"
    ]
    assert free["electricity"] == 0 and free["net"] == pytest.approx(day["usd"] / 2)
    assert Scenario(**args, combined=0).calculate()["rate"] == 0
    for invalid in [
        {"hours": 25},
        {"computers": True},
        {"difficulty": 0},
        {"cost": -1},
        {"fee": 100},
        {"price": float("nan")},
    ]:
        with pytest.raises(ValidationError):
            Scenario(**args | invalid)


def test_history_pagination_is_bounded(settings):
    pages = []

    def respond(req):
        if req.url.path.endswith("payments"):
            page = int(req.url.params["page"])
            pages.append(page)
            return httpx.Response(
                200,
                json=[
                    {"txnHash": f"{i:064x}", "ts": NOW - i, "amount": 10}
                    for i in (range(100) if page == 0 else [101])
                ],
            )
        return reply(req)

    async def collect():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            source = Collector(settings, client)
            for length in [100, 101, 100]:
                assert len((await source.collect(NOW, {})).payments) == length

    asyncio.run(collect())
    assert pages == [0, 0, 1, 0]
