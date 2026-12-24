from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import Cookie, HTTPException, Request, status

from app.core.config import get_settings

SESSION_COOKIE_NAME = "lectio_session"
SESSION_TTL_SECONDS = 30 * 24 * 60 * 60  # 30 days


def is_auth_enabled() -> bool:
    return bool(get_settings().lectio_access_password.strip())


def verify_password(candidate: str) -> bool:
    expected = get_settings().lectio_access_password.strip()
    if not expected:
        return True
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def create_session_token() -> str:
    secret = get_settings().lectio_session_secret.encode("utf-8")
    expires_at = str(int(time.time()) + SESSION_TTL_SECONDS)
    sig = hmac.new(secret, expires_at.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{expires_at}.{sig}"


def verify_session_token(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    expires_str, sig = token.split(".", 1)
    if not expires_str.isdigit():
        return False
    if int(expires_str) < int(time.time()):
        return False
    secret = get_settings().lectio_session_secret.encode("utf-8")
    expected = hmac.new(secret, expires_str.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def require_auth(
    request: Request,
    lectio_session: str | None = Cookie(default=None),
) -> None:
    if not is_auth_enabled():
        return
    if verify_session_token(lectio_session):
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
    )
