"""Invite-code authentication, signed session cookies, and IP rate limiting."""

import hmac
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from fastapi import HTTPException, Request, WebSocket, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import Settings

logger = logging.getLogger("sprechpath.auth")

_SESSION_SALT = "sprechpath-session"


@dataclass(frozen=True, slots=True)
class SessionUser:
    """Authenticated user identity extracted from a signed session cookie."""

    display_name: str


class LoginRateLimiter:
    """In-memory per-IP sliding-window rate limiter for login attempts."""

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self._max_attempts = max(1, max_attempts)
        self._window_seconds = max(1, window_seconds)
        self._attempts: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, client_ip: str) -> tuple[bool, int]:
        """Record an attempt for client_ip and return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        bucket = self._attempts[client_ip]

        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self._max_attempts:
            retry_after = max(1, int(self._window_seconds - (now - bucket[0])) + 1)
            return False, retry_after

        bucket.append(now)
        self._prune_idle(cutoff)
        return True, 0

    def _prune_idle(self, cutoff: float) -> None:
        """Drop empty or fully expired IP buckets to keep memory bounded."""
        stale_ips = [
            ip
            for ip, times in self._attempts.items()
            if not times or times[-1] <= cutoff
        ]
        for ip in stale_ips:
            del self._attempts[ip]


def verify_invite_code(candidate_code: str, valid_codes: list[str]) -> bool:
    """Return True if candidate_code matches any configured invite code."""
    stripped = candidate_code.strip()
    if not stripped or not valid_codes:
        return False
    matched = False
    for code in valid_codes:
        if hmac.compare_digest(stripped, code):
            matched = True
    return matched


def _get_serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt=_SESSION_SALT)


def create_session_token(display_name: str, settings: Settings) -> str:
    """Sign a session payload containing the user's display name."""
    serializer = _get_serializer(settings)
    return serializer.dumps({"display_name": display_name})


def read_session_token(token: str, settings: Settings) -> SessionUser | None:
    """Verify and decode a signed session token, returning None if invalid or expired."""
    if not token:
        return None
    serializer = _get_serializer(settings)
    try:
        payload = serializer.loads(token, max_age=settings.session_max_age_seconds)
    except (BadSignature, SignatureExpired):
        return None

    if not isinstance(payload, dict):
        return None
    display_name = payload.get("display_name")
    if not isinstance(display_name, str) or not display_name.strip():
        return None
    return SessionUser(display_name=display_name.strip())


def get_client_ip(request: Request) -> str:
    """Return the direct client IP address from the request connection."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_current_user(request: Request) -> SessionUser:
    """FastAPI dependency returning the authenticated SessionUser or raising 401."""
    settings: Settings = request.app.state.settings
    token = request.cookies.get(settings.session_cookie_name, "")
    user = read_session_token(token, settings)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user


def get_websocket_user(websocket: WebSocket) -> SessionUser | None:
    """Extract and verify the authenticated SessionUser from a WebSocket cookie."""
    settings: Settings = websocket.app.state.settings
    token = websocket.cookies.get(settings.session_cookie_name, "")
    return read_session_token(token, settings)
