# raw-paste-host

A small, **legitimate** raw-text paste host in the spirit of Pastebin. You post
text, you get a short link, and the link serves the text back as
`text/plain` — the same content for every client.

It is deliberately simple and transparent:

- No User-Agent sniffing, no client cloaking, no "different response for
  different visitors."
- No anti-debug / anti-analysis / VPN-blocking behaviour.
- Just store text and serve it back.

## Features

- `POST /api/paste` — create a paste (JSON), returns a raw URL + one-time delete token.
- `GET /raw/{id}` — fetch the raw content (`text/plain`).
- `GET /p/{id}` — human-friendly HTML view with copy/raw buttons.
- `DELETE /api/paste/{id}?token=...` — delete a paste with its secret token.
- `GET /api/paste/{id}` — paste metadata (size, views, expiry).
- Optional expiry (1h / 1d / 1w / 30d, capped server-side).
- Per-IP rate limiting, max content size, input validation/sanitization.
- SQLite storage, zero external services required.

## Tech stack

- [FastAPI](https://fastapi.tiangolo.com/) + [Uvicorn](https://www.uvicorn.org/)
- SQLite (standard library `sqlite3`)
- [slowapi](https://github.com/laurentS/slowapi) for rate limiting
- Jinja2 templates + vanilla HTML/CSS/JS frontend

## Quick start (local)

```bash
# Python 3.10+
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

Run the tests:

```bash
pytest
```

Lint / format:

```bash
ruff check .
ruff format .
```

## API usage

Create a paste:

```bash
curl -X POST http://127.0.0.1:8000/api/paste \
  -H "Content-Type: application/json" \
  -d '{"content":"print(\"hello\")","language":"lua","expires_in":3600}'
```

Response:

```json
{
  "id": "Ab3Kx9Qf",
  "raw_url": "http://127.0.0.1:8000/raw/Ab3Kx9Qf",
  "view_url": "http://127.0.0.1:8000/p/Ab3Kx9Qf",
  "delete_token": "x7c1...the-only-time-you-see-this",
  "expires_at": 1764800000
}
```

Fetch the raw text:

```bash
curl http://127.0.0.1:8000/raw/Ab3Kx9Qf
```

Delete it:

```bash
curl -X DELETE "http://127.0.0.1:8000/api/paste/Ab3Kx9Qf?token=THE_DELETE_TOKEN"
```

## Configuration

All settings have defaults and are overridable via environment variables:

| Variable              | Default        | Description                                   |
| --------------------- | -------------- | --------------------------------------------- |
| `DATABASE_PATH`       | `pastes.db`    | SQLite file path.                             |
| `MAX_CONTENT_BYTES`   | `1048576`      | Max paste size in bytes (1 MiB).              |
| `CREATE_RATE_LIMIT`   | `30/minute`    | Rate limit for creates/deletes (per IP).      |
| `READ_RATE_LIMIT`     | `120/minute`   | Rate limit for reads (per IP).                |
| `PASTE_ID_LENGTH`     | `8`            | Length of the public paste id.                |
| `DELETE_TOKEN_LENGTH` | `32`           | Length of the secret delete token.            |
| `BASE_URL`            | _(empty)_      | Public base URL used in returned links.       |
| `MAX_EXPIRY_SECONDS`  | `2592000`      | Max allowed expiry (30 days); `0` disables.   |

## Deployment

### Docker

```bash
docker build -t raw-paste-host .
docker run -p 8000:8000 -v paste-data:/data \
  -e BASE_URL=https://paste.example.com \
  raw-paste-host
```

The SQLite database lives in the `/data` volume so it survives restarts.

### Railway / Render / Fly.io

These platforms can build the included `Dockerfile` directly:

1. Create a new service from this repo.
2. Set `BASE_URL` to your public URL and attach a persistent volume mounted at
   `/data` (set `DATABASE_PATH=/data/pastes.db`).
3. The container listens on `$PORT` 8000 by default; map it to the platform's
   port if required (e.g. on Render set the start command to
   `uvicorn app.main:app --host 0.0.0.0 --port $PORT`).

### Bare VPS (systemd)

```bash
pip install -e .
# /etc/systemd/system/raw-paste-host.service
# ExecStart=/path/to/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
sudo systemctl enable --now raw-paste-host
```

Put it behind nginx/Caddy for TLS and you're done.

## Project layout

```
app/
  main.py        # FastAPI routes
  db.py          # SQLite persistence
  config.py      # env-driven settings
  ids.py         # id + delete-token generation/hashing
  models.py      # pydantic request/response models
  templates/     # Jinja2 HTML
  static/        # CSS + JS
schema.sql       # database schema
tests/           # pytest suite
Dockerfile
```

## License

MIT — see [LICENSE](LICENSE).
