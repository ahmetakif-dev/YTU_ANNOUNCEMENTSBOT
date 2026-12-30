"""Unit tests for tracker.fetchers.sitemap."""

from __future__ import annotations

from unittest.mock import MagicMock

import requests

from tracker.fetchers.sitemap import SitemapFetcher
from tracker.models import Settings, SourceConfig

SAMPLE_SITEMAP_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://www.anthropic.com/</loc></url>
  <url><loc>https://www.anthropic.com/news</loc></url>
  <url><loc>https://www.anthropic.com/news/</loc></url>
  <url><loc>https://www.anthropic.com/research/</loc></url>
  <url><loc>https://www.anthropic.com/careers/engineer</loc></url>
  <url><loc>https://www.anthropic.com/news/claude-next</loc></url>
  <url><loc>https://www.anthropic.com/news/claude-next</loc></url>
  <url><loc>https://www.anthropic.com/research/interpretability-paper</loc></url>
  <url><loc>https://www.anthropic.com/news/slug-only-fallback</loc></url>
  <url><loc>https://www.anthropic.com/news/already-seen</loc></url>
</urlset>
"""

OG_HTML = """<!doctype html>
<html>
<head>
  <meta property="og:title" content="Introducing Claude Next" />
  <meta property="og:description" content="Our most capable model yet with improved reasoning." />
  <meta property="og:image" content="https://www.anthropic.com/og/claude-next.png" />
  <title>Ignored Title Tag</title>
</head>
<body><p>Body paragraph.</p></body>
</html>
"""

FALLBACK_META_HTML = """<!doctype html>
<html>
<head>
  <title>Interpretability Paper | Anthropic</title>
  <meta name="description" content="Exploring neural network features at scale." />
</head>
<body><p>Short</p></body>
</html>
"""

PARAGRAPH_FALLBACK_HTML = """<!doctype html>
<html>
<head></head>
<body>
  <p>Too short</p>
  <p>This is a sufficiently long first real paragraph used as an excerpt fallback.</p>
</body>
</html>
"""


def _make_response(content: bytes = b"", text: str = "") -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.status_code = 200
    resp.content = content
    resp.text = text
    resp.raise_for_status = MagicMock()
    return resp


def _make_source(url: str | None = "https://www.anthropic.com/sitemap.xml") -> SourceConfig:
    return SourceConfig(
        id="web_anthropic",
        name="Anthropic",
        platform="Web",
        fetcher_type="sitemap",
        url=url,
        url_prefixes=[
            "https://www.anthropic.com/news/",
            "https://www.anthropic.com/research/",
        ],
        icon="🅰️",
    )


def test_first_run_seeding_filters_prefixes_and_skips_article_fetches() -> None:
    """First run seeds matching non-index URLs without fetching individual article pages."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(content=SAMPLE_SITEMAP_XML)
    fetcher = SitemapFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(),
        settings=Settings(),
        seen_ids=set(),
        is_initialized=False,
    )

    assert posts == []
    assert ids == [
        "https://www.anthropic.com/news/claude-next",
        "https://www.anthropic.com/research/interpretability-paper",
        "https://www.anthropic.com/news/slug-only-fallback",
        "https://www.anthropic.com/news/already-seen",
    ]
    # Only the sitemap itself was requested; no article pages fetched
    session.get.assert_called_once()
    assert session.get.call_args.args[0] == "https://www.anthropic.com/sitemap.xml"


def test_incremental_fetch_extracts_og_metadata_and_fallbacks() -> None:
    """Incremental fetch extracts og:title/og:description and falls back cleanly."""
    session = MagicMock(spec=requests.Session)

    def fake_get(url: str, **kwargs: object) -> MagicMock:
        if url.endswith("sitemap.xml"):
            return _make_response(content=SAMPLE_SITEMAP_XML)
        if url.endswith("claude-next"):
            return _make_response(text=OG_HTML)
        if url.endswith("interpretability-paper"):
            return _make_response(text=FALLBACK_META_HTML)
        if url.endswith("slug-only-fallback"):
            return _make_response(text=PARAGRAPH_FALLBACK_HTML)
        raise AssertionError(f"Unexpected URL fetched: {url}")

    session.get.side_effect = fake_get
    fetcher = SitemapFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(),
        settings=Settings(),
        seen_ids={"https://www.anthropic.com/news/already-seen"},
        is_initialized=True,
    )

    assert len(posts) == 3
    assert ids == [p.id for p in posts]

    # 1. og:title, og:description, og:image
    assert posts[0].title == "Introducing Claude Next"
    assert posts[0].excerpt == "Our most capable model yet with improved reasoning."
    assert posts[0].thumbnail_url == "https://www.anthropic.com/og/claude-next.png"

    # 2. <title> and <meta name="description"> fallback
    assert posts[1].title == "Interpretability Paper | Anthropic"
    assert posts[1].excerpt == "Exploring neural network features at scale."
    assert posts[1].thumbnail_url is None

    # 3. Slug title and <p> text fallback
    assert posts[2].title == "Slug Only Fallback"
    assert posts[2].excerpt == "This is a sufficiently long first real paragraph used as an excerpt fallback."


def test_incremental_fetch_handles_article_request_error_with_slug_fallback() -> None:
    """Failed article page fetch falls back to slug title and empty excerpt without crashing."""
    session = MagicMock(spec=requests.Session)

    def fake_get(url: str, **kwargs: object) -> MagicMock:
        if url.endswith("sitemap.xml"):
            return _make_response(content=SAMPLE_SITEMAP_XML)
        raise requests.Timeout("timed out")

    session.get.side_effect = fake_get
    fetcher = SitemapFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(),
        settings=Settings(),
        seen_ids={
            "https://www.anthropic.com/news/already-seen",
            "https://www.anthropic.com/research/interpretability-paper",
            "https://www.anthropic.com/news/slug-only-fallback",
        },
        is_initialized=True,
    )

    assert len(posts) == 1
    assert ids == ["https://www.anthropic.com/news/claude-next"]
    assert posts[0].title == "Claude Next"
    assert posts[0].excerpt == ""


def test_missing_url_returns_empty() -> None:
    """Missing source.url returns empty lists without making HTTP calls."""
    session = MagicMock(spec=requests.Session)
    fetcher = SitemapFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(url=None),
        settings=Settings(),
        seen_ids=set(),
        is_initialized=True,
    )

    assert posts == []
    assert ids == []
    session.get.assert_not_called()
