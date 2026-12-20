import asyncio
import sqlite3
from dataclasses import replace
from decimal import Decimal

import httpx
import pytest
from test_monitor import NAME, NOW, TX, poll, reply

from backend.backup import backup
from backend.finance import Scenario, financials
from backend.pool import ATOMIC, Collector, Snapshot, number, parse_payments
from backend.store import Store


@pytest.fixture
def ledger(tmp_path, settings):
    return Store(
        tmp_path / "live.sqlite", settings.wallet, settings.workers, 0, None, 300
    )


@pytest.mark.parametrize(
    ("cost", "hours", "rate"),
    [
        ("0", "24", "4999.9"),
        ("0.172", "7.5", "1357.64"),
        ("0.33", "24", "0"),
        ("0.11", "0", "3570"),
    ],
)
def test_decimal_reference_all_periods(cost, hours, rate):
    scenario = Scenario(
        computers=4,
        per_worker=10,
        combined=float(rate),
        hours=float(hours),
        price=178.25,
        difficulty=721234567891,
        reward=0.600014,
        fee=0.85,
        watts=85.1,
        cost=float(cost),
    )
    result = scenario.calculate()
    assert result["rate"] == float(rate)
    xmr = (
        Decimal(rate)
        * Decimal(hours)
        * 3600
        / 721234567891
        * Decimal("0.600014")
        * Decimal("0.9915")
    )
    power = 4 * Decimal("85.1") * Decimal(hours) * Decimal(cost) / 1000
    for period, days in {
        "hour": Decimal(1) / 24,
        "day": 1,
        "week": 7,
        "month": 30,
        "year": 365,
    }.items():
        actual = result["periods"][period]
        gross = xmr * Decimal("178.25")
        for key, value in {
            "xmr": xmr,
            "usd": gross,
            "electricity": power,
            "net": gross - power,
        }.items():
            assert actual[key] == pytest.approx(
                float(value * days), abs=1e-16, rel=1e-12
            )
        if cost == "0":
            assert actual["net"] == actual["usd"] and actual["electricity"] == 0


def test_free_power_and_unknown_are_distinct():
    assert financials(0.001, 250, None, None)["day"]["net"] is None
    assert financials(0.001, 250, None, 0)["day"]["net"] == 0.25
    assert financials(0.001, None, 85, 0)["day"]["net"] is None
    assert financials(None, 250, 85, 0)["day"]["xmr"] is None


def test_reconcile_without_double_count_or_overwrite(settings, ledger):
    s = poll(settings)
    ledger.append([s, replace(s, ts=NOW + 1)])
    assert ledger.summary(NOW + 1)["payout_reconciliation"] == "matched"
    ledger.append([replace(s, ts=NOW + 2, transactions=2, paid=3 * ATOMIC)])
    partial = ledger.summary(NOW + 2)
    assert partial["payout_reconciliation"] == "incomplete" and partial["paid"] == 3
    ledger.append([replace(s, ts=NOW + 3, paid=ATOMIC + 1)])
    assert ledger.summary(NOW + 3)["payout_reconciliation"] == "conflict"
    ledger.append([replace(s, ts=NOW + 4, payments=[(TX, NOW - 5000, 2 * ATOMIC)])])
    conflict = ledger.summary(NOW + 4)
    assert "Conflicting payout record" in conflict["issues"]
    assert conflict["payout_reconciliation"] == "conflict"
    assert conflict["payments"] == [{"tx": TX, "ts": NOW - 5000, "xmr": 1}]
    assert conflict["mined"] == 1.25
    ledger.append([Snapshot(NOW + 5, [])])
    outage = ledger.summary(NOW + 5)
    assert outage["paid"] is None and outage["stored"] == 1
    assert outage["payout_reconciliation"] == "unavailable"


def test_atomic_units_stay_exact_in_csv(settings, ledger):
    amount = 2**53 + 1
    assert number(float(amount), True) is None
    row = {"txnHash": TX.upper(), "ts": NOW, "amount": str(amount)}
    payments = parse_payments([row], NOW)
    assert payments == [(TX, NOW, amount)]
    ledger.append([replace(poll(settings), payments=payments, paid=amount)])
    assert tuple(list(ledger.export("payouts", 0))[1]) == (NOW, TX, amount)
    assert ledger.summary(NOW)["payout_reconciliation"] == "matched"


def test_verified_backup_while_live_and_restore(tmp_path, settings, ledger):
    snapshot = poll(settings)
    target = tmp_path / "verified.sqlite"
    with ledger.connect() as reader:
        assert reader.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        reader.execute("BEGIN")
        reader.execute("SELECT count(*) FROM samples").fetchone()
        ledger.append([snapshot])
        backup(ledger.path, target)
        ledger.append([replace(snapshot, ts=NOW + 300, rate=999)])
    with pytest.raises(FileExistsError):
        backup(ledger.path, target)
    with pytest.raises(FileExistsError):
        backup(ledger.path, ledger.path)
    restored = Store(target, settings.wallet, settings.workers, 0, None, 300)
    assert restored.summary(NOW)["rate"] == 500
    assert restored.summary(NOW)["stored"] == 1
    assert ledger.summary(NOW + 300)["rate"] == 999
    assert restored.previous() == {NAME: NOW - 12}
    with pytest.raises(ValueError, match="different wallet"):
        Store(target, "simulation", settings.workers, 0, None, 300)


def test_reject_unbound_input_missing_and_inconsistent_backup(tmp_path, ledger):
    path = tmp_path / "other.sqlite"
    dest = tmp_path / "copy.sqlite"
    with pytest.raises(FileNotFoundError):
        backup(path, dest)
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE unrelated (id INTEGER)")
    conn.close()
    with pytest.raises(ValueError, match="Unrecognized"):
        Store(path, "simulation", [], 0, None, 300)
    with sqlite3.connect(ledger.path) as conn:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("INSERT INTO availability VALUES (99,1,1)")
    conn.close()
    with pytest.raises(ValueError, match="inconsistent"):
        backup(ledger.path, dest)
    assert not dest.exists()


def test_recheck_ownership_when_file_replaced(tmp_path, settings, ledger):
    alternate = Store(
        tmp_path / "sim.sqlite", "simulation", settings.workers, 0, 0, 300
    )
    alternate.path.replace(ledger.path)
    with pytest.raises(ValueError, match="different wallet"):
        ledger.append([Snapshot(NOW, [])])
    with pytest.raises(ValueError, match="different wallet"):
        ledger.summary(NOW)


@pytest.mark.parametrize(
    "bad",
    [
        httpx.Response(503),
        httpx.Response(429),
        httpx.Response(200, content=b'{"bad":'),
        httpx.Response(200, content=b"\xff"),
        httpx.Response(200, content=b" " * 2000001 + b"{}"),
        httpx.Response(200, json={"error": "unknown"}),
        httpx.Response(200, json=[{"txnHash": TX, "ts": NOW, "amount": -1}]),
        httpx.Response(200, json=[{"txnHash": TX, "ts": NOW, "amount": 1}] * 101),
    ],
)
def test_bad_payment_response_is_isolated(settings, bad):
    s = poll(
        settings, lambda req: bad if req.url.path.endswith("/payments") else reply(req)
    )
    assert s.issues == ["Payment history"] and s.payments == []
    assert s.price == 250 and s.workers[0].status == "active"


@pytest.mark.parametrize(
    "error", [httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError]
)
def test_outage_then_recovery(settings, ledger, error):
    async def run():
        offline = False

        def handler(req):
            if offline:
                raise error("simulated interruption")
            return reply(req)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            collector = Collector(settings, client)
            for i, offline in enumerate([False, True, False]):
                ts = NOW + i * 300
                s = await collector.collect(ts, ledger.previous())
                ledger.append([s])
                assert s.workers[0].last == NOW - 12
                assert s.workers[0].status == ("unavailable" if offline else "active")
                assert (s.rate is None) == offline
                assert ledger.summary(ts)["stored"] == 1

    asyncio.run(run())
    assert ledger.summary(NOW + 600)["workers"][0]["availability"] == 1
    assert ledger.history(NOW + 600, "24h")[-2]["rate"] is None
