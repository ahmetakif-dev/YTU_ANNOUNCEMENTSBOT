"""Unit tests for tracker.config."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tracker.config import load_config

REPO_ROOT = Path(__file__).resolve().parent.parent
TARGETS_PATH = REPO_ROOT / "targets.json"


def test_load_real_targets_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """Loading the repository's targets.json parses settings and all sources."""
    monkeypatch.delenv("ENABLE_YTU_ANNOUNCEMENTS", raising=False)

    settings, sources = load_config(str(TARGETS_PATH))

    assert settings.enable_ytu_announcements is False
    assert settings.exclude_youtube_shorts is True
    assert settings.excerpt_max_length == 280
    assert settings.use_small_media_preview is True
    assert settings.max_seen_ids_per_source == 1500
    assert settings.request_timeout_seconds == 15
    assert settings.max_new_posts_per_source == 10

    assert len(sources) == 16
    source_ids = {s.id for s in sources}
    assert "yt_anthropic" in source_ids
    assert "web_anthropic" in source_ids
    assert "web_openai" in source_ids
    assert {"YTU_ERASMUS", "YTU_YDY", "YTU_OGI"}.issubset(source_ids)

    ytu_sources = [s for s in sources if s.group == "ytu_announcements"]
    assert len(ytu_sources) == 3
    assert all(s.verify_ssl is False for s in ytu_sources)


@pytest.mark.parametrize("env_value", ["true", "TRUE", "1", "yes", " Yes "])
def test_env_override_enable_ytu_announcements_true(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, env_value: str
) -> None:
    """ENABLE_YTU_ANNOUNCEMENTS truthy values override false in targets.json."""
    cfg_file = tmp_path / "targets.json"
    cfg_file.write_text(
        json.dumps({"settings": {"enable_ytu_announcements": False}, "sources": []}),
        encoding="utf-8",
    )
    monkeypatch.setenv("ENABLE_YTU_ANNOUNCEMENTS", env_value)

    settings, _ = load_config(str(cfg_file))
    assert settings.enable_ytu_announcements is True


@pytest.mark.parametrize("env_value", ["false", "FALSE", "0", "no", " No "])
def test_env_override_enable_ytu_announcements_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, env_value: str
) -> None:
    """ENABLE_YTU_ANNOUNCEMENTS falsy values override true in targets.json."""
    cfg_file = tmp_path / "targets.json"
    cfg_file.write_text(
        json.dumps({"settings": {"enable_ytu_announcements": True}, "sources": []}),
        encoding="utf-8",
    )
    monkeypatch.setenv("ENABLE_YTU_ANNOUNCEMENTS", env_value)

    settings, _ = load_config(str(cfg_file))
    assert settings.enable_ytu_announcements is False


def test_env_override_unrecognized_value_preserves_json_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unrecognized ENABLE_YTU_ANNOUNCEMENTS value falls back to JSON value."""
    cfg_file = tmp_path / "targets.json"
    cfg_file.write_text(
        json.dumps({"settings": {"enable_ytu_announcements": True}, "sources": []}),
        encoding="utf-8",
    )
    monkeypatch.setenv("ENABLE_YTU_ANNOUNCEMENTS", "maybe")

    settings, _ = load_config(str(cfg_file))
    assert settings.enable_ytu_announcements is True


def test_skips_malformed_source_entries_gracefully(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Malformed entries in sources are skipped while valid entries are kept."""
    monkeypatch.delenv("ENABLE_YTU_ANNOUNCEMENTS", raising=False)
    cfg_file = tmp_path / "targets.json"
    cfg_file.write_text(
        json.dumps(
            {
                "settings": {
                    "excerpt_max_length": -5,
                    "max_seen_ids_per_source": True,
                    "request_timeout_seconds": "invalid",
                },
                "sources": [
                    "not-a-dict",
                    123,
                    None,
                    {"id": "missing_fields"},
                    {"id": " ", "name": "Blank ID", "platform": "Web", "fetcher_type": "rss"},
                    {
                        "id": "valid_rss",
                        "name": " Valid Feed ",
                        "platform": "Web",
                        "fetcher_type": "RSS",
                        "url": " https://example.com/feed.xml ",
                        "url_prefixes": ["https://example.com/blog/", "", 42],
                        "max_seen_ids": 250,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    settings, sources = load_config(str(cfg_file))

    # Invalid numeric settings fall back to defaults
    assert settings.excerpt_max_length == 280
    assert settings.max_seen_ids_per_source == 500
    assert settings.request_timeout_seconds == 15

    assert len(sources) == 1
    src = sources[0]
    assert src.id == "valid_rss"
    assert src.name == "Valid Feed"
    assert src.fetcher_type == "rss"
    assert src.url == "https://example.com/feed.xml"
    assert src.url_prefixes == ["https://example.com/blog/"]
    assert src.max_seen_ids == 250
    assert src.icon == "📰"
    assert src.group == "tech"
    assert src.enabled is True
    assert src.verify_ssl is True


def test_missing_or_invalid_config_file_returns_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing, invalid JSON, or non-dict config files return default Settings and []."""
    monkeypatch.delenv("ENABLE_YTU_ANNOUNCEMENTS", raising=False)

    settings, sources = load_config(str(tmp_path / "does_not_exist.json"))
    assert settings.enable_ytu_announcements is False
    assert sources == []

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    settings, sources = load_config(str(bad_json))
    assert settings.excerpt_max_length == 280
    assert sources == []

    list_json = tmp_path / "list.json"
    list_json.write_text("[]", encoding="utf-8")
    settings, sources = load_config(str(list_json))
    assert settings.max_new_posts_per_source == 10
    assert sources == []
