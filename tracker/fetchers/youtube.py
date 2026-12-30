"""YouTube Atom feed fetcher with YouTube Shorts filtering."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import requests

from tracker.fetchers.base import BaseFetcher, DEFAULT_HEADERS, clean_text, truncate_excerpt
from tracker.models import Post, Settings, SourceConfig

YOUTUBE_FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
YOUTUBE_SHORTS_URL = "https://www.youtube.com/shorts/{video_id}"

ATOM_NS = "http://www.w3.org/2005/Atom"
YT_NS = "http://www.youtube.com/xml/schemas/2015"
MEDIA_NS = "http://search.yahoo.com/mrss/"

NS = {
    "atom": ATOM_NS,
    "yt": YT_NS,
    "media": MEDIA_NS,
}


def is_youtube_short(
    video_id: str,
    title: str,
    description: str,
    session: requests.Session,
    timeout: int = 15,
) -> bool:
    """Detect whether a YouTube video is a Short.

    1. Checks for `#shorts` in title or description.
    2. Issues a non-redirecting HEAD request to youtube.com/shorts/{video_id}:
       - HTTP 200 -> Short (True)
       - HTTP 301/302/303 -> Regular video (False)
       - Network/request error -> Defaults to False
    """
    if "#shorts" in (title or "").lower() or "#shorts" in (description or "").lower():
        return True

    url = YOUTUBE_SHORTS_URL.format(video_id=video_id)
    try:
        resp = session.head(
            url,
            headers=DEFAULT_HEADERS,
            allow_redirects=False,
            timeout=timeout,
        )
        if resp.status_code == 200:
            return True
        if resp.status_code in (301, 302, 303, 307, 308):
            return False
    except requests.RequestException:
        return False

    return False


class YouTubeFetcher(BaseFetcher):
    """Fetches new videos from a YouTube channel's public Atom feed."""

    def fetch(
        self,
        source: SourceConfig,
        settings: Settings,
        seen_ids: set[str],
        is_initialized: bool,
    ) -> tuple[list[Post], list[str]]:
        if not source.channel_id:
            return [], []

        feed_url = YOUTUBE_FEED_URL.format(channel_id=source.channel_id)
        resp = self.session.get(
            feed_url,
            headers=DEFAULT_HEADERS,
            timeout=settings.request_timeout_seconds,
        )
        resp.raise_for_status()

        root = ET.fromstring(resp.content)
        entries_data: list[dict[str, str | None]] = []

        for entry in root.findall("atom:entry", NS):
            video_id = (entry.findtext("yt:videoId", default="", namespaces=NS) or "").strip()
            if not video_id:
                raw_id = (entry.findtext("atom:id", default="", namespaces=NS) or "").strip()
                if raw_id.startswith("yt:video:"):
                    video_id = raw_id.split("yt:video:", 1)[1].strip()
            if not video_id:
                continue

            title = clean_text(entry.findtext("atom:title", default="", namespaces=NS))
            link = ""
            for link_el in entry.findall("atom:link", NS):
                href = (link_el.attrib.get("href") or "").strip()
                if not href:
                    continue
                if link_el.attrib.get("rel") == "alternate" or not link:
                    link = href
                    if link_el.attrib.get("rel") == "alternate":
                        break
            if not link:
                link = f"https://www.youtube.com/watch?v={video_id}"

            published = (entry.findtext("atom:published", default="", namespaces=NS) or "").strip() or None

            description = ""
            thumbnail_url: str | None = None
            media_group = entry.find("media:group", NS)
            if media_group is not None:
                description = media_group.findtext("media:description", default="", namespaces=NS) or ""
                thumb_el = media_group.find("media:thumbnail", NS)
                if thumb_el is not None:
                    thumbnail_url = (thumb_el.attrib.get("url") or "").strip() or None

            entries_data.append(
                {
                    "video_id": video_id,
                    "title": title or video_id,
                    "url": link,
                    "description": description,
                    "published_at": published,
                    "thumbnail_url": thumbnail_url,
                }
            )

        if not entries_data:
            return [], []

        all_video_ids = [str(item["video_id"]) for item in entries_data]

        # First run: seed baseline without notifying or making Shorts HEAD requests
        if not is_initialized:
            return [], list(reversed(all_video_ids))

        unseen_entries = [item for item in entries_data if str(item["video_id"]) not in seen_ids]
        if not unseen_entries:
            return [], []

        # Process oldest-first so Telegram messages arrive in chronological order
        new_posts: list[Post] = []
        ids_to_mark: list[str] = []

        for item in reversed(unseen_entries):
            video_id = str(item["video_id"])
            title = str(item["title"])
            description = str(item["description"] or "")

            if settings.exclude_youtube_shorts and is_youtube_short(
                video_id=video_id,
                title=title,
                description=description,
                session=self.session,
                timeout=settings.request_timeout_seconds,
            ):
                ids_to_mark.append(video_id)
                continue

            if len(new_posts) >= settings.max_new_posts_per_source:
                continue

            post = Post(
                id=video_id,
                title=title,
                url=str(item["url"]),
                excerpt=truncate_excerpt(description, settings.excerpt_max_length),
                source_name=source.name,
                source_icon=source.icon,
                platform="YouTube",
                platform_icon="▶️",
                published_at=item["published_at"],
                thumbnail_url=item["thumbnail_url"],
            )
            new_posts.append(post)
            ids_to_mark.append(video_id)

        return new_posts, ids_to_mark
