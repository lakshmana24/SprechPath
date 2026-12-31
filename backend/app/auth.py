"""Account authentication (Argon2id), server-side sessions, and rate limiting."""

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import re
import secrets
import time
from typing import Any

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Request, WebSocket, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import AuthSessionRow, UserRow, utc_now

logger = logging.getLogger("rumzhi.auth")

_SESSION_SALT = "rumzhi-session"
_USERNAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{2,31}$")
_SLIDING_UPDATE_INTERVAL = timedelta(hours=1)
_DEFAULT_SECRET_VALUES = {"change-me", ""}
_DEFAULT_REG_CODES = {"reg-code1", "reg-code2"}

_HASHER = PasswordHasher(type=Type.ID)


@dataclass(frozen=True, slots=True)
class SessionUser:
    """Authenticated user identity resolved from a server session or legacy signed token."""

    display_name: str
    user_id: str | None = None
    username: str | None = None
    avatar_id: str = "avatar-01"
    timezone: str = "UTC"
    role: str = "user"
    terms_version_accepted: str | None = None


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def hash_session_token(raw_token: str) -> str:
    """Return SHA-256 hex digest used as auth_sessions.id."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return _HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against an Argon2id hash without raising."""
    if not password_hash:
        return False
    try:
        return _HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def validate_username(username: str) -> tuple[bool, str]:
    """Validate username format (3–32 chars, alphanumeric/._-)."""
    clean = username.strip()
    if not _USERNAME_RE.fullmatch(clean):
        return (
            False,
            "Username must be 3–32 characters using letters, numbers, '.', '_', or '-'.",
        )
    return True, ""


def validate_password(password: str, username: str) -> tuple[bool, str]:
    """Enforce length 10–128, no composition rules, and password != username."""
    if len(password) < 10 or len(password) > 128:
        return False, "Password must be between 10 and 128 characters."
    if password.strip().lower() == username.strip().lower():
        return False, "Password cannot be the same as your username."
    return True, ""


def validate_prod_secrets(settings: Settings) -> None:
    """Refuse to start in prod if SECRET_KEY or REGISTRATION_CODES keep sample defaults."""
    if settings.app_env.strip().lower() != "prod":
        return
    if settings.secret_key.strip() in _DEFAULT_SECRET_VALUES:
        raise RuntimeError(
            "Refusing to start in prod: SECRET_KEY is still the default value."
        )
    codes = {c.strip() for c in settings.registration_codes if c.strip()}
    if not codes or bool(codes & _DEFAULT_REG_CODES):
        raise RuntimeError(
            "Refusing to start in prod: REGISTRATION_CODES contains default sample values or is empty."
        )


class LoginRateLimiter:
    """In-memory sliding-window rate limiter keyed by IP or username."""

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self._max_attempts = max(1, max_attempts)
        self._window_seconds = max(1, window_seconds)
        self._attempts: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str) -> tuple[bool, int]:
        """Record an attempt for key and return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        bucket = self._attempts[key]

        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self._max_attempts:
            retry_after = max(1, int(self._window_seconds - (now - bucket[0])) + 1)
            return False, retry_after

        bucket.append(now)
        self._prune_idle(cutoff)
        return True, 0

    def _prune_idle(self, cutoff: float) -> None:
        stale_keys = [
            k for k, times in self._attempts.items() if not times or times[-1] <= cutoff
        ]
        for k in stale_keys:
            del self._attempts[k]


def _verify_code_constant_time(candidate_code: str, valid_codes: list[str]) -> bool:
    stripped = candidate_code.strip()
    if not stripped or not valid_codes:
        return False
    matched = False
    for code in valid_codes:
        if hmac.compare_digest(stripped, code):
            matched = True
    return matched


def verify_invite_code(candidate_code: str, valid_codes: list[str]) -> bool:
    """Return True if candidate_code matches any configured invite code (legacy dev/test)."""
    return _verify_code_constant_time(candidate_code, valid_codes)


def verify_registration_code(candidate_code: str, valid_codes: list[str]) -> bool:
    """Return True if candidate_code matches any configured registration code (never logged)."""
    return _verify_code_constant_time(candidate_code, valid_codes)


def is_localhost_host(host: str | None) -> bool:
    """Return True when running on localhost / 127.0.0.1 / testserver."""
    if not host:
        return True
    bare = host.split(":", 1)[0].strip().lower()
    return bare in {"localhost", "127.0.0.1", "::1", "testserver"}


def cookie_secure_for_request(request: Request, settings: Settings) -> bool:
    """Set Secure flag when configured or when served off localhost."""
    if settings.app_env.strip().lower() == "test":
        return False
    if settings.cookie_secure:
        return True
    return not is_localhost_host(request.url.hostname)


def create_server_session(
    db_factory: sessionmaker[Session],
    *,
    user_id: str,
    settings: Settings,
) -> str:
    """Create a persistent server-side session with sliding expiry and return raw cookie token."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_session_token(raw_token)
    now = utc_now()
    expires = now + timedelta(seconds=settings.session_max_age_seconds)
    with db_factory() as db:
        db.add(
            AuthSessionRow(
                id=token_hash,
                user_id=user_id,
                created_at=now,
                last_seen_at=now,
                expires_at=expires,
                revoked_at=None,
            )
        )
        db.commit()
    return raw_token


def revoke_server_session(
    db_factory: sessionmaker[Session],
    *,
    raw_token: str,
) -> None:
    """Invalidate a server-side session so the cookie can no longer authenticate."""
    if not raw_token:
        return
    token_hash = hash_session_token(raw_token)
    with db_factory() as db:
        row = db.get(AuthSessionRow, token_hash)
        if row is not None and row.revoked_at is None:
            row.revoked_at = utc_now()
            db.commit()


def revoke_all_user_sessions(
    db_factory: sessionmaker[Session],
    *,
    user_id: str,
) -> None:
    """Invalidate every active session for user_id (e.g. after password reset)."""
    now = utc_now()
    with db_factory() as db:
        rows = (
            db.execute(
                select(AuthSessionRow).where(
                    AuthSessionRow.user_id == user_id,
                    AuthSessionRow.revoked_at.is_(None),
                )
            )
            .scalars()
            .all()
        )
        for row in rows:
            row.revoked_at = now
        db.commit()


def lookup_server_session(
    db_factory: sessionmaker[Session],
    *,
    raw_token: str,
    settings: Settings,
) -> SessionUser | None:
    """Resolve an opaque session cookie against auth_sessions with 30-day sliding expiry."""
    if not raw_token:
        return None
    token_hash = hash_session_token(raw_token)
    now = utc_now()
    with db_factory() as db:
        sess = db.get(AuthSessionRow, token_hash)
        if sess is None or sess.revoked_at is not None:
            return None
        if _ensure_utc(sess.expires_at) <= now:
            sess.revoked_at = now
            db.commit()
            return None
        user_row = db.get(UserRow, sess.user_id)
        if user_row is None:
            return None
        # Extend sliding expiry at most once per hour to avoid excess DB writes.
        if now - _ensure_utc(sess.last_seen_at) >= _SLIDING_UPDATE_INTERVAL:
            sess.last_seen_at = now
            sess.expires_at = now + timedelta(seconds=settings.session_max_age_seconds)
            db.commit()
        return SessionUser(
            user_id=user_row.id,
            username=user_row.username,
            display_name=user_row.display_name,
            avatar_id=user_row.avatar_id,
            timezone=user_row.timezone,
            role=user_row.role,
            terms_version_accepted=user_row.terms_version_accepted,
        )


def _get_serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt=_SESSION_SALT)


def create_session_token(
    display_name: str,
    settings: Settings,
    *,
    avatar_id: str = "avatar-01",
    timezone: str = "UTC",
) -> str:
    """Sign a legacy session payload (non-prod invite-code compatibility)."""
    serializer = _get_serializer(settings)
    return serializer.dumps(
        {
            "display_name": display_name,
            "avatar_id": avatar_id,
            "timezone": timezone,
        }
    )


def read_session_token(token: str, settings: Settings) -> SessionUser | None:
    """Verify a legacy signed session token (non-prod invite-code compatibility)."""
    if not token or settings.app_env.strip().lower() == "prod":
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
    raw_avatar = payload.get("avatar_id")
    avatar_id = (
        raw_avatar.strip()
        if isinstance(raw_avatar, str) and raw_avatar.strip()
        else "avatar-01"
    )
    raw_tz = payload.get("timezone")
    tz = raw_tz.strip() if isinstance(raw_tz, str) and raw_tz.strip() else "UTC"
    return SessionUser(
        display_name=display_name.strip(),
        avatar_id=avatar_id,
        timezone=tz,
    )


def resolve_user_from_cookie(
    raw_token: str,
    settings: Settings,
    db_factory: sessionmaker[Session] | None,
) -> SessionUser | None:
    """Resolve authenticated user from server session first, then legacy non-prod cookie."""
    if not raw_token:
        return None
    if db_factory is not None:
        server_user = lookup_server_session(
            db_factory, raw_token=raw_token, settings=settings
        )
        if server_user is not None:
            return server_user
    return read_session_token(raw_token, settings)


def get_client_ip(request: Request) -> str:
    """Return the direct client IP address from the request connection."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_current_user(request: Request) -> SessionUser:
    """FastAPI dependency returning the authenticated SessionUser or raising 401."""
    settings: Settings = request.app.state.settings
    db_factory: sessionmaker[Session] | None = getattr(
        request.app.state, "db_session_factory", None
    )
    token = request.cookies.get(settings.session_cookie_name, "")
    user = resolve_user_from_cookie(token, settings, db_factory)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user


def require_owner(user: SessionUser) -> SessionUser:
    """Ensure the authenticated user carries the owner role."""
    if user.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner role required.",
        )
    return user


def get_websocket_user(websocket: WebSocket) -> SessionUser | None:
    """Extract and verify the authenticated SessionUser from a WebSocket cookie."""
    settings: Settings = websocket.app.state.settings
    db_factory: sessionmaker[Session] | None = getattr(
        websocket.app.state, "db_session_factory", None
    )
    token = websocket.cookies.get(settings.session_cookie_name, "")
    return resolve_user_from_cookie(token, settings, db_factory)
