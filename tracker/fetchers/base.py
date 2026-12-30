"""Base fetcher interface and shared text/HTTP helpers."""

from __future__ import annotations

import html
from abc import ABC, abstractmethod

import requests

from tracker.models import Post, Settings, SourceConfig

DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,tr;q=0.8",
}


def clean_text(text: str | None) -> str:
    """Unescape HTML entities and collapse whitespace into single spaces."""
    if not text:
        return ""
    unescaped = html.unescape(text)
    return " ".join(unescaped.split())


def truncate_excerpt(text: str | None, max_length: int) -> str:
    """Clean text and truncate cleanly to at most max_length characters."""
    cleaned = clean_text(text)
    if not cleaned or max_length <= 0:
        return ""
    if len(cleaned) <= max_length:
        return cleaned
    if max_length <= 3:
        return cleaned[:max_length]

    limit = max_length - 3
    truncated = cleaned[:limit]
    last_space = truncated.rfind(" ")
    if last_space > int(limit * 0.6):
        truncated = truncated[:last_space]
    return truncated.rstrip() + "..."


class BaseFetcher(ABC):
    """Abstract base class for source fetchers."""

    def __init__(self, session: requests.Session | None = None) -> None:
        self.session = session or requests.Session()

    @abstractmethod
    def fetch(
        self,
        source: SourceConfig,
        settings: Settings,
        seen_ids: set[str],
        is_initialized: bool,
    ) -> tuple[list[Post], list[str]]:
        """Fetch updates for a source.

        Returns:
            A tuple of (new_posts_to_notify, all_ids_to_mark_seen).
        """
