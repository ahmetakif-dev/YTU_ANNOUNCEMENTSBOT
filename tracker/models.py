"""Core data models for the Tech News & Creator Tracker Bot."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Post:
    """Normalized representation of a discovered video, article, or announcement."""

    id: str
    title: str
    url: str
    excerpt: str
    source_name: str
    source_icon: str
    platform: str
    platform_icon: str
    published_at: str | None = None
    thumbnail_url: str | None = None


@dataclass
class SourceConfig:
    """Configuration for a single tracked source."""

    id: str
    name: str
    platform: str
    fetcher_type: str
    enabled: bool = True
    group: str = "tech"
    icon: str = "📰"
    channel_id: str | None = None
    url: str | None = None
    selector: str | None = None
    url_prefixes: list[str] | None = None
    verify_ssl: bool = True
    max_seen_ids: int | None = None


@dataclass
class Settings:
    """Global tracker runtime settings."""

    enable_ytu_announcements: bool = False
    exclude_youtube_shorts: bool = True
    excerpt_max_length: int = 280
    use_small_media_preview: bool = True
    max_seen_ids_per_source: int = 500
    request_timeout_seconds: int = 15
    max_new_posts_per_source: int = 10
