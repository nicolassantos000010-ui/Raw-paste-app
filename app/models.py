"""Pydantic request/response models."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class CreatePasteRequest(BaseModel):
    content: str = Field(..., min_length=1, description="Raw text to store.")
    language: str | None = Field(
        default=None,
        max_length=32,
        description="Optional display-only syntax hint, e.g. 'lua'.",
    )
    expires_in: int | None = Field(
        default=None,
        ge=0,
        description="Optional lifetime in seconds. 0 or null means never expire.",
    )

    @field_validator("language")
    @classmethod
    def _clean_language(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().lower()
        if v == "":
            return None
        # Restrict to a safe charset; this value is only a display hint.
        if not all(c.isalnum() or c in {"+", "-", "#", "."} for c in v):
            raise ValueError("language contains invalid characters")
        return v


class CreatePasteResponse(BaseModel):
    id: str
    raw_url: str
    view_url: str
    delete_token: str
    expires_at: int | None


class PasteMeta(BaseModel):
    id: str
    language: str | None
    created_at: int
    expires_at: int | None
    views: int
    size_bytes: int
