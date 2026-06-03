"""End-to-end tests for the paste API using FastAPI's TestClient."""

from __future__ import annotations

import importlib
import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # Point the app at a throwaway database and reload modules so the new
    # settings take effect.
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("MAX_CONTENT_BYTES", "1000")
    # Disable rate limits during tests so rapid calls don't trip 429s.
    monkeypatch.setenv("CREATE_RATE_LIMIT", "10000/minute")
    monkeypatch.setenv("READ_RATE_LIMIT", "10000/minute")

    import app.config as config

    importlib.reload(config)
    import app.db as db

    importlib.reload(db)
    import app.main as main

    importlib.reload(main)

    with TestClient(main.app) as c:
        yield c


def test_create_and_fetch_raw(client):
    resp = client.post("/api/paste", json={"content": "hello world"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"]
    assert data["raw_url"].endswith("/raw/" + data["id"])
    assert data["delete_token"]

    raw = client.get(f"/raw/{data['id']}")
    assert raw.status_code == 200
    assert raw.text == "hello world"
    assert raw.headers["content-type"].startswith("text/plain")


def test_unicode_and_special_chars_roundtrip(client):
    content = "print('héllo') -- ☃ Φ Ж あ ∑\n\ttab\tand newline"
    resp = client.post("/api/paste", json={"content": content})
    pid = resp.json()["id"]
    raw = client.get(f"/raw/{pid}")
    assert raw.text == content


def test_views_increment(client):
    pid = client.post("/api/paste", json={"content": "x"}).json()["id"]
    client.get(f"/raw/{pid}")
    client.get(f"/raw/{pid}")
    meta = client.get(f"/api/paste/{pid}").json()
    assert meta["views"] == 2


def test_missing_paste_returns_404(client):
    assert client.get("/raw/doesnotexist").status_code == 404
    assert client.get("/api/paste/doesnotexist").status_code == 404


def test_content_too_large_rejected(client):
    big = "a" * 1001  # MAX_CONTENT_BYTES is 1000 in the fixture
    resp = client.post("/api/paste", json={"content": big})
    assert resp.status_code == 413


def test_empty_content_rejected(client):
    resp = client.post("/api/paste", json={"content": ""})
    assert resp.status_code == 422


def test_delete_requires_valid_token(client):
    created = client.post("/api/paste", json={"content": "secret"}).json()
    pid = created["id"]
    token = created["delete_token"]

    bad = client.request("DELETE", f"/api/paste/{pid}", params={"token": "wrong"})
    assert bad.status_code == 403
    assert client.get(f"/raw/{pid}").status_code == 200

    ok = client.request("DELETE", f"/api/paste/{pid}", params={"token": token})
    assert ok.status_code == 200
    assert client.get(f"/raw/{pid}").status_code == 404


def test_expiry(client):
    created = client.post("/api/paste", json={"content": "temp", "expires_in": 1}).json()
    pid = created["id"]
    assert client.get(f"/raw/{pid}").status_code == 200
    time.sleep(1.2)
    assert client.get(f"/raw/{pid}").status_code == 404


def test_language_validation(client):
    ok = client.post("/api/paste", json={"content": "x", "language": "Lua"})
    assert ok.status_code == 200
    assert ok.json()["id"]
    bad = client.post("/api/paste", json={"content": "x", "language": "lua;DROP"})
    assert bad.status_code == 422


def test_html_view_and_form_flow(client):
    # Create through the HTML form endpoint.
    resp = client.post(
        "/new",
        data={"content": "from form", "language": "text", "expires_in": "0"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    location = resp.headers["location"]
    assert location.startswith("/p/")

    view = client.get(location)
    assert view.status_code == 200
    assert "from form" in view.text


def test_healthz(client):
    assert client.get("/healthz").text == "ok"
