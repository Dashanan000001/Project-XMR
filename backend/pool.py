"""Read-only MoneroOcean and CoinGecko adapters. No miner RPC or arbitrary URLs."""

import asyncio
import json
import math
import re
from dataclasses import dataclass, field

import httpx

from config.settings import Settings

POOL = "https://api.moneroocean.stream"
PRICE = "https://api.coingecko.com/api/v3/simple/price?ids=monero&vs_currencies=usd&include_last_updated_at=true"
ATOMIC = 10**12


@dataclass
class Reading:
    name: str
    status: str = "unavailable"
    rate: float | None = None
    accepted: int | None = None
    rejected: int | None = None
    last: int | None = None


@dataclass
class Snapshot:
    ts: int
    workers: list[Reading]
    rate: float | None = None
    accepted: int | None = None
    rejected: int | None = None
    due: int | None = None
    paid: int | None = None
    transactions: int | None = None
    price: float | None = None
    difficulty: int | None = None
    reward: float | None = None
    payments: list[tuple[str, int, int]] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


def number(raw, integer=False):
    """The pool uses false for unknown fields and strings for some SQL sums."""
    if isinstance(raw, str) and re.fullmatch(r"[0-9]{1,19}", raw):
        raw = int(raw)
    if type(raw) not in (int, float) or not 0 <= raw < 2**63 or not math.isfinite(raw):
        return None
    if integer:
        if isinstance(raw, float) and raw >= 2**53:
            return None
        return int(raw) if int(raw) == raw else None
    return float(raw)


def timestamp(value, now):
    ts = number(value, True)
    return ts if ts and ts <= now + 60 else None


def worker_reading(name, data, now, threshold, previous):
    if not isinstance(data, dict):
        return Reading(name, last=previous)
    last = timestamp(data.get("lts"), now)
    status = "unavailable"
    if last:
        status = "active" if now - last <= threshold else "inactive"
    return Reading(
        name,
        status,
        number(data.get("hash")),
        number(data.get("validShares"), True),
        number(data.get("invalidShares"), True),
        last or previous,
    )


async def fetch(client, url):
    try:
        async with (
            asyncio.timeout(15),
            client.stream(
                "GET", url, headers={"Accept-Encoding": "identity"}
            ) as response,
        ):
            response.raise_for_status()
            if (
                response.headers.get("content-encoding", "identity").lower()
                != "identity"
            ):
                return None
            payload = bytearray()
            async for chunk in response.aiter_bytes(65536):
                payload.extend(chunk)
                if len(payload) > 2_000_000:
                    return None
            return json.loads(payload)
    except (httpx.HTTPError, TimeoutError, ValueError, RecursionError):
        return None


def parse_payments(rows, now):
    if not isinstance(rows, list) or len(rows) > 100:
        return None
    payments = []
    for row in rows:
        if not isinstance(row, dict):
            return None
        tx = row.get("txnHash")
        when = timestamp(row.get("ts"), now)
        amount = number(row.get("amount"), True)
        if (
            not isinstance(tx, str)
            or not re.fullmatch("[a-fA-F0-9]{64}", tx)
            or not when
            or not amount
        ):
            return None
        payments.append((tx.lower(), when, amount))
    return payments


class Collector:
    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.config = settings
        self.client = client
        self.backfill = 1
        self.history_complete = False

    async def collect(self, now: int, previous: dict[str, int]) -> Snapshot:
        base = f"{POOL}/miner/{self.config.wallet}"
        history = base + "/payments?limit=100&page="
        urls = [
            base + "/stats/allWorkers",
            base + "/stats",
            history + "0",
            POOL + "/network/stats",
            PRICE,
        ]
        if self.backfill > 1 and not self.history_complete:
            urls.append(history + str(self.backfill - 1))
        workers, account, rows, network, quote, *older = await asyncio.gather(
            *(fetch(self.client, u) for u in urls)
        )
        result = Snapshot(now, [])
        if not isinstance(workers, dict) or not isinstance(workers.get("global"), dict):
            workers = {}
            result.issues.append("Worker statistics")
        for w in self.config.workers:
            # A worker that disappears from a valid roster after a known stale
            # share is inactive. A malformed entry or a failed poll is unknown.
            last = previous.get(w.name)
            threshold = self.config.offline_minutes * 60
            item = worker_reading(w.name, workers.get(w.name), now, threshold, last)
            if (
                workers
                and w.name not in workers
                and last
                and now - last > threshold
                and number(workers["global"].get("hash")) is not None
            ):
                item.status = "inactive"
            result.workers.append(item)
        if not isinstance(account, dict):
            account = {}
        result.rate = number(account.get("hash"))
        result.accepted = number(account.get("validShares"), True)
        result.rejected = number(account.get("invalidShares"), True)
        result.paid = number(account.get("amtPaid"), True)
        result.due = number(account.get("amtDue"), True)
        result.transactions = number(account.get("txnCount"), True)
        if result.paid is None or result.due is None or result.rate is None:
            result.issues.append("Account statistics")
        for page in [rows, *older]:
            parsed = parse_payments(page, now)
            if parsed is None:
                result.issues.append("Payment history")
                break
            result.payments.extend(parsed)
        else:
            if not self.history_complete:
                self.history_complete = len(parsed) < 100 or self.backfill >= 1001
                self.backfill += 1
        if isinstance(network, dict):
            result.difficulty = number(network.get("difficulty"), True) or None
            reward = number(network.get("value"), True)
            result.reward = reward / ATOMIC if reward else None
        if not result.difficulty or not result.reward:
            result.issues.append("Network statistics")
        price = quote.get("monero") if isinstance(quote, dict) else None
        if isinstance(price, dict):
            updated = timestamp(price.get("last_updated_at"), now)
            if updated and now - updated <= 1800:
                result.price = number(price.get("usd")) or None
        if not result.price:
            result.issues.append("XMR price")
        return result
