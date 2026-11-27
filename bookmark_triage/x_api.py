"""Thin X API v2 client for bookmarks. Pagination is assembled here."""

from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

API_ROOT = "https://api.x.com/2"
TWEET_FIELDS = ",".join(
    [
        "created_at",
        "text",
        "public_metrics",
        "entities",
        "article_title",
        "author_id",
        "lang",
        "conversation_id",
        "attachments",
        "note_post",
    ]
)
USER_FIELDS = "username,name"
EXPANSIONS = "author_id,attachments.media_keys,referenced_posts"


class XApiError(Exception):
    def __init__(self, status: int, body: str, reset_at: int | None = None):
        super().__init__(f"X API {status}: {body[:300]}")
        self.status = status
        self.body = body
        self.reset_at = reset_at


def _parse_reset(headers: Any) -> int | None:
    raw = headers.get("x-rate-limit-reset") if headers else None
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def request(
    method: str,
    url: str,
    *,
    token: str | None = None,
    data: dict[str, str] | None = None,
    form: bool = False,
    basic: tuple[str, str] | None = None,
    timeout: int = 30,
) -> dict[str, Any]:
    headers = {"User-Agent": "x-bookmark-triage/1.0"}
    body: bytes | None = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
    if basic:
        user, password = basic
        raw = urllib.parse.quote(user, safe="") + ":" + urllib.parse.quote(password, safe="")
        import base64

        headers["Authorization"] = "Basic " + base64.b64encode(raw.encode("ascii")).decode("ascii")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
            payload = resp.read().decode("utf-8")
            return json.loads(payload) if payload else {}
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        raise XApiError(exc.code, body_text, _parse_reset(exc.headers)) from exc


def request_with_retry(
    method: str,
    url: str,
    *,
    sleeper: Callable[[float], None] = time.sleep,
    now: Callable[[], float] = time.time,
    **kwargs: Any,
) -> dict[str, Any]:
    """Retry once on 429 after x-rate-limit-reset, and once on 5xx."""
    try:
        return request(method, url, **kwargs)
    except XApiError as exc:
        if exc.status == 429:
            wait = 5.0
            if exc.reset_at:
                wait = max(1.0, min(exc.reset_at - now() + 1, 60.0))
            sleeper(wait)
            return request(method, url, **kwargs)
        if 500 <= exc.status <= 599:
            sleeper(2.0)
            return request(method, url, **kwargs)
        raise


def next_token(meta: dict[str, Any] | None) -> str | None:
    if not meta:
        return None
    return meta.get("next_token") or meta.get("pagination_token") or None


def merge_bookmark_pages(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Combine paginated bookmark responses into one payload."""
    posts: list[dict[str, Any]] = []
    seen: set[str] = set()
    users: dict[str, dict[str, Any]] = {}
    media: dict[str, dict[str, Any]] = {}
    ref_posts: dict[str, dict[str, Any]] = {}
    for page in pages:
        for post in page.get("data") or []:
            pid = str(post.get("id") or "")
            if not pid or pid in seen:
                continue
            seen.add(pid)
            posts.append(post)
        includes = page.get("includes") or {}
        for user in includes.get("users") or []:
            users[str(user.get("id"))] = user
        for item in includes.get("media") or []:
            key = str(item.get("media_key") or item.get("id") or "")
            if key:
                media[key] = item
        for post in includes.get("posts") or includes.get("tweets") or []:
            ref_posts[str(post.get("id"))] = post
    includes: dict[str, Any] = {}
    if users:
        includes["users"] = list(users.values())
    if media:
        includes["media"] = list(media.values())
    if ref_posts:
        includes["posts"] = list(ref_posts.values())
    return {"data": posts, "includes": includes, "meta": {"result_count": len(posts)}}


def flatten_bookmarks(payload: dict[str, Any]) -> list[dict[str, Any]]:
    users = {u["id"]: u for u in (payload.get("includes") or {}).get("users") or []}
    items = []
    for post in payload.get("data") or []:
        author = users.get(post.get("author_id") or "", {})
        metrics = post.get("public_metrics") or {}
        note = post.get("note_post") if isinstance(post.get("note_post"), dict) else {}
        url = post.get("url") or f"https://x.com/i/status/{post.get('id')}"
        items.append(
            {
                "id": post.get("id"),
                "url": url,
                "text": post.get("text") or "",
                "note": (note or {}).get("text") or "",
                "created_at": post.get("created_at"),
                "lang": post.get("lang"),
                "author_id": post.get("author_id"),
                "author_username": author.get("username") or "",
                "author_name": author.get("name") or "",
                "likes": metrics.get("like_count") or 0,
                "reposts": metrics.get("repost_count") or 0,
                "replies": metrics.get("reply_count") or 0,
                "impressions": metrics.get("impression_count") or 0,
                "has_media": bool((post.get("attachments") or {}).get("media_keys")),
            }
        )
    return items
