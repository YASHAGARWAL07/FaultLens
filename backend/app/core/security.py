"""Bearer-token roles (admin, viewer, agent) and a small in-memory rate limiter."""
import secrets
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.core.config import get_settings

bearer = HTTPBearer(auto_error=False)


class RateLimiter:
    """Per-process sliding window. Use a shared store if you run multiple workers."""

    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)

    def _prune(self, key: str) -> deque:
        hits, now = self.hits[key], time.monotonic()
        while hits and now - hits[0] > self.window:
            hits.popleft()
        return hits

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.limit

    def hit(self, key: str) -> None:
        self._prune(key).append(time.monotonic())


auth_failures = RateLimiter(10, 60)
manual_runs = RateLimiter(30, 60)


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def current_role(request: Request,
                 credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    settings = get_settings()
    if not settings.admin_token:
        raise HTTPException(503, "ADMIN_TOKEN is not configured. Run scripts/setup.sh.")
    if auth_failures.blocked(_client(request)):
        raise HTTPException(429, "Too many failed sign-in attempts. Wait a minute.")
    supplied = (credentials.credentials if credentials else "").encode()
    for role, token in (("admin", settings.admin_token), ("viewer", settings.viewer_token),
                        ("agent", settings.agent_token)):
        if token and secrets.compare_digest(supplied, token.encode()):
            return role
    auth_failures.hit(_client(request))
    raise HTTPException(401, "Missing or invalid token", headers={"WWW-Authenticate": "Bearer"})


def require(*roles: str):
    def dependency(role: str = Depends(current_role)) -> str:
        if role not in roles:
            raise HTTPException(403, "Your token does not allow this action")
        return role
    return dependency


read_access = require("admin", "viewer")
admin_access = require("admin")
agent_access = require("agent")


def limit_manual_runs(request: Request) -> None:
    key = _client(request)
    if manual_runs.blocked(key):
        raise HTTPException(429, "Too many manual runs. Wait a minute.")
    manual_runs.hit(key)
