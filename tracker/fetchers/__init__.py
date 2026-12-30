"""Fetcher registry mapping fetcher_type strings to concrete BaseFetcher classes."""

from __future__ import annotations

import requests

from tracker.fetchers.base import BaseFetcher
from tracker.fetchers.html_selector import HTMLSelectorFetcher
from tracker.fetchers.rss import RSSFetcher
from tracker.fetchers.sitemap import SitemapFetcher
from tracker.fetchers.youtube import YouTubeFetcher

FETCHER_REGISTRY: dict[str, type[BaseFetcher]] = {
    "youtube": YouTubeFetcher,
    "rss": RSSFetcher,
    "sitemap": SitemapFetcher,
    "html_selector": HTMLSelectorFetcher,
}


def get_fetcher(fetcher_type: str, session: requests.Session | None = None) -> BaseFetcher:
    """Instantiate the registered fetcher for the given fetcher_type."""
    key = (fetcher_type or "").strip().lower()
    fetcher_cls = FETCHER_REGISTRY.get(key)
    if fetcher_cls is None:
        raise ValueError(f"Unsupported fetcher_type: {fetcher_type!r}")
    return fetcher_cls(session=session)


__all__ = [
    "BaseFetcher",
    "FETCHER_REGISTRY",
    "HTMLSelectorFetcher",
    "RSSFetcher",
    "SitemapFetcher",
    "YouTubeFetcher",
    "get_fetcher",
]
