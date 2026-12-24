"""Shared, strict local configuration. No wallet secrets are needed."""

import json
from pathlib import Path
from typing import Literal

from Crypto.Hash import keccak
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
TLS_PORTS = {
    443,
    20001,
    20002,
    20004,
    20008,
    20016,
    20032,
    20064,
    20128,
    20256,
    20512,
    21024,
    22048,
    24096,
    28192,
}
PROFILES = {"ECO": 1, "BALANCED": 2, "PERFORMANCE": 3, "MAXIMUM": 4}


def valid_address(value: str) -> bool:
    """Monero fixed-size base58 blocks, mainnet prefix and Keccak checksum."""
    if len(value) != 95 or any(char not in ALPHABET for char in value):
        return False
    decoded = bytearray()
    for i in range(0, 95, 11):
        block = value[i : i + 11]
        number = 0
        for char in block:
            number = number * 58 + ALPHABET.index(char)
        try:
            decoded.extend(number.to_bytes(8 if len(block) == 11 else 5, "big"))
        except OverflowError:
            return False
    checksum = keccak.new(digest_bits=256, data=bytes(decoded[:-4])).digest()[:4]
    return decoded[0] in (18, 42) and decoded[-4:] == checksum


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, hide_input_in_errors=True
    )


class Pool(Strict):
    host: Literal["gulf.moneroocean.stream"]
    port: int

    @field_validator("port")
    @classmethod
    def tls_port(cls, value):
        if value not in TLS_PORTS:
            raise ValueError("select an advertised MoneroOcean TLS port, e.g. 443")
        return value


CLOCK = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


class Schedule(Strict):
    start: str = Field(pattern=CLOCK)
    end: str = Field(pattern=CLOCK)

    @model_validator(mode="after")
    def distinct(self):
        if self.start == self.end:
            raise ValueError("use null for all-day operation")
        return self

    def includes(self, local_time: str) -> bool:
        if self.start < self.end:
            return self.start <= local_time < self.end
        return local_time >= self.start or local_time < self.end


class Temperature(Strict):
    stop: int = Field(ge=40, le=95)
    resume: int = Field(ge=25, le=90)

    @model_validator(mode="after")
    def hysteresis(self):
        if self.stop - self.resume < 5:
            raise ValueError("leave at least 5 C between stop and resume")
        return self


class Worker(Strict):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{0,31}$")
    device_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    profile: Literal[
        "ECO", "BALANCED", "PERFORMANCE", "MAXIMUM", "CUSTOM-80", "CUSTOM"
    ] = "BALANCED"
    target_percent: int | None = Field(None, ge=1, le=100)
    threads: int | None = Field(None, ge=1, le=1024)
    reserve_ram_mb: int = Field(1536, ge=512, le=1048576)
    schedule: Schedule | None = None
    startup: Literal["manual", "logon"] = "manual"
    temperature_c: Temperature | None = None
    watts: float | None = Field(None, gt=0, le=100000)

    @field_validator("name")
    @classmethod
    def reserved(cls, value):
        if value.lower() in {"global", "allworkers", "all"}:
            raise ValueError("reserved worker name")
        return value

    @model_validator(mode="after")
    def check_target(self):
        if (self.profile == "CUSTOM") != (self.target_percent is not None):
            raise ValueError(
                "Set target_percent only for CUSTOM and always for that profile"
            )
        return self

    @property
    def percent(self):
        return self.target_percent or (
            80 if self.profile == "CUSTOM-80" else PROFILES[self.profile] * 25
        )

    def allocation(self, logical: int) -> int:
        if logical < 1 or (self.threads and self.threads > logical):
            raise ValueError("invalid thread count for this CPU")
        return self.threads or max(1, logical * self.percent // 100)


class Settings(Strict):
    wallet: str
    pool: Pool
    workers: list[Worker] = Field(min_length=1, max_length=200)
    poll_seconds: int = Field(300, ge=60, le=900)
    offline_minutes: int = Field(20, ge=5, le=1440)
    electricity_usd_kwh: float | None = Field(None, ge=0, le=1000)
    pool_fee_percent: float = Field(ge=0, lt=100)

    @field_validator("wallet")
    @classmethod
    def wallet_check(cls, value):
        if not valid_address(value):
            raise ValueError("expected a checksummed mainnet address or subaddress")
        return value

    @model_validator(mode="after")
    def unique(self):
        if self.offline_minutes * 60 < 2 * self.poll_seconds:
            raise ValueError("offline threshold must span at least two polls")
        for values in (
            [w.name.lower() for w in self.workers],
            [w.device_id for w in self.workers],
        ):
            if len(set(values)) != len(values):
                raise ValueError("duplicate worker name or device ID")
        return self

    def assigned(self, device_id: str) -> Worker:
        for worker in self.workers:
            if worker.device_id == device_id:
                return worker
        raise ValueError("device not enrolled in this roster, run Identify")


def load(path: Path) -> Settings:
    try:
        return Settings.model_validate(json.loads(path.read_text(encoding="utf-8-sig")))
    except ValidationError as exc:
        errors = [
            f"{'.'.join(map(str, e['loc']))}: {e['msg']}"
            for e in exc.errors(include_input=False)
        ]
        raise ValueError("Invalid configuration. " + " | ".join(errors)) from None
