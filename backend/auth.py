import secrets
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from backend.password import derive, parse


class Sessions:
    """One owner, one ASGI process. Tokens expire on restart or after 8 hours."""

    def __init__(self, verifier, local):
        self.salt, self.digest = parse(verifier)
        self.secure = not local
        self.key = "__Host-project-xmr" if self.secure else "project-xmr-local"
        self.tokens = {}
        self.attempts = deque()
        self.lock = threading.Lock()

    def login(self, password):
        now = time.monotonic()
        with self.lock:
            while self.attempts and self.attempts[0] <= now - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 8:
                raise HTTPException(429, "Wait a minute before retrying")
            self.attempts.append(now)
            if not secrets.compare_digest(self.digest, derive(password, self.salt)):
                raise HTTPException(401, "Incorrect password")
            self.tokens = {t: v for t, v in self.tokens.items() if v > now}
            if len(self.tokens) >= 16:
                self.tokens.pop(next(iter(self.tokens)))
            token = secrets.token_urlsafe(32)
            self.tokens[token] = now + 8 * 3600
            return token

    def require(self, request: Request):
        token = request.cookies.get(self.key)
        if self.tokens.get(token, 0) <= time.monotonic():
            raise HTTPException(401, "Sign in")
        return token
