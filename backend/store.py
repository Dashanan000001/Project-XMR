"""Short-lived SQLite transactions. All timestamps are UTC Unix seconds."""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from backend.finance import expected, financials
from backend.pool import ATOMIC

DAY = 86400
WINDOWS = {"24h": (DAY, 300), "7d": (7 * DAY, 1800), "30d": (30 * DAY, 10800)}
SCHEMA = Path(__file__).resolve().parents[1] / "database" / "schema.sql"


def coins(value):
    return value / ATOMIC if value is not None else None


class Store:
    def __init__(self, path: Path, account: str, workers, fee, cost, interval):
        self.path = path
        self.workers = workers
        self.fee = fee
        self.cost = cost
        self.interval = interval
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fingerprint = hashlib.sha256(account.encode()).hexdigest()
        with self.connect(initializing=True) as db:
            db.executescript(SCHEMA.read_text())
            db.execute("INSERT OR IGNORE INTO account VALUES(1,?)", (self.fingerprint,))
            if (
                db.execute("SELECT fingerprint FROM account").fetchone()[0]
                != self.fingerprint
            ):
                raise ValueError(
                    "This database belongs to a different wallet. Choose a fresh XMR_DATABASE."
                )

    @contextmanager
    def connect(self, *, initializing=False):
        db = sqlite3.connect(
            self.path, timeout=8, check_same_thread=False
        )  # CSV may resume on a different thread
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("PRAGMA foreign_keys=ON")
                # A deployment can replace a DB file between short-lived connections.
                if (
                    not initializing
                    or db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
                ):
                    try:
                        bound = db.execute(
                            "SELECT fingerprint FROM account WHERE id=1"
                        ).fetchone()
                    except sqlite3.OperationalError as exc:
                        raise ValueError(
                            "Unrecognized database. Choose a fresh XMR_DATABASE."
                        ) from exc
                    if not bound or bound[0] != self.fingerprint:
                        raise ValueError(
                            "This database belongs to a different wallet or mode."
                        )
                yield db
        finally:
            db.close()

    def previous(self):
        with self.connect() as db:
            return dict(
                db.execute(
                    "SELECT name,last FROM readings WHERE ts=(SELECT max(ts) FROM samples) AND last IS NOT NULL"
                )
            )

    def append(self, snapshots):
        with self.connect() as db:
            for s in snapshots:
                daily = expected(s.rate, 24, s.difficulty, s.reward, self.fee)
                issues = list(s.issues)
                for tx, when, atomic in s.payments:
                    inserted = db.execute(
                        "INSERT INTO payments VALUES(?,?,?) ON CONFLICT(tx) DO NOTHING",
                        (tx, when, atomic),
                    ).rowcount
                    if not inserted:
                        original = db.execute(
                            "SELECT ts,atomic FROM payments WHERE tx=?", (tx,)
                        ).fetchone()
                        if (
                            tuple(original) != (when, atomic)
                            and "Conflicting payout record" not in issues
                        ):
                            issues.append("Conflicting payout record")
                db.execute(
                    "INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        s.ts,
                        s.rate,
                        s.accepted,
                        s.rejected,
                        s.due,
                        s.paid,
                        s.transactions,
                        s.price,
                        s.difficulty,
                        s.reward,
                        daily,
                        json.dumps(issues),
                    ),
                )
                db.executemany(
                    "INSERT INTO readings VALUES(?,?,?,?,?,?,?)",
                    [
                        (s.ts, w.name, w.status, w.rate, w.accepted, w.rejected, w.last)
                        for w in s.workers
                    ],
                )
                db.execute(
                    "INSERT INTO availability VALUES(?,?,?)",
                    (
                        s.ts,
                        sum(w.status == "active" for w in s.workers),
                        sum(w.status != "unavailable" for w in s.workers),
                    ),
                )
            db.execute(
                "DELETE FROM samples WHERE ts < (SELECT MAX(ts) FROM samples)-?",
                (31 * DAY,),
            )

    def summary(self, now):
        with self.connect() as db:
            db.execute("BEGIN")
            sample = db.execute(
                "SELECT * FROM samples ORDER BY ts DESC LIMIT 1"
            ).fetchone()
            old = sample is None or now - sample["ts"] > 2 * self.interval + 30
            ts = sample["ts"] if sample else None
            readings = {
                row["name"]: dict(row)
                for row in db.execute("SELECT * FROM readings WHERE ts=?", (ts,))
            }
            availability = dict(
                db.execute(
                    """SELECT name,avg(CASE WHEN status!='unavailable' THEN status='active' END)
                FROM readings WHERE ts>=? GROUP BY name""",
                    (now - DAY,),
                )
            )
            payments = [
                {"tx": r["tx"], "ts": r["ts"], "xmr": coins(r["atomic"])}
                for r in db.execute("SELECT * FROM payments ORDER BY ts DESC LIMIT 100")
            ]
            stored = db.execute("SELECT count(*) FROM payments").fetchone()[0]
            # Compare integer atomic amounts before conversion. A partial page
            # cannot replace a provider's account-wide lifetime total.
            reconciliation = "unavailable"
            if (
                not old
                and sample["transactions_count"] is not None
                and sample["paid"] is not None
            ):
                if stored < sample["transactions_count"]:
                    reconciliation = "incomplete"
                elif stored > sample["transactions_count"]:
                    reconciliation = "conflict"
                else:
                    saved_total = sum(
                        row[0] for row in db.execute("SELECT atomic FROM payments")
                    )
                    reconciliation = (
                        "matched" if saved_total == sample["paid"] else "conflict"
                    )
        workers = []
        for config in self.workers:
            row = readings.get(config.name, {})
            if old or not row:
                row = {
                    "name": config.name,
                    "status": "unavailable",
                    "last": row.get("last"),
                    "accepted": None,
                    "rejected": None,
                    "rate": None,
                }
            row["availability"] = availability.get(config.name)
            workers.append(row)
        rates = [row["rate"] for row in workers if row["rate"] is not None]
        s = {} if old else dict(sample)
        issues = ["Waiting for a fresh poll"] if old else json.loads(s["issues"])
        if "Conflicting payout record" in issues:
            reconciliation = "conflict"
        if reconciliation == "conflict":
            issues.append("Saved payouts disagree with pool records")
        price = s.get("price")
        paid, due = coins(s.get("paid")), coins(s.get("due"))
        mined = (
            coins(s["paid"] + s["due"])
            if paid is not None and due is not None
            else None
        )
        watts = (
            sum(w.watts for w in self.workers)
            if all(w.watts is not None for w in self.workers)
            else None
        )
        return {
            "ts": ts,
            "issues": issues,
            "payout_reconciliation": reconciliation,
            "workers": workers,
            "rate": s.get("rate"),
            "average": sum(rates) / len(rates) if rates else None,
            "accepted": s.get("accepted"),
            "rejected": s.get("rejected"),
            "price": price,
            "due": due,
            "paid": paid,
            "mined": mined,
            "mined_usd": mined * price if mined is not None and price else None,
            "transactions": s.get("transactions_count"),
            "payments": payments,
            "stored": stored,
            "difficulty": s.get("difficulty"),
            "reward": s.get("reward"),
            "fee": self.fee,
            "cost": self.cost,
            "watts": watts / len(workers) if watts is not None else None,
            "estimates": financials(s.get("daily"), price, watts, self.cost),
        }

    def history(self, now, window, worker=None):
        duration, step = WINDOWS[window]
        step = max(self.interval, step)
        first = (now - duration) // step * step
        with self.connect() as db:
            if worker:
                rows = db.execute(
                    """SELECT ts/? AS slot, avg(rate) AS rate,
                    avg(CASE WHEN status!='unavailable' THEN status='active' END) AS availability
                    FROM readings WHERE ts BETWEEN ? AND ? AND name=? GROUP BY slot""",
                    (step, now - duration, now, worker),
                )
            else:
                rows = db.execute(
                    """SELECT ts/? AS slot, avg(rate) AS rate, avg(daily) AS daily,
                           avg(daily*price) AS usd, max((paid+due)/1e12) AS credited,
                           1.0*sum(active)/nullif(sum(observed),0) AS availability
                    FROM samples JOIN availability USING(ts)
                    WHERE ts BETWEEN ? AND ? GROUP BY slot""",
                    (step, now - duration, now),
                )
            slots = {r["slot"] * step: dict(r) for r in rows}
        return [dict(ts=t, **slots.get(t, {})) for t in range(first, now + 1, step)]

    def export(self, kind, since):
        queries = {
            "workers": "SELECT ts AS unix_utc,name,status,rate AS hashes_s,accepted,rejected,last AS last_share_utc FROM readings WHERE ts>=? ORDER BY ts",
            "payouts": "SELECT ts AS unix_utc,tx,atomic AS paid_atomic FROM payments WHERE ts>=? ORDER BY ts",
            "account": "SELECT ts AS unix_utc,rate AS hashes_s,accepted,rejected,due AS due_atomic,paid AS paid_atomic,price AS usd_per_xmr,difficulty,reward,daily AS estimated_daily_xmr FROM samples WHERE ts>=? ORDER BY ts",
        }
        with self.connect() as db:
            cursor = db.execute(queries[kind], (since,))
            yield [col[0] for col in cursor.description]
            yield from cursor
