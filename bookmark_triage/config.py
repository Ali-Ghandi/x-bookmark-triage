"""Load config from the process environment and an optional .env file."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("X_TRIAGE_DATA_DIR", ROOT / ".data"))
DEFAULT_PORT = 8787
DEFAULT_REDIRECT = "http://127.0.0.1:8787/callback"
SCOPES = "bookmark.read bookmark.write tweet.read users.read offline.access"


def load_dotenv(path: Path | None = None) -> dict[str, str]:
    """Parse a KEY=VALUE .env file. Existing environment variables win."""
    path = path or ROOT / ".env"
    loaded: dict[str, str] = {}
    if not path.is_file():
        return loaded
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        loaded[key] = value
        os.environ.setdefault(key, value)
    return loaded


def client_id() -> str:
    return os.environ.get("X_CLIENT_ID", "").strip()


def client_secret() -> str:
    # Optional. Public PKCE clients should leave this empty.
    return os.environ.get("X_CLIENT_SECRET", "").strip()


def redirect_uri() -> str:
    return os.environ.get("OAUTH_REDIRECT_URI", DEFAULT_REDIRECT).strip() or DEFAULT_REDIRECT


def port() -> int:
    raw = os.environ.get("PORT", "").strip()
    return int(raw) if raw else DEFAULT_PORT
