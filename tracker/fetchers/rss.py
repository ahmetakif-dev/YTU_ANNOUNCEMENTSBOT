"""RSS 2.0 and Atom feed fetcher using stdlib ElementTree and BeautifulSoup."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from tracker.fetchers.base import BaseFetcher, DEFAULT_HEADERS, clean_text, truncate_excerpt
from tracker.models import Post, Settings, SourceConfig


def _local_name(tag: str) -> str:
    """Strip XML namespace prefix from an element tag."""
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _find_child_text(element: ET.Element, *local_names: str) -> str:
    """Return text of the first child matching any of local_names."""
    for target in local_names:
        for child in element:
            if _local_name(child.tag) == target and child.text:
                text = child.text.strip()
                if text:
                    return text
    return ""


def _strip_html(raw_html: str) -> str:
    """Strip HTML tags from a feed description or summary."""
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    return clean_text(soup.get_text(" ", strip=True))


def _extract_thumbnail(element: ET.Element) -> str | None:
    """Extract an optional thumbnail URL from RSS/Atom media tags."""
    for child in element:
        name = _local_name(child.tag)
        if name in ("thumbnail", "content"):
            url = (child.attrib.get("url") or "").strip()
            media_type = (child.attrib.get("type") or "").lower()
            medium = (child.attrib.get("medium") or "").lower()
            if url and (name == "thumbnail" or medium == "image" or media_type.startswith("image/")):
                return url
        elif name == "enclosure":
            url = (child.attrib.get("url") or "").strip()
            media_type = (child.attrib.get("type") or "").lower()
            if url and media_type.startswith("image/"):
                return url
    return None


def _parse_rss_items(root: ET.Element) -> list[dict[str, str | None]]:
    """Parse RSS 2.0 <item> entries."""
    items: list[dict[str, str | None]] = []
    for item_el in root.iter():
        if _local_name(item_el.tag) != "item":
            continue
        link = _find_child_text(item_el, "link")
        guid = _find_child_text(item_el, "guid")
        title = clean_text(_find_child_text(item_el, "title"))
        item_id = guid or link or title
        if not item_id or not link:
            continue

        raw_desc = _find_child_text(item_el, "description", "encoded", "summary")
        published = _find_child_text(item_el, "pubDate", "date", "published") or None

        items.append(
            {
                "id": item_id,
                "title": title or link,
                "url": link,
                "raw_excerpt": raw_desc,
                "published_at": published,
                "thumbnail_url": _extract_thumbnail(item_el),
            }
        )
    return items


def _parse_atom_entries(root: ET.Element) -> list[dict[str, str | None]]:
    """Parse Atom <entry> elements."""
    entries: list[dict[str, str | None]] = []
    for entry_el in root.iter():
        if _local_name(entry_el.tag) != "entry":
            continue

        link = ""
        for child in entry_el:
            if _local_name(child.tag) == "link":
                href = (child.attrib.get("href") or "").strip()
                if not href:
                    continue
                rel = (child.attrib.get("rel") or "alternate").strip().lower()
                if rel == "alternate":
                    link = href
                    break
                if not link:
                    link = href

        entry_id = _find_child_text(entry_el, "id") or link
        title = clean_text(_find_child_text(entry_el, "title"))
        if not entry_id or not link:
            continue

        raw_desc = _find_child_text(entry_el, "summary", "content")
        published = _find_child_text(entry_el, "published", "updated") or None

        entries.append(
            {
                "id": entry_id,
                "title": title or link,
                "url": link,
                "raw_excerpt": raw_desc,
                "published_at": published,
                "thumbnail_url": _extract_thumbnail(entry_el),
            }
        )
    return entries


class RSSFetcher(BaseFetcher):
    """Fetches new posts from RSS 2.0 or Atom web feeds."""

    def fetch(
        self,
        source: SourceConfig,
        settings: Settings,
        seen_ids: set[str],
        is_initialized: bool,
    ) -> tuple[list[Post], list[str]]:
        if not source.url:
            return [], []

        resp = self.session.get(
            source.url,
            headers=DEFAULT_HEADERS,
            timeout=settings.request_timeout_seconds,
        )
        resp.raise_for_status()

        root = ET.fromstring(resp.content)
        root_name = _local_name(root.tag).lower()
        if root_name == "feed":
            entries = _parse_atom_entries(root)
        else:
            entries = _parse_rss_items(root)
            if not entries:
                entries = _parse_atom_entries(root)

        if not entries:
            return [], []

        all_ids = [str(item["id"]) for item in entries]
        if not is_initialized:
            return [], list(reversed(all_ids))

        unseen = [item for item in entries if str(item["id"]) not in seen_ids]
        if not unseen:
            return [], []

        # Oldest-first, capped by max_new_posts_per_source
        selected = list(reversed(unseen))[: settings.max_new_posts_per_source]
        new_posts: list[Post] = []
        ids_to_mark: list[str] = []

        for item in selected:
            excerpt_text = _strip_html(str(item["raw_excerpt"] or ""))
            post = Post(
                id=str(item["id"]),
                title=str(item["title"]),
                url=str(item["url"]),
                excerpt=truncate_excerpt(excerpt_text, settings.excerpt_max_length),
                source_name=source.name,
                source_icon=source.icon,
                platform=source.platform or "Web",
                platform_icon="🌐",
                published_at=item["published_at"],
                thumbnail_url=item["thumbnail_url"],
            )
            new_posts.append(post)
            ids_to_mark.append(post.id)

        return new_posts, ids_to_mark
