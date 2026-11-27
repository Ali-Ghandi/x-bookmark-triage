"""Authenticated bookmark fetch and delete."""

from __future__ import annotations

from typing import Any, Callable
from urllib.parse import urlencode

from bookmark_triage.oauth import TOKEN_URL
from bookmark_triage.x_api import (
    API_ROOT,
    EXPANSIONS,
    TWEET_FIELDS,
    USER_FIELDS,
    XApiError,
    flatten_bookmarks,
    merge_bookmark_pages,
    next_token,
    request_with_retry,
)


def exchange_token(body: dict[str, str], basic: tuple[str, str] | None = None) -> dict[str, Any]:
    return request_with_retry("POST", TOKEN_URL, data=body, form=True, basic=basic)


def get_me(access_token: str) -> dict[str, Any]:
    url = f"{API_ROOT}/users/me?user.fields=username,name"
    payload = request_with_retry("GET", url, token=access_token)
    return payload.get("data") or payload


def fetch_all_bookmarks(
    access_token: str,
    user_id: str,
    *,
    max_results: int = 100,
    request_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Page through every bookmark. Stops when no next_token is returned."""
    do_request = request_fn or request_with_retry
    pages: list[dict[str, Any]] = []
    token: str | None = None
    while True:
        query = {
            "max_results": str(max_results),
            "tweet.fields": TWEET_FIELDS,
            "user.fields": USER_FIELDS,
            "expansions": EXPANSIONS,
        }
        if token:
            query["pagination_token"] = token
        url = f"{API_ROOT}/users/{user_id}/bookmarks?" + urlencode(query)
        page = do_request("GET", url, token=access_token)
        pages.append(page)
        token = next_token(page.get("meta") or {})
        if not token:
            break
    return merge_bookmark_pages(pages)


def list_bookmarks(access_token: str, user_id: str) -> list[dict[str, Any]]:
    return flatten_bookmarks(fetch_all_bookmarks(access_token, user_id))


def delete_bookmark(access_token: str, user_id: str, tweet_id: str) -> dict[str, Any]:
    url = f"{API_ROOT}/users/{user_id}/bookmarks/{tweet_id}"
    try:
        return request_with_retry("DELETE", url, token=access_token)
    except XApiError as exc:
        # Already gone is a success for triage.
        if exc.status == 404:
            return {"data": {"deleted": True, "already_missing": True}}
        raise

