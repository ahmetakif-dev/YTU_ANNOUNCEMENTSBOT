"""Unit tests for tracker.notifier."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import requests

from tracker.models import Post
from tracker.notifier import TelegramNotifier


def _make_post(**overrides: object) -> Post:
    data: dict[str, object] = {
        "id": "post-1",
        "title": "A < B & C > D",
        "url": "https://example.com/post?a=1&b=2",
        "excerpt": "Summary with <script> & \"quotes\"",
        "source_name": "OpenAI & Friends",
        "source_icon": "🤖",
        "platform": "YouTube",
        "platform_icon": "▶️",
    }
    data.update(overrides)
    return Post(**data)  # type: ignore[arg-type]


def test_format_message_html_escaping_and_icons() -> None:
    """format_message escapes HTML entities and includes source and platform icons."""
    notifier = TelegramNotifier(bot_token="tok", chat_id="123")
    msg = notifier.format_message(_make_post())

    assert "🤖 <b>Kaynak:</b> OpenAI &amp; Friends" in msg
    assert "▶️ <b>Platform:</b> YouTube" in msg
    assert "📌 <b>A &lt; B &amp; C &gt; D</b>" in msg
    assert "📝 Summary with &lt;script&gt; &amp; &quot;quotes&quot;" in msg
    assert '<a href="https://example.com/post?a=1&amp;b=2">Gönderiye Git</a>' in msg


def test_format_message_omits_excerpt_when_empty_or_duplicate_of_title() -> None:
    """Excerpt line is omitted when excerpt is empty or duplicates the title."""
    notifier = TelegramNotifier(bot_token="tok", chat_id="123")

    msg_empty = notifier.format_message(_make_post(excerpt="   "))
    assert "📝" not in msg_empty

    msg_dup = notifier.format_message(_make_post(title="Same Title", excerpt="same title"))
    assert "📝" not in msg_dup


def test_send_post_small_media_preview_payload() -> None:
    """send_post sends HTML parse_mode and prefer_small_media link_preview_options."""
    session = MagicMock(spec=requests.Session)
    ok_resp = MagicMock(spec=requests.Response)
    ok_resp.status_code = 200
    ok_resp.raise_for_status = MagicMock()
    session.post.return_value = ok_resp

    notifier = TelegramNotifier(
        bot_token="test-token",
        chat_id="-100123456",
        use_small_media_preview=True,
        session=session,
        message_delay_seconds=0,
    )
    post = _make_post()

    assert notifier.send_post(post) is True
    session.post.assert_called_once()
    api_url = session.post.call_args.args[0]
    payload = session.post.call_args.kwargs["json"]

    assert api_url == "https://api.telegram.org/bottest-token/sendMessage"
    assert payload["chat_id"] == "-100123456"
    assert payload["parse_mode"] == "HTML"
    assert payload["link_preview_options"] == {
        "is_disabled": False,
        "url": post.url,
        "prefer_small_media": True,
        "show_above_text": False,
    }


def test_send_post_disabled_preview_payload() -> None:
    """When use_small_media_preview=False, link previews are disabled."""
    session = MagicMock(spec=requests.Session)
    ok_resp = MagicMock(spec=requests.Response)
    ok_resp.status_code = 200
    ok_resp.raise_for_status = MagicMock()
    session.post.return_value = ok_resp

    notifier = TelegramNotifier(
        bot_token="test-token",
        chat_id="-100123456",
        use_small_media_preview=False,
        session=session,
        message_delay_seconds=0,
    )

    assert notifier.send_post(_make_post()) is True
    payload = session.post.call_args.kwargs["json"]
    assert payload["link_preview_options"] == {"is_disabled": True}


def test_missing_credentials_runs_in_test_mode(capsys: pytest.CaptureFixture[str]) -> None:
    """Missing bot_token or chat_id prints [TEST MODE] and makes no HTTP calls."""
    session = MagicMock(spec=requests.Session)
    notifier = TelegramNotifier(bot_token=None, chat_id=None, session=session)

    result = notifier.send_post(_make_post(title="Hello"))

    assert result is True
    session.post.assert_not_called()
    captured = capsys.readouterr()
    assert "[TEST MODE]" in captured.out
    assert "Hello" in captured.out


def test_http_429_retry_with_json_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTTP 429 sleeps for parameters.retry_after and retries the request once."""
    sleeps: list[float] = []
    monkeypatch.setattr("tracker.notifier.time.sleep", lambda s: sleeps.append(s))

    rate_limited = MagicMock(spec=requests.Response)
    rate_limited.status_code = 429
    rate_limited.json.return_value = {"ok": False, "parameters": {"retry_after": 3}}
    rate_limited.headers = {}

    ok_resp = MagicMock(spec=requests.Response)
    ok_resp.status_code = 200
    ok_resp.raise_for_status = MagicMock()

    session = MagicMock(spec=requests.Session)
    session.post.side_effect = [rate_limited, ok_resp]

    notifier = TelegramNotifier(
        bot_token="tok",
        chat_id="123",
        session=session,
        message_delay_seconds=0,
    )

    assert notifier.send_post(_make_post()) is True
    assert sleeps == [3.0]
    assert session.post.call_count == 2


def test_http_429_retry_with_header_and_failure_returns_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTTP 429 falls back to Retry-After header and returns False if retry fails."""
    sleeps: list[float] = []
    monkeypatch.setattr("tracker.notifier.time.sleep", lambda s: sleeps.append(s))

    rate_limited = MagicMock(spec=requests.Response)
    rate_limited.status_code = 429
    rate_limited.json.side_effect = ValueError("not json")
    rate_limited.headers = {"Retry-After": "2"}

    still_failing = MagicMock(spec=requests.Response)
    still_failing.status_code = 500
    still_failing.raise_for_status.side_effect = requests.HTTPError("500 Server Error")

    session = MagicMock(spec=requests.Session)
    session.post.side_effect = [rate_limited, still_failing]

    notifier = TelegramNotifier(
        bot_token="tok",
        chat_id="123",
        session=session,
        message_delay_seconds=0,
    )

    assert notifier.send_post(_make_post()) is False
    assert sleeps == [2.0]
    assert session.post.call_count == 2
