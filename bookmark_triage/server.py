"""Local HTTP server: OAuth callback, bookmark API, and the static UI."""

from __future__ import annotations

import json
import posixpath
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from bookmark_triage import config, store
from bookmark_triage.classify import classify_items
from bookmark_triage.client import delete_bookmark, exchange_token, get_me, list_bookmarks
from bookmark_triage.oauth import (
    authorize_url,
    generate_pkce,
    generate_state,
    refresh_request_body,
    token_request_body,
)
from bookmark_triage.x_api import XApiError

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".ico": "image/x-icon",
    ".svg": "image/svg+xml",
}


class App:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or config.DATA_DIR
        store.ensure_dir(self.data_dir)
        self.pending: dict[str, str] = {}  # state -> code_verifier
        self._cache: list[dict[str, Any]] | None = None

    def basic(self) -> tuple[str, str] | None:
        secret = config.client_secret()
        return (config.client_id(), secret) if secret else None

    def access_token(self) -> str | None:
        token = store.load_token(self.data_dir)
        return token.get("access_token")

    def refresh_if_needed(self, exc: XApiError) -> bool:
        if exc.status != 401:
            return False
        token = store.load_token(self.data_dir)
        refresh = token.get("refresh_token")
        if not refresh:
            return False
        body = refresh_request_body(client_id=config.client_id(), refresh_token=refresh)
        fresh = exchange_token(body, basic=self.basic())
        store.save_token(self.data_dir, fresh)
        return True

    def authed(self, fn, *args, **kwargs):
        token = self.access_token()
        if not token:
            raise PermissionError("not signed in")
        try:
            return fn(token, *args, **kwargs)
        except XApiError as exc:
            if self.refresh_if_needed(exc):
                token = self.access_token()
                return fn(token, *args, **kwargs)
            raise


class Handler(SimpleHTTPRequestHandler):
    app: App

    def log_message(self, fmt: str, *args: Any) -> None:
        # Keep request logs short and never print query strings (they may contain codes).
        sys_stderr = __import__("sys").stderr
        path = self.path.split("?", 1)[0]
        sys_stderr.write("%s %s %s\n" % (self.address_string(), self.command, path))

    def _json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _redirect(self, location: str) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _html_error(self, status: int, message: str) -> None:
        body = f"<!doctype html><meta charset=utf-8><title>Error</title><p>{message}</p>".encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 1_000_000:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}

        if path in ("/", "/index.html"):
            return self._serve_file(STATIC_DIR / "index.html")
        if path.startswith("/static/"):
            return self._serve_static(path[len("/static/") :])
        if path == "/login":
            return self._login()
        if path == "/callback":
            return self._callback(query)
        if path == "/logout":
            store.clear_token(self.app.data_dir)
            self.app._cache = None
            return self._redirect("/")
        if path == "/api/session":
            return self._session()
        if path == "/api/bookmarks":
            return self._bookmarks(refresh=query.get("refresh") == "1")
        if path == "/api/read-state":
            ids = sorted(store.load_read_ids(self.app.data_dir))
            return self._json(200, {"read_ids": ids})
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/read-state":
            body = self._read_json()
            ids = {str(i) for i in (body.get("read_ids") or [])}
            store.save_read_ids(self.app.data_dir, ids)
            return self._json(200, {"ok": True, "read_ids": sorted(ids)})
        if path.startswith("/api/bookmarks/") and path.endswith("/delete"):
            tweet_id = path[len("/api/bookmarks/") : -len("/delete")]
            return self._delete(tweet_id)
        self._json(404, {"error": "not found"})

    def _serve_static(self, rel: str) -> None:
        rel = posixpath.normpath(rel).lstrip("/")
        if rel.startswith(".."):
            return self._json(403, {"error": "forbidden"})
        self._serve_file(STATIC_DIR / rel)

    def _serve_file(self, path: Path) -> None:
        if not path.is_file() or STATIC_DIR.resolve() not in path.resolve().parents and path.resolve().parent != STATIC_DIR.resolve():
            # index.html lives in STATIC_DIR
            if path.resolve().parent != STATIC_DIR.resolve() and STATIC_DIR.resolve() not in path.resolve().parents:
                return self._json(404, {"error": "not found"})
        if not path.is_file():
            return self._json(404, {"error": "not found"})
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _login(self) -> None:
        cid = config.client_id()
        if not cid or cid == "your_client_id_here":
            return self._html_error(
                500,
                "Set X_CLIENT_ID in a .env file first. See .env.example.",
            )
        state = generate_state()
        verifier, challenge = generate_pkce()
        self.app.pending[state] = verifier
        url = authorize_url(cid, config.redirect_uri(), state, challenge)
        self._redirect(url)

    def _callback(self, query: dict[str, str]) -> None:
        if query.get("error"):
            return self._html_error(400, "X returned an error: " + (query.get("error_description") or query.get("error") or "unknown"))
        state = query.get("state") or ""
        code = query.get("code") or ""
        verifier = self.app.pending.pop(state, None)
        if not verifier or not code:
            return self._html_error(400, "Invalid or expired sign-in. Try again from the start.")
        body = token_request_body(
            client_id=config.client_id(),
            redirect_uri=config.redirect_uri(),
            code=code,
            code_verifier=verifier,
        )
        try:
            token = exchange_token(body, basic=self.app.basic())
        except XApiError as exc:
            return self._html_error(exc.status, "Could not finish sign-in. Check the Client ID and callback URL.")
        store.save_token(self.app.data_dir, token)
        self.app._cache = None
        self._redirect("/")

    def _session(self) -> None:
        if not self.app.access_token():
            return self._json(200, {"signed_in": False})
        try:
            me = self.app.authed(get_me)
        except PermissionError:
            return self._json(200, {"signed_in": False})
        except XApiError as exc:
            if exc.status in (401, 403):
                store.clear_token(self.app.data_dir)
                return self._json(200, {"signed_in": False})
            return self._json(exc.status, {"error": "x_api", "status": exc.status})
        return self._json(
            200,
            {
                "signed_in": True,
                "user": {
                    "id": me.get("id"),
                    "username": me.get("username"),
                    "name": me.get("name"),
                },
            },
        )

    def _bookmarks(self, refresh: bool = False) -> None:
        if not self.app.access_token():
            return self._json(401, {"error": "not_signed_in"})
        if self.app._cache is not None and not refresh:
            items = self.app._cache
        else:
            try:
                me = self.app.authed(get_me)
                user_id = me.get("id")
                items = self.app.authed(list_bookmarks, user_id)
            except PermissionError:
                return self._json(401, {"error": "not_signed_in"})
            except XApiError as exc:
                return self._json(exc.status, {"error": "x_api", "status": exc.status, "detail": exc.body[:300]})
            self.app._cache = items
        labelled = classify_items(items)
        read_ids = store.load_read_ids(self.app.data_dir)
        for item in labelled:
            item["read"] = item.get("id") in read_ids
        return self._json(200, {"bookmarks": labelled, "count": len(labelled)})

    def _delete(self, tweet_id: str) -> None:
        if not tweet_id.isdigit():
            return self._json(400, {"error": "bad_id"})
        if not self.app.access_token():
            return self._json(401, {"error": "not_signed_in"})
        try:
            me = self.app.authed(get_me)
            result = self.app.authed(delete_bookmark, me.get("id"), tweet_id)
        except PermissionError:
            return self._json(401, {"error": "not_signed_in"})
        except XApiError as exc:
            return self._json(exc.status, {"error": "x_api", "status": exc.status, "detail": exc.body[:300]})
        if self.app._cache is not None:
            self.app._cache = [b for b in self.app._cache if str(b.get("id")) != tweet_id]
        ids = store.load_read_ids(self.app.data_dir)
        if tweet_id in ids:
            ids.discard(tweet_id)
            store.save_read_ids(self.app.data_dir, ids)
        return self._json(200, {"ok": True, "result": result})


def make_server(host: str = "127.0.0.1", port: int | None = None, data_dir: Path | None = None) -> ThreadingHTTPServer:
    app = App(data_dir=data_dir)
    handler = type("BoundHandler", (Handler,), {"app": app})
    httpd = ThreadingHTTPServer((host, port or config.port()), handler)
    return httpd
