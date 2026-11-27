"""Lightweight topic labels from a post's text, language, and author."""

from __future__ import annotations

import re
from collections import defaultdict

Rule = tuple[str, re.Pattern[str]]

# First matching rule wins. Keep this generic; do not special-case one user.
_RULES: list[Rule] = [
    ("Adult", re.compile(
        r"\b(nsfw|onlyfans|fansly|porn|xxx|hentai|boob|pussy|cock|cum\b|"
        r"anal|creampie|cuckold|hotwife|blowjob|orgasm|dildo|masturbat|"
        r"gooner|brazzers)\b|پورن|سکس|جنده|کاکولد|هاتوایف",
        re.I,
    )),
    ("Crypto / trading", re.compile(
        r"\b(bitcoin|btc|ethereum|eth\b|solana|crypto|defi|perp|funding rate|"
        r"hyperliquid|on-chain|wallet|usdt|usdc)\b",
        re.I,
    )),
    ("Dev / AI", re.compile(
        r"\b(github|python|javascript|typescript|api|llm|openai|claude|"
        r"chatgpt|cursor|copilot|prompt|refactor|pull request|linux|"
        r"forward deployed)\b|برنامه\s*نویس",
        re.I,
    )),
    ("Space", re.compile(r"\b(spacex|starship|nasa|rocket|orbits?|falcon)\b", re.I)),
    ("Gaming", re.compile(r"\b(gta|steam|playstation|xbox|nintendo|game pass|esports)\b", re.I)),
    ("Macro / markets", re.compile(
        r"\b(fed\b|interest rate|inflation|treasury|oil price|gdp|recession)\b",
        re.I,
    )),
    ("Iran / news", re.compile(
        r"\b(tehran|iran|irgc|khamenei|rials?|nobitex)\b|تهران|ایران|خامنه‌ای",
        re.I,
    )),
]


def classify_text(text: str, lang: str | None = None) -> str:
    blob = text or ""
    for topic, pattern in _RULES:
        if pattern.search(blob):
            return topic
    if lang == "fa":
        return "Iran / news"
    return "Other"


def classify_items(items: list[dict]) -> list[dict]:
    """Add a `topic` field to each bookmark dict."""
    out = []
    for item in items:
        labelled = dict(item)
        text_parts = [
            item.get("text") or "",
            item.get("note") or "",
            item.get("author_name") or "",
            item.get("author_username") or "",
        ]
        labelled["topic"] = classify_text(" \n ".join(text_parts), item.get("lang"))
        out.append(labelled)
    return out


def group_by(items: list[dict], key: str) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        grouped[str(item.get(key) or "Other")].append(item)
    return dict(grouped)
