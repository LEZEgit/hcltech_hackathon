import secrets

from fastapi import Header, HTTPException

from src.config import get_settings


def _matches(given: str | None, expected: str) -> bool:
    # Bytes, because compare_digest rejects non-ASCII strings. Constant time, so response
    # times don't reveal how much of a guess was right.
    return secrets.compare_digest((given or "").encode(), expected.encode())


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """If APP_API_KEY is set, requests must send it in the X-API-Key header."""
    expected = get_settings().app_api_key
    if expected and not _matches(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


def require_admin(x_admin_passcode: str | None = Header(default=None)) -> None:
    """Fails closed: without ADMIN_PASSCODE configured, nobody is an admin."""
    expected = get_settings().admin_passcode
    if not expected:
        raise HTTPException(status_code=403, detail="Document management is turned off.")
    if not _matches(x_admin_passcode, expected):
        raise HTTPException(status_code=401, detail="Wrong passcode.")
