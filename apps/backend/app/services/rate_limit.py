"""Small in-process rate limiter for sensitive endpoints.

For multi-process deployments, replace this with a shared Redis-backed limiter.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.config import (
    CHAT_RATE_LIMIT_REQUESTS,
    CHAT_RATE_LIMIT_WINDOW_SECONDS,
    RATE_LIMIT_ATTEMPTS,
    RATE_LIMIT_WINDOW_SECONDS,
)

_attempts: dict[str, deque[float]] = defaultdict(deque)


def _guard(key: str, *, limit: int, window_seconds: int) -> None:
    now = time.monotonic()
    attempts = _attempts[key]
    while attempts and now - attempts[0] >= window_seconds:
        attempts.popleft()
    if len(attempts) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Try again later.",
        )
    attempts.append(now)


def guard_auth_attempt(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    _guard(f"auth:{client}", limit=RATE_LIMIT_ATTEMPTS, window_seconds=RATE_LIMIT_WINDOW_SECONDS)


def guard_chat_request(user_id: int) -> None:
    """Limit chat generations per authenticated user, not per IP."""
    _guard(
        f"chat:{user_id}",
        limit=CHAT_RATE_LIMIT_REQUESTS,
        window_seconds=CHAT_RATE_LIMIT_WINDOW_SECONDS,
    )
