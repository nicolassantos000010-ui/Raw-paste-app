"""FastAPI application for a simple raw-text paste host.

This service is intentionally plain: it stores text and serves it back as
``text/plain``. It does NOT inspect User-Agent, vary its response by client
type, or attempt to evade any analysis. Same content for everyone.
"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from . import db
from .config import settings
from .ids import hash_token, new_delete_token, new_paste_id, verify_token
from .models import CreatePasteRequest, CreatePasteResponse, PasteMeta

_BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(_BASE_DIR / "templates"))

limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="Raw Paste Host",
    description="A simple, legitimate Pastebin-style raw-text host.",
    version="0.1.0",
)
app.state.limiter = limiter
app.mount("/static", StaticFiles(directory=str(_BASE_DIR / "static")), name="static")


@app.exception_handler(RateLimitExceeded)
async def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded. Please slow down."},
    )


@app.on_event("startup")
def _startup() -> None:
    db.init_db()


def _base_url(request: Request) -> str:
    if settings.base_url:
        return settings.base_url
    # Fall back to the request's own scheme/host.
    return str(request.base_url).rstrip("/")


def _resolve_expiry(expires_in: int | None) -> int | None:
    if not expires_in:  # None or 0 => never expire
        return None
    capped = expires_in
    if settings.max_expiry_seconds > 0:
        capped = min(expires_in, settings.max_expiry_seconds)
    return int(time.time()) + capped


def _create_paste(req: CreatePasteRequest, request: Request) -> CreatePasteResponse:
    content_bytes = len(req.content.encode("utf-8"))
    if content_bytes > settings.max_content_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Content exceeds maximum of {settings.max_content_bytes} bytes.",
        )

    expires_at = _resolve_expiry(req.expires_in)
    token = new_delete_token(settings.token_length)

    # Retry on the astronomically unlikely id collision.
    for _ in range(5):
        paste_id = new_paste_id(settings.id_length)
        if db.get_paste(paste_id) is None:
            break
    else:
        raise HTTPException(status_code=500, detail="Could not allocate a unique id.")

    db.insert_paste(
        paste_id=paste_id,
        content=req.content,
        language=req.language,
        delete_token_hash=hash_token(token),
        expires_at=expires_at,
    )

    base = _base_url(request)
    return CreatePasteResponse(
        id=paste_id,
        raw_url=f"{base}/raw/{paste_id}",
        view_url=f"{base}/p/{paste_id}",
        delete_token=token,
        expires_at=expires_at,
    )


# --------------------------------------------------------------------------- #
# JSON API
# --------------------------------------------------------------------------- #


@app.post("/api/paste", response_model=CreatePasteResponse)
@limiter.limit(settings.create_rate_limit)
def api_create_paste(req: CreatePasteRequest, request: Request) -> CreatePasteResponse:
    return _create_paste(req, request)


@app.get("/api/paste/{paste_id}", response_model=PasteMeta)
@limiter.limit(settings.read_rate_limit)
def api_paste_meta(paste_id: str, request: Request) -> PasteMeta:
    row = db.get_paste(paste_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Paste not found.")
    return PasteMeta(
        id=row["id"],
        language=row["language"],
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        views=row["views"],
        size_bytes=len(row["content"].encode("utf-8")),
    )


@app.delete("/api/paste/{paste_id}")
@limiter.limit(settings.create_rate_limit)
def api_delete_paste(paste_id: str, request: Request, token: str) -> JSONResponse:
    row = db.get_paste(paste_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Paste not found.")
    if not verify_token(token, row["delete_token_hash"]):
        raise HTTPException(status_code=403, detail="Invalid delete token.")
    db.delete_paste(paste_id)
    return JSONResponse({"deleted": True, "id": paste_id})


# --------------------------------------------------------------------------- #
# Raw + HTML views
# --------------------------------------------------------------------------- #


@app.get("/raw/{paste_id}", response_class=PlainTextResponse)
@limiter.limit(settings.read_rate_limit)
def raw_paste(paste_id: str, request: Request) -> PlainTextResponse:
    row = db.get_paste(paste_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Paste not found.")
    db.increment_views(paste_id)
    return PlainTextResponse(row["content"])


@app.get("/p/{paste_id}", response_class=HTMLResponse)
@limiter.limit(settings.read_rate_limit)
def view_paste(paste_id: str, request: Request) -> HTMLResponse:
    row = db.get_paste(paste_id)
    if row is None:
        return templates.TemplateResponse(request, "404.html", status_code=404)
    base = _base_url(request)
    return templates.TemplateResponse(
        request,
        "view.html",
        {
            "paste_id": paste_id,
            "content": row["content"],
            "language": row["language"],
            "created_at": row["created_at"],
            "expires_at": row["expires_at"],
            "views": row["views"],
            "raw_url": f"{base}/raw/{paste_id}",
        },
    )


# --------------------------------------------------------------------------- #
# Frontend (form-based create) + health
# --------------------------------------------------------------------------- #


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html")


@app.post("/new")
@limiter.limit(settings.create_rate_limit)
def create_from_form(
    request: Request,
    content: str = Form(...),
    language: str = Form(default=""),
    expires_in: int = Form(default=0),
) -> RedirectResponse:
    req = CreatePasteRequest(
        content=content,
        language=language or None,
        expires_in=expires_in or None,
    )
    created = _create_paste(req, request)
    # Send the creator to the view page, surfacing the delete token once.
    response = RedirectResponse(
        url=f"/p/{created.id}?token={created.delete_token}", status_code=303
    )
    return response


@app.get("/healthz", response_class=PlainTextResponse)
def healthz() -> PlainTextResponse:
    return PlainTextResponse("ok")
