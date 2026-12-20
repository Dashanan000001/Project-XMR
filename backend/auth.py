import secrets
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from backend.password import derive, parse

LIFETIME_SECONDS = 8 * 3600


class Sessions:
    """One owner, one ASGI process. Tokens expire on restart or after 8 hours."""

    def __init__(self, verifier, local):
        self.salt, self.digest = parse(verifier)
        self.secure = not local
        self.key = "__Host-project-xmr" if self.secure else "project-xmr-local"
        self.tokens = {}
        self.attempts = deque()
        self.lock = threading.Lock()
        self.hash_lock = threading.Lock()

    def login(self, password, previous=None):
        with self.lock:
            now = time.monotonic()
            while self.attempts and self.attempts[0] <= now - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 8:
                raise HTTPException(
                    429, "Wait a minute before retrying", headers={"Retry-After": "60"}
                )
            self.attempts.append(now)
        # Bound scrypt memory independently of session access and revocation.
        with self.hash_lock:
            if not secrets.compare_digest(self.digest, derive(password, self.salt)):
                raise HTTPException(401, "Incorrect password")
        with self.lock:
            now = time.monotonic()
            self.tokens = {
                t: v for t, v in self.tokens.items() if v > now and t != previous
            }
            if len(self.tokens) >= 16:
                self.tokens.pop(next(iter(self.tokens)))
            token = secrets.token_urlsafe(32)
            self.tokens[token] = now + LIFETIME_SECONDS
            return token

    def revoke(self, token):
        with self.lock:
            self.tokens.pop(token, None)

    def require(self, request: Request):
        token = request.cookies.get(self.key)
        with self.lock:
            if self.tokens.get(token, 0) <= time.monotonic():
                self.tokens.pop(token, None)
                raise HTTPException(401, "Sign in")
        return token
