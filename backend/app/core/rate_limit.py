"""Sliding-window rate limiting kept in process memory.

Good enough for a single API instance. With several workers or instances each one
counts separately, so the effective limit is multiplied; a shared store such as Redis
would be needed to enforce exact limits there.
"""

import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status

from app.core.config import settings

PRUNE_THRESHOLD = 10_000
LOGIN_WINDOW = 300
LOGIN_FAILURE_WINDOW = 900
EMAIL_FAILURE_WINDOW = 3600
HOUR = 3600


class SlidingWindowLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _trim(self, key: str, window: float) -> deque[float]:
        events = self._events.setdefault(key, deque())
        cutoff = self._clock() - window
        while events and events[0] <= cutoff:
            events.popleft()
        return events

    def retry_after(self, key: str, limit: int, window: float) -> int | None:
        """Seconds until another event is allowed, or None if the limit is not reached."""
        with self._lock:
            events = self._trim(key, window)
            if len(events) < limit:
                return None
            return max(1, int(events[0] + window - self._clock()) + 1)

    def record(self, key: str, window: float) -> None:
        with self._lock:
            self._trim(key, window).append(self._clock())
            if len(self._events) > PRUNE_THRESHOLD:
                self._prune()

    def clear(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()

    def _prune(self) -> None:
        horizon = self._clock() - EMAIL_FAILURE_WINDOW
        for key in [k for k, events in self._events.items() if not events or events[-1] <= horizon]:
            del self._events[key]


limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    """The caller's address.

    X-Forwarded-For is only believed when TRUST_PROXY_HEADERS is on. The last entry is
    the one appended by our own proxy; earlier entries can be forged by the client.
    """
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [part.strip() for part in forwarded.split(",") if part.strip()]
        if parts:
            return parts[-1]
    return request.client.host if request.client else "unknown"


def _too_many(seconds: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Too many attempts. Please try again in {seconds} seconds.",
        headers={"Retry-After": str(seconds)},
    )


def enforce(scope: str, key: str, limit: int, window: float) -> None:
    """Count one event and reject it when the limit is already used up."""
    full_key = f"{scope}:{key}"
    wait = limiter.retry_after(full_key, limit, window)
    if wait is not None:
        raise _too_many(wait)
    limiter.record(full_key, window)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def check_login_allowed(ip: str, email: str) -> None:
    """Called before a password is checked. Every attempt counts against the address;
    only failures count against an account."""
    enforce("login-ip", ip, settings.login_attempts_per_ip, LOGIN_WINDOW)
    for scope, key, limit, window in (
        ("login-fail-pair", f"{email}|{ip}", settings.login_failures_per_email_and_ip, LOGIN_FAILURE_WINDOW),
        ("login-fail-email", email, settings.login_failures_per_email, EMAIL_FAILURE_WINDOW),
    ):
        wait = limiter.retry_after(f"{scope}:{key}", limit, window)
        if wait is not None:
            raise _too_many(wait)


def record_login_failure(ip: str, email: str) -> None:
    limiter.record(f"login-fail-pair:{email}|{ip}", LOGIN_FAILURE_WINDOW)
    limiter.record(f"login-fail-email:{email}", EMAIL_FAILURE_WINDOW)


def clear_login_failures(ip: str, email: str) -> None:
    limiter.clear(f"login-fail-pair:{email}|{ip}")
