"""Unit tests for tracker.runner end-to-end orchestration."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import requests

from tracker.models import Post
from tracker.runner import run_tracker


def _write_targets(
    path: Path,
    enable_ytu: bool = False,
    sources: list[dict[str, object]] | None = None,
) -> None:
    if sources is None:
        sources = [
            {
                "id": "tech_rss",
                "name": "Tech Blog",
                "platform": "Web",
                "fetcher_type": "rss",
                "url": "https://tech.example.com/rss.xml",
                "group": "tech",
                "icon": "🤖",
                "enabled": True,
            },
            {
                "id": "YTU_ERASMUS",
                "name": "YTÜ Erasmus",
                "platform": "Web",
                "fetcher_type": "html_selector",
                "url": "https://erasmus.yildiz.edu.tr",
                "selector": "a",
                "group": "ytu_announcements",
                "icon": "🏛️",
                "enabled": True,
            },
        ]
    path.write_text(
        json.dumps(
            {
                "settings": {
                    "enable_ytu_announcements": enable_ytu,
                    "use_small_media_preview": True,
                    "max_seen_ids_per_source": 500,
                },
                "sources": sources,
            }
        ),
        encoding="utf-8",
    )


def _make_post(post_id: str, title: str, source_name: str = "Tech Blog") -> Post:
    return Post(
        id=post_id,
        title=title,
        url=f"https://example.com/{post_id}",
        excerpt="Excerpt text",
        source_name=source_name,
        source_icon="🤖",
        platform="Web",
        platform_icon="🌐",
    )


def test_enable_ytu_announcements_false_skips_ytu_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When enable_ytu_announcements=False, ytu_announcements sources are skipped."""
    monkeypatch.delenv("ENABLE_YTU_ANNOUNCEMENTS", raising=False)
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    targets_path = tmp_path / "targets.json"
    state_path = tmp_path / "state.json"
    _write_targets(targets_path, enable_ytu=False)

    fetched_ids: list[str] = []

    class FakeFetcher:
        def fetch(self, source, settings, seen_ids, is_initialized):
            fetched_ids.append(source.id)
            return [], [f"{source.id}-seed-1"]

    monkeypatch.setattr("tracker.runner.get_fetcher", lambda ft, session=None: FakeFetcher())

    summary = run_tracker(str(targets_path), str(state_path))

    assert fetched_ids == ["tech_rss"]
    assert summary == {"checked": 1, "seeded": 1, "notified": 0, "errors": 0}
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert "tech_rss" in saved["sources"]
    assert "YTU_ERASMUS" not in saved["sources"]


def test_enable_ytu_announcements_true_checks_ytu_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When enable_ytu_announcements=True, ytu_announcements sources are checked."""
    monkeypatch.delenv("ENABLE_YTU_ANNOUNCEMENTS", raising=False)
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    targets_path = tmp_path / "targets.json"
    state_path = tmp_path / "state.json"
    _write_targets(targets_path, enable_ytu=True)

    fetched_ids: list[str] = []

    class FakeFetcher:
        def fetch(self, source, settings, seen_ids, is_initialized):
            fetched_ids.append(source.id)
            return [], [f"{source.id}-seed-1"]

    monkeypatch.setattr("tracker.runner.get_fetcher", lambda ft, session=None: FakeFetcher())

    summary = run_tracker(str(targets_path), str(state_path))

    assert fetched_ids == ["tech_rss", "YTU_ERASMUS"]
    assert summary == {"checked": 2, "seeded": 2, "notified": 0, "errors": 0}


def test_per_source_error_isolation_and_separate_messages_per_post(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failing source does not crash other sources, and each new post sends its own message."""
    monkeypatch.delenv("ENABLE_YTU_ANNOUNCEMENTS", raising=False)
    monkeypatch.setenv("TELEGRAM_TOKEN", "bot-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100999")
    monkeypatch.setattr("tracker.notifier.time.sleep", lambda _: None)

    targets_path = tmp_path / "targets.json"
    state_path = tmp_path / "state.json"
    _write_targets(
        targets_path,
        enable_ytu=False,
        sources=[
            {
                "id": "broken_source",
                "name": "Broken",
                "platform": "Web",
                "fetcher_type": "rss",
                "url": "https://broken.example.com/rss",
                "group": "tech",
                "enabled": True,
            },
            {
                "id": "healthy_source",
                "name": "Healthy",
                "platform": "Web",
                "fetcher_type": "rss",
                "url": "https://healthy.example.com/rss",
                "group": "tech",
                "enabled": True,
            },
        ],
    )
    state_path.write_text(
        json.dumps(
            {
                "sources": {
                    "broken_source": {"seen_ids": ["old"], "initialized": True},
                    "healthy_source": {"seen_ids": ["p0"], "initialized": True},
                }
            }
        ),
        encoding="utf-8",
    )

    posts_to_emit = [_make_post("p1", "First New"), _make_post("p2", "Second New")]

    class RoutingFetcher:
        def fetch(self, source, settings, seen_ids, is_initialized):
            if source.id == "broken_source":
                raise requests.ConnectionError("boom")
            # Also include a skipped non-post ID (e.g. a filtered Short)
            return posts_to_emit, ["skipped_short", "p1", "p2"]

    monkeypatch.setattr("tracker.runner.get_fetcher", lambda ft, session=None: RoutingFetcher())

    mock_session = MagicMock(spec=requests.Session)
    ok_resp = MagicMock(spec=requests.Response)
    ok_resp.status_code = 200
    ok_resp.raise_for_status = MagicMock()
    mock_session.post.return_value = ok_resp
    monkeypatch.setattr("tracker.runner.requests.Session", lambda: mock_session)

    summary = run_tracker(str(targets_path), str(state_path))

    assert summary == {"checked": 2, "seeded": 0, "notified": 2, "errors": 1}
    # Separate Telegram API call for each new post
    assert mock_session.post.call_count == 2
    sent_texts = [c.kwargs["json"]["text"] for c in mock_session.post.call_args_list]
    assert "First New" in sent_texts[0]
    assert "Second New" in sent_texts[1]

    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["sources"]["healthy_source"]["seen_ids"] == ["p0", "skipped_short", "p1", "p2"]


def test_state_saved_only_when_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """state.json is not rewritten when there are no new items or state changes."""
    monkeypatch.delenv("ENABLE_YTU_ANNOUNCEMENTS", raising=False)
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    targets_path = tmp_path / "targets.json"
    state_path = tmp_path / "state.json"
    _write_targets(targets_path, enable_ytu=False)

    initial_state = {
        "sources": {
            "tech_rss": {"seen_ids": ["p1"], "initialized": True},
        }
    }
    state_path.write_text(json.dumps(initial_state), encoding="utf-8")

    class EmptyFetcher:
        def fetch(self, source, settings, seen_ids, is_initialized):
            return [], []

    monkeypatch.setattr("tracker.runner.get_fetcher", lambda ft, session=None: EmptyFetcher())

    save_spy = MagicMock()
    monkeypatch.setattr("tracker.state.StateManager.save", save_spy)

    summary = run_tracker(str(targets_path), str(state_path))

    assert summary == {"checked": 1, "seeded": 0, "notified": 0, "errors": 0}
    save_spy.assert_not_called()
