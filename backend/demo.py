"""Explicitly simulated, no outbound requests and no real wallet."""

from math import cos, sin
from random import Random

from backend.pool import Reading, Snapshot
from config.settings import Worker


def roster():
    return [
        Worker(name=f"XMR-PC-{n:03}", device_id=f"{n:032x}", watts=85)
        for n in range(1, 9)
    ]


def sample(ts, workers):
    rng = Random(ts // 300)
    rows = []
    for i, worker in enumerate(workers):
        status = "active"
        if i == 6 and ts % 21600 < 5400 or i == 7:
            status = "inactive"
        if i == 4 and ts % 43200 < 2400:
            status = "unavailable"
        rate = round(
            (
                2830
                + 830 * cos(i * 3.7)
                + 170 * sin(ts / 2500 + i)
                + rng.uniform(-240, 240)
            )
            * (1 + 0.06 * sin(ts / 6100) + 0.035 * sin(ts / 940)),
            1,
        )
        last = ts - rng.randrange(10, 245)
        if status == "inactive":
            rate, last = 0, ts - (ts % 21600 + 2100 if i == 6 else 29800)
        rows.append(
            Reading(
                worker.name,
                status,
                None if status == "unavailable" else rate,
                4200 + i * 86 + ts // 300 % 500,
                i + 2,
                last,
            )
        )
    num = ts // 604800
    return Snapshot(
        ts,
        rows,
        rate=sum(r.rate or 0 for r in rows),
        accepted=sum(r.accepted for r in rows),
        rejected=sum(r.rejected for r in rows),
        due=int(9e10 * (ts % 604800) / 604800),
        paid=int(9e10 * (num - 2800)),
        transactions=num - 2800,
        price=round(319.24 + 8 * sin(ts / 31000), 2),
        difficulty=601000000000,
        reward=0.6012,
        payments=[(f"{num:064x}", num * 604800, 90000000000)],
    )
