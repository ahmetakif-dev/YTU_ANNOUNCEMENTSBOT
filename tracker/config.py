"""Configuration loader for targets.json and environment overrides."""

from __future__ import annotations

import json
import os
from typing import Any

from tracker.models import Settings, SourceConfig


def _parse_bool_env(value: str | None) -> bool | None:
    """Parse a boolean environment variable string, returning None if unrecognized."""
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    return None


def _parse_int(value: Any, default: int, minimum: int = 1) -> int:
    """Safely parse a positive integer with fallback to default."""
    if isinstance(value, bool):
        return default
    try:
        parsed = int(value)
        return parsed if parsed >= minimum else default
    except (TypeError, ValueError):
        return default


def _parse_optional_int(value: Any, minimum: int = 1) -> int | None:
    """Safely parse an optional positive integer."""
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = int(value)
        return parsed if parsed >= minimum else None
    except (TypeError, ValueError):
        return None


def _parse_settings(raw_settings: Any) -> Settings:
    """Build Settings from raw JSON dict and apply environment overrides."""
    data = raw_settings if isinstance(raw_settings, dict) else {}

    settings = Settings(
        enable_ytu_announcements=bool(data.get("enable_ytu_announcements", False)),
        exclude_youtube_shorts=bool(data.get("exclude_youtube_shorts", True)),
        excerpt_max_length=_parse_int(data.get("excerpt_max_length"), 280),
        use_small_media_preview=bool(data.get("use_small_media_preview", True)),
        max_seen_ids_per_source=_parse_int(data.get("max_seen_ids_per_source"), 500),
        request_timeout_seconds=_parse_int(data.get("request_timeout_seconds"), 15),
        max_new_posts_per_source=_parse_int(data.get("max_new_posts_per_source"), 10),
    )

    env_ytu = _parse_bool_env(os.getenv("ENABLE_YTU_ANNOUNCEMENTS"))
    if env_ytu is not None:
        settings.enable_ytu_announcements = env_ytu

    return settings


def _parse_source(entry: Any) -> SourceConfig | None:
    """Parse a single source dict into SourceConfig, returning None if malformed."""
    if not isinstance(entry, dict):
        return None

    source_id = entry.get("id")
    name = entry.get("name")
    platform = entry.get("platform")
    fetcher_type = entry.get("fetcher_type")

    if not all(isinstance(v, str) and v.strip() for v in (source_id, name, platform, fetcher_type)):
        return None

    raw_prefixes = entry.get("url_prefixes")
    url_prefixes: list[str] | None = None
    if isinstance(raw_prefixes, list):
        cleaned = [p.strip() for p in raw_prefixes if isinstance(p, str) and p.strip()]
        url_prefixes = cleaned if cleaned else None

    channel_id = entry.get("channel_id")
    if not isinstance(channel_id, str) or not channel_id.strip():
        channel_id = None
    else:
        channel_id = channel_id.strip()

    url = entry.get("url")
    if not isinstance(url, str) or not url.strip():
        url = None
    else:
        url = url.strip()

    selector = entry.get("selector")
    if not isinstance(selector, str) or not selector.strip():
        selector = None
    else:
        selector = selector.strip()

    icon = entry.get("icon")
    if not isinstance(icon, str) or not icon.strip():
        icon = "📰"

    group = entry.get("group")
    if not isinstance(group, str) or not group.strip():
        group = "tech"
    else:
        group = group.strip()

    return SourceConfig(
        id=source_id.strip(),
        name=name.strip(),
        platform=platform.strip(),
        fetcher_type=fetcher_type.strip().lower(),
        enabled=bool(entry.get("enabled", True)),
        group=group,
        icon=icon,
        channel_id=channel_id,
        url=url,
        selector=selector,
        url_prefixes=url_prefixes,
        verify_ssl=bool(entry.get("verify_ssl", True)),
        max_seen_ids=_parse_optional_int(entry.get("max_seen_ids")),
    )


def load_config(path: str) -> tuple[Settings, list[SourceConfig]]:
    """Load global settings and validated source configurations from targets.json."""
    if not os.path.exists(path):
        print(f"Warning: config file not found: {path}")
        return _parse_settings({}), []

    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Warning: failed to load config file {path}: {exc}")
        return _parse_settings({}), []

    if not isinstance(raw, dict):
        print(f"Warning: config file {path} must contain a JSON object.")
        return _parse_settings({}), []

    settings = _parse_settings(raw.get("settings"))

    raw_sources = raw.get("sources")
    sources: list[SourceConfig] = []
    if isinstance(raw_sources, list):
        for idx, entry in enumerate(raw_sources):
            parsed = _parse_source(entry)
            if parsed is None:
                print(f"Warning: skipping malformed source entry at index {idx}.")
                continue
            sources.append(parsed)

    return settings, sources
