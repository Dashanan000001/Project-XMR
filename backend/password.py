"""Run locally to generate a salted dashboard password verifier."""

import hashlib
import secrets
from getpass import getpass


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(),
        salt=salt,
        n=2**15,
        r=8,
        p=3,
        maxmem=64 * 1024 * 1024,
        dklen=32,
    )


def encode(password):
    if not 14 <= len(password) <= 256:
        raise ValueError("Use a unique password of 14 to 256 characters")
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}.{derive(password, salt).hex()}"


def parse(encoded):
    try:
        salt, digest = map(bytes.fromhex, encoded.split("."))
        if len(salt) == 16 and len(digest) == 32:
            return salt, digest
    except ValueError:
        pass
    raise ValueError("Set XMR_PASSWORD_HASH using python -m backend.password")


if __name__ == "__main__":
    first = getpass("New dashboard password: ")
    if first != getpass("Confirm: "):
        raise SystemExit("Passwords differ")
    print("XMR_PASSWORD_HASH=" + encode(first))
