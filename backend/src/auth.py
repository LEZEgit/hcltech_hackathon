import secrets

from fastapi import Header, HTTPException

from src.config import get_settings


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """If APP_API_KEY is set, requests must send it in the X-API-Key header."""
    expected = get_settings().app_api_key
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")
