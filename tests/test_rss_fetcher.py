"""Unit tests for tracker.fetchers.rss."""

from __future__ import annotations

from unittest.mock import MagicMock

import requests

from tracker.fetchers.rss import RSSFetcher
from tracker.models import Settings, SourceConfig

SAMPLE_RSS_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
  <channel>
    <title>OpenAI News</title>
    <item>
      <guid>post-3</guid>
      <title>Introducing GPT-Next &amp; Tools</title>
      <link>https://openai.com/news/gpt-next</link>
      <description><![CDATA[<p>Hello <b>world</b>!   This is a &amp; long description with HTML tags that should be stripped cleanly and truncated when needed.</p>]]></description>
      <pubDate>Wed, 03 May 2026 10:00:00 GMT</pubDate>
      <media:thumbnail url="https://openai.com/img/gpt-next.png"/>
    </item>
    <item>
      <guid>post-2</guid>
      <title>Safety Update</title>
      <link>https://openai.com/news/safety-update</link>
      <description>&lt;div&gt;Short summary&lt;/div&gt;</description>
      <pubDate>Tue, 02 May 2026 10:00:00 GMT</pubDate>
      <enclosure url="https://openai.com/img/safety.jpg" type="image/jpeg"/>
    </item>
    <item>
      <guid>post-1</guid>
      <title>Already Seen</title>
      <link>https://openai.com/news/old</link>
      <description>Old content</description>
    </item>
  </channel>
</rss>
"""

SAMPLE_ATOM_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Atom Blog</title>
  <entry>
    <id>urn:uuid:atom-2</id>
    <title>Atom Post Two</title>
    <link rel="self" href="https://example.com/atom/2.xml"/>
    <link rel="alternate" href="https://example.com/posts/2"/>
    <summary type="html">&lt;p&gt;Second &lt;em&gt;atom&lt;/em&gt; entry.&lt;/p&gt;</summary>
    <published>2026-05-02T09:00:00Z</published>
  </entry>
  <entry>
    <id>urn:uuid:atom-1</id>
    <title>Atom Post One</title>
    <link rel="alternate" href="https://example.com/posts/1"/>
    <content>&lt;p&gt;First atom entry.&lt;/p&gt;</content>
    <updated>2026-05-01T09:00:00Z</updated>
  </entry>
</feed>
"""


def _make_response(content: bytes) -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.status_code = 200
    resp.content = content
    resp.raise_for_status = MagicMock()
    return resp


def _make_source(url: str | None = "https://openai.com/news/rss.xml") -> SourceConfig:
    return SourceConfig(
        id="web_openai",
        name="OpenAI",
        platform="Web",
        fetcher_type="rss",
        url=url,
        icon="🤖",
    )


def test_missing_url_returns_empty() -> None:
    """Missing source.url returns empty results without making HTTP calls."""
    session = MagicMock(spec=requests.Session)
    fetcher = RSSFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(url=None),
        settings=Settings(),
        seen_ids=set(),
        is_initialized=True,
    )

    assert posts == []
    assert ids == []
    session.get.assert_not_called()


def test_rss_first_run_seeding() -> None:
    """First run seeds RSS IDs oldest-first without creating Post objects."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(SAMPLE_RSS_XML)
    fetcher = RSSFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(),
        settings=Settings(),
        seen_ids=set(),
        is_initialized=False,
    )

    assert posts == []
    assert ids == ["post-1", "post-2", "post-3"]


def test_rss_incremental_fetch_html_stripping_and_truncation() -> None:
    """RSS incremental fetch strips HTML, truncates excerpts, and returns oldest-first."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(SAMPLE_RSS_XML)
    fetcher = RSSFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(),
        settings=Settings(excerpt_max_length=45),
        seen_ids={"post-1"},
        is_initialized=True,
    )

    assert [p.id for p in posts] == ["post-2", "post-3"]
    assert ids == ["post-2", "post-3"]

    assert posts[0].title == "Safety Update"
    assert posts[0].excerpt == "Short summary"
    assert posts[0].thumbnail_url == "https://openai.com/img/safety.jpg"
    assert posts[0].platform_icon == "🌐"

    assert posts[1].title == "Introducing GPT-Next & Tools"
    assert "<p>" not in posts[1].excerpt
    assert "<b>" not in posts[1].excerpt
    assert len(posts[1].excerpt) <= 45
    assert posts[1].excerpt.endswith("...")
    assert posts[1].thumbnail_url == "https://openai.com/img/gpt-next.png"


def test_atom_parsing_and_incremental_fetch() -> None:
    """RSSFetcher parses Atom feeds, preferring rel='alternate' links and stripping HTML."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(SAMPLE_ATOM_XML)
    fetcher = RSSFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source("https://example.com/atom.xml"),
        settings=Settings(),
        seen_ids={"urn:uuid:atom-1"},
        is_initialized=True,
    )

    assert len(posts) == 1
    assert ids == ["urn:uuid:atom-2"]
    post = posts[0]
    assert post.id == "urn:uuid:atom-2"
    assert post.title == "Atom Post Two"
    assert post.url == "https://example.com/posts/2"
    assert post.excerpt == "Second atom entry."
    assert post.published_at == "2026-05-02T09:00:00Z"
