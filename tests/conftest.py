"""Synthetic data only. No real wallet, downloads, subprocesses or mining."""

import json
from pathlib import Path

import pytest
from Crypto.Hash import keccak

from config.settings import ALPHABET, Settings


def synthetic_address(prefix=18):
    body = bytes([prefix]) + bytes(range(64))
    raw = body + keccak.new(digest_bits=256, data=body).digest()[:4]
    blocks = []
    for i in range(0, len(raw), 8):
        digits = ""
        value = int.from_bytes(raw[i : i + 8], "big")
        for _ in range(11 if i < 64 else 7):
            value, rem = divmod(value, 58)
            digits = ALPHABET[rem] + digits
        blocks.append(digits)
    return "".join(blocks)


@pytest.fixture
def raw():
    raw = json.loads(
        (Path(__file__).resolve().parents[1] / "config.example.json").read_text()
    )
    raw["wallet"] = synthetic_address()
    raw["pool"]["host"] = "gulf.moneroocean.stream"
    raw["workers"][0]["device_id"] = "a" * 32
    return raw


@pytest.fixture
def settings(raw):
    return Settings.model_validate(raw)
