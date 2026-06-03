"""Helpers for generating collision-resistant ids and secret tokens."""

from __future__ import annotations

import hashlib
import secrets

# URL-safe, unambiguous alphabet (no 0/O/1/l/I) for human-friendly paste ids.
_ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def new_paste_id(length: int) -> str:
    return "".join(secrets.choice(_ID_ALPHABET) for _ in range(length))


def new_delete_token(length: int) -> str:
    # token_urlsafe returns ~1.3 chars per byte; slice to the requested length.
    return secrets.token_urlsafe(length)[:length]


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_token(token: str, token_hash: str) -> bool:
    return secrets.compare_digest(hash_token(token), token_hash)
