"""Application configuration loaded from environment variables.

All settings have sensible defaults so the app runs out of the box for local
development. Override them via environment variables in production.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # Path to the SQLite database file.
    database_path: str = os.getenv("DATABASE_PATH", "pastes.db")

    # Maximum size of a single paste, in bytes. Default: 1 MiB.
    max_content_bytes: int = _get_int("MAX_CONTENT_BYTES", 1024 * 1024)

    # Rate limit for paste creation, expressed in slowapi syntax.
    create_rate_limit: str = os.getenv("CREATE_RATE_LIMIT", "30/minute")

    # Rate limit for reads.
    read_rate_limit: str = os.getenv("READ_RATE_LIMIT", "120/minute")

    # Length (in characters) of the public paste id.
    id_length: int = _get_int("PASTE_ID_LENGTH", 8)

    # Length (in characters) of the secret deletion token.
    token_length: int = _get_int("DELETE_TOKEN_LENGTH", 32)

    # Public base URL used when building links returned to clients.
    # Example: https://paste.example.com
    base_url: str = os.getenv("BASE_URL", "").rstrip("/")

    # Maximum lifetime a client may request for a paste, in seconds.
    # Default: 30 days. Set to 0 to disable the cap.
    max_expiry_seconds: int = _get_int("MAX_EXPIRY_SECONDS", 30 * 24 * 3600)


settings = Settings()
