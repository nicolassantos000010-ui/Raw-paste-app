-- Schema for the raw paste host.
-- A single table stores each paste plus a hashed deletion token.

CREATE TABLE IF NOT EXISTS pastes (
    -- Public, URL-safe identifier shown in the raw link (e.g. /raw/ABC123).
    id              TEXT PRIMARY KEY,

    -- The raw text content of the paste.
    content         TEXT NOT NULL,

    -- Optional, user-supplied syntax hint (e.g. "lua", "python"). Display only.
    language        TEXT,

    -- SHA-256 hash of the secret deletion token. The plaintext token is only
    -- ever returned to the creator once and is never stored in the clear.
    delete_token_hash TEXT NOT NULL,

    -- Unix timestamp (seconds) when the paste was created.
    created_at      INTEGER NOT NULL,

    -- Unix timestamp (seconds) when the paste expires, or NULL for "never".
    expires_at      INTEGER,

    -- Number of times the raw content has been fetched.
    views           INTEGER NOT NULL DEFAULT 0
);

-- Index to make expiry sweeps cheap.
CREATE INDEX IF NOT EXISTS idx_pastes_expires_at ON pastes (expires_at);
