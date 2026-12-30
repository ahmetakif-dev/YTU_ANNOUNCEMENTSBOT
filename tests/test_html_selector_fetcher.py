"""Unit tests for tracker.fetchers.html_selector."""

from __future__ import annotations

from unittest.mock import MagicMock

import requests

from tracker.fetchers.html_selector import HTMLSelectorFetcher
from tracker.models import Settings, SourceConfig

SAMPLE_HTML = """<!doctype html>
<html>
<body>
  <div class="middle-news">
    <div class="list-group">
      <a href="/duyurular/erasmus-2026" title="Detailed Erasmus 2026 application guide">Erasmus 2026 Başvuruları</a>
      <a href="duyurular/sonuclar.html">Sonuçlar Açıklandı</a>
      <a href="https://external.yildiz.edu.tr/duyuru/99">Harici Duyuru</a>
      <a href="/duyurular/erasmus-2026">Duplicate Link</a>
      <a href="">Empty Href</a>
      <a href="/duyurular/empty-title">   </a>
    </div>
  </div>
</body>
</html>
"""


def _make_response(text: str) -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.status_code = 200
    resp.text = text
    resp.raise_for_status = MagicMock()
    return resp


def _make_source(
    url: str | None = "https://erasmus.yildiz.edu.tr",
    selector: str | None = "div.middle-news div.list-group a",
    verify_ssl: bool = False,
) -> SourceConfig:
    return SourceConfig(
        id="YTU_ERASMUS",
        name="YTÜ Erasmus+ Birimi",
        platform="Web",
        fetcher_type="html_selector",
        url=url,
        selector=selector,
        group="ytu_announcements",
        icon="🏛️",
        verify_ssl=verify_ssl,
    )


def test_missing_url_or_selector_returns_empty() -> None:
    """Missing url or selector returns empty lists without HTTP calls."""
    session = MagicMock(spec=requests.Session)
    fetcher = HTMLSelectorFetcher(session=session)

    assert fetcher.fetch(_make_source(url=None), Settings(), set(), True) == ([], [])
    assert fetcher.fetch(_make_source(selector=None), Settings(), set(), True) == ([], [])
    session.get.assert_not_called()


def test_first_run_seeding_resolves_relative_urls() -> None:
    """First run resolves relative URLs, deduplicates, and returns IDs oldest-first."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(SAMPLE_HTML)
    fetcher = HTMLSelectorFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(verify_ssl=False),
        settings=Settings(),
        seen_ids=set(),
        is_initialized=False,
    )

    assert posts == []
    assert ids == [
        "https://external.yildiz.edu.tr/duyuru/99",
        "https://erasmus.yildiz.edu.tr/duyurular/sonuclar.html",
        "https://erasmus.yildiz.edu.tr/duyurular/erasmus-2026",
    ]
    assert session.get.call_args.kwargs["verify"] is False


def test_incremental_fetch_returns_unseen_oldest_first_with_resolved_urls() -> None:
    """Incremental fetch returns only unseen announcements oldest-first with excerpts."""
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _make_response(SAMPLE_HTML)
    fetcher = HTMLSelectorFetcher(session=session)

    posts, ids = fetcher.fetch(
        source=_make_source(verify_ssl=True),
        settings=Settings(),
        seen_ids={"https://external.yildiz.edu.tr/duyuru/99"},
        is_initialized=True,
    )

    assert session.get.call_args.kwargs["verify"] is True
    assert [p.url for p in posts] == [
        "https://erasmus.yildiz.edu.tr/duyurular/sonuclar.html",
        "https://erasmus.yildiz.edu.tr/duyurular/erasmus-2026",
    ]
    assert ids == [p.id for p in posts]

    assert posts[0].title == "Sonuçlar Açıklandı"
    assert posts[0].excerpt == ""
    assert posts[0].source_icon == "🏛️"
    assert posts[0].platform_icon == "🌐"

    assert posts[1].title == "Erasmus 2026 Başvuruları"
    assert posts[1].excerpt == "Detailed Erasmus 2026 application guide"
