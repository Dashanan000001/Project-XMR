"""Expected-value model, independent of paid and unpaid pool balances."""

from typing import Literal

from pydantic import Field

from config.settings import Strict

DAYS = {"hour": 1 / 24, "day": 1, "week": 7, "month": 30, "year": 365}


class Scenario(Strict):
    currency: Literal["USD", "INR"] = "USD"
    computers: int = Field(ge=1, le=100000)
    per_worker: float = Field(ge=0, le=1e12)
    combined: float | None = Field(None, ge=0, le=1e15)
    hours: float = Field(ge=0, le=24)
    price: float = Field(gt=0, le=1e9)
    difficulty: float = Field(ge=1, le=1e25)
    reward: float = Field(gt=0, le=1000)
    fee: float = Field(ge=0, lt=100)
    watts: float = Field(ge=0, le=100000)
    cost: float = Field(ge=0, le=1000)

    def calculate(self):
        rate = (
            self.combined
            if self.combined is not None
            else self.computers * self.per_worker
        )
        xmr = expected(rate, self.hours, self.difficulty, self.reward, self.fee)
        rows = financials(
            xmr, self.price, self.computers * self.watts, self.cost, self.hours
        )
        if self.currency == "INR":
            for row in rows.values():
                row["inr"] = row.pop("usd")
        return {
            "rate": rate,
            "currency": self.currency,
            "break_even": xmr
            * self.price
            * 1000
            / (self.watts * self.computers * self.hours)
            if self.hours * self.watts
            else None,
            "periods": rows,
        }


def expected(rate, hours, difficulty, reward, fee):
    if rate is None or not difficulty or not reward:
        return None
    return rate * hours * 3600 / difficulty * reward * (1 - fee / 100)


def financials(xmr, price, watts, cost, hours=24):
    rows = {}
    for period, days in DAYS.items():
        value = days * xmr if xmr is not None else None
        usd = value * price if value is not None and price else None
        power = (
            days * hours * watts * cost / 1000
            if watts is not None and cost is not None
            else None
        )
        if cost == 0:
            power = 0
        rows[period] = {
            "xmr": value,
            "usd": usd,
            "electricity": power,
            "net": usd - power if usd is not None and power is not None else None,
        }
    return rows
