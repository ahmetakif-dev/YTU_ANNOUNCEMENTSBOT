"""Unit tests for tracker.fetchers.youtube."""

from __future__ import annotations

from unittest.mock import MagicMock

import requests

from tracker.fetchers.youtube import YouTubeFetcher
from tracker.models import Settings, SourceConfig

SAMPLE_ATOM_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015"
      xmlns:media="http://search.yahoo.com/mrss/"
      xmlns="http://www.w3.org/2005/Atom">
  <title>Test Channel</title>
  <entry>
    <id>yt:video:vid_newest_normal</id>
    <yt:videoId>vid_newest_normal</yt:videoId>
    <title>Newest Deep Dive</title>
    <link rel="alternate" href="https://www.youtube.com/watch?v=vid_newest_normal"/>
    <published>2026-05-03T12:00:00+00:00</published>
    <media:group>
      <media:description>Full breakdown of the latest model architecture.</media:description>
      <media:thumbnail url="https://i.ytimg.com/vi/vid_newest_normal/hqdefault.jpg"/>
    </media:group>
  </entry>
  <entry>
    <id>yt:video:vid_short_head</id>
    <yt:videoId>vid_short_head</yt:videoId>
    <title>Quick Update Without Tag</title>
    <link rel="alternate" href="https://www.youtube.com/watch?v=vid_short_head"/>
    <published>2026-05-02T12:00:00+00:00</published>
    <media:group>
      <media:description>Short vertical clip without hashtag.</media:description>
    </media:group>
  </entry>
  <entry>
    <id>yt:video:vid_short_tag</id>
    <yt:videoId>vid_short_tag</yt:videoId>
    <title>Cool Trick #Shorts</title>
    <link rel="alternate" href="https://www.youtube.com/watch?v=vid_short_tag"/>
    <published>2026-05-01T15:00:00+00:00</published>
    <media:group>
      <media:description>Demo clip</media:description>
    </media:group>
  </entry>
  <entry>
    <id>yt:video:vid_older_normal</id>
    <title>Older Tutorial</title>
    <published>2026-05-01T10:00:00+00:00</published>
    <media:group>
      <media:description>Step by step guide.</media:description>
    </media:group>
  </entry>
  <entry>
    <id>yt:video:vid_seen</id>
    <yt:videoId>vid_seen</yt:videoId>
    <title>Already Seen Video</title>
    <link rel="alternate" href="https://www.youtube.com/watch?v=vid_seen"/>
    <published>2026-04-30T10:00:00+00:00</published>
  </entry>
</feed>
"""


def _make_response(status_code: int = 200, content: bytes = b"") -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.content = content
    resp.raise_for_status = MagicMock()
    return resp


def _make_source(channel_id: str | None = "UC12345") -> SourceConfig:
    return SourceConfig(
        id="yt_test",
        name="Test Creator",
        platform="YouTube",
        fetcher_type="youtube",
        channel_id=channel_id,
        icon="🚀",
    )


def test_missing_channel_id_skipped_without_error() -> None:
    """Source without channel_id returns empty lists and makes no HTTP calls."""
    session = MagicMock(spec=requests.Session)
    fetcher = YouTubeFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(channel_id=None),
        settings=Settings(),
        seen_ids=set(),
        is_initialized=True,
    )

    assert posts == []
    assert ids == []
    session.get.assert_not_called()
    session.head.assert_not_called()


def test_first_run_seeding_skips_shorts_head_requests() -> None:
    """First run seeds all video IDs oldest-first without notifications or HEAD requests."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(200, SAMPLE_ATOM_XML)

    fetcher = YouTubeFetcher(session=session)
    posts, ids = fetcher.fetch(
        source=_make_source(),
        settings=Settings(exclude_youtube_shorts=True),
        seen_ids=set(),
        is_initialized=False,
    )

    assert posts == []
    assert ids == [
        "vid_seen",
        "vid_older_normal",
        "vid_short_tag",
        "vid_short_head",
        "vid_newest_normal",
    ]
    session.get.assert_called_once()
    session.head.assert_not_called()


def test_incremental_fetch_filters_shorts_and_orders_oldest_first() -> None:
    """Incremental fetch filters #shorts and HTTP 200 Shorts, keeps HTTP 303 videos oldest-first."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(200, SAMPLE_ATOM_XML)

    def fake_head(url: str, **kwargs: object) -> MagicMock:
        assert kwargs.get("allow_redirects") is False
        if "vid_short_head" in url:
            return _make_response(200)
        return _make_response(303)

    session.head.side_effect = fake_head

    fetcher = YouTubeFetcher(session=session)
    posts, ids_to_mark = fetcher.fetch(
        source=_make_source(),
        settings=Settings(exclude_youtube_shorts=True),
        seen_ids={"vid_seen"},
        is_initialized=True,
    )

    # Normal videos kept in oldest-first order
    assert [p.id for p in posts] == ["vid_older_normal", "vid_newest_normal"]
    assert posts[0].url == "https://www.youtube.com/watch?v=vid_older_normal"
    assert posts[0].title == "Older Tutorial"
    assert posts[0].platform == "YouTube"
    assert posts[0].platform_icon == "▶️"
    assert posts[0].source_icon == "🚀"
    assert posts[1].thumbnail_url == "https://i.ytimg.com/vi/vid_newest_normal/hqdefault.jpg"
    assert posts[1].published_at == "2026-05-03T12:00:00+00:00"

    # Both normal videos and skipped Shorts are marked seen
    assert ids_to_mark == [
        "vid_older_normal",
        "vid_short_tag",
        "vid_short_head",
        "vid_newest_normal",
    ]

    # vid_short_tag was caught by #shorts tag, so HEAD was only called for the other 3 unseen videos
    head_urls = [call.args[0] for call in session.head.call_args_list]
    assert len(head_urls) == 3
    assert all("vid_short_tag" not in u for u in head_urls)


def test_shorts_head_network_error_defaults_to_keeping_video() -> None:
    """Network error during Shorts HEAD check falls back to treating the video as normal."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(200, SAMPLE_ATOM_XML)
    session.head.side_effect = requests.ConnectionError("timeout")

    fetcher = YouTubeFetcher(session=session)
    posts, _ = fetcher.fetch(
        source=_make_source(),
        settings=Settings(exclude_youtube_shorts=True),
        seen_ids={"vid_seen", "vid_short_tag", "vid_older_normal", "vid_newest_normal"},
        is_initialized=True,
    )

    assert [p.id for p in posts] == ["vid_short_head"]


def test_exclude_youtube_shorts_false_keeps_all_unseen_without_head() -> None:
    """When exclude_youtube_shorts is False, #shorts are kept and no HEAD calls are made."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(200, SAMPLE_ATOM_XML)

    fetcher = YouTubeFetcher(session=session)
    posts, ids_to_mark = fetcher.fetch(
        source=_make_source(),
        settings=Settings(exclude_youtube_shorts=False, max_new_posts_per_source=2),
        seen_ids={"vid_seen"},
        is_initialized=True,
    )

    session.head.assert_not_called()
    assert [p.id for p in posts] == ["vid_older_normal", "vid_short_tag"]
    assert ids_to_mark == ["vid_older_normal", "vid_short_tag"]
