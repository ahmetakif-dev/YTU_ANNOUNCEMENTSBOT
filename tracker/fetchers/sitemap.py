"""XML Sitemap fetcher for sites without RSS feeds (e.g., Anthropic News/Research)."""

from __future__ import annotations

import urllib.parse
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup

from tracker.fetchers.base import BaseFetcher, DEFAULT_HEADERS, clean_text, truncate_excerpt
from tracker.models import Post, Settings, SourceConfig


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _slug_to_title(url: str) -> str:
    """Derive a readable fallback title from a URL path slug."""
    parsed = urllib.parse.urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    if not parts:
        return url
    slug = urllib.parse.unquote(parts[-1])
    return clean_text(slug.replace("-", " ").replace("_", " ")).title() or url


def _matches_prefixes(url: str, prefixes: list[str] | None) -> bool:
    """Check if url matches any configured prefix and is not a bare index URL."""
    if not prefixes:
        return True
    normalized_url = url.rstrip("/")
    for prefix in prefixes:
        norm_prefix = prefix.rstrip("/")
        if url.startswith(prefix) and normalized_url != norm_prefix:
            return True
    return False


def _extract_article_metadata(
    html_text: str,
    url: str,
    max_excerpt_length: int,
) -> tuple[str, str, str | None]:
    """Extract (title, excerpt, thumbnail_url) from an article HTML page."""
    soup = BeautifulSoup(html_text, "html.parser")

    title = ""
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = clean_text(str(og_title.get("content")))
    if not title and soup.title and soup.title.string:
        title = clean_text(soup.title.string)
    if not title:
        title = _slug_to_title(url)

    raw_excerpt = ""
    og_desc = soup.find("meta", attrs={"property": "og:description"})
    if og_desc and og_desc.get("content"):
        raw_excerpt = str(og_desc.get("content"))
    if not raw_excerpt:
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            raw_excerpt = str(meta_desc.get("content"))
    if not raw_excerpt:
        for p_tag in soup.find_all("p"):
            text = clean_text(p_tag.get_text(" ", strip=True))
            if len(text) >= 30:
                raw_excerpt = text
                break
        if not raw_excerpt:
            first_p = soup.find("p")
            if first_p:
                raw_excerpt = clean_text(first_p.get_text(" ", strip=True))

    thumbnail_url: str | None = None
    og_image = soup.find("meta", attrs={"property": "og:image"})
    if og_image and og_image.get("content"):
        thumbnail_url = str(og_image.get("content")).strip() or None

    return title, truncate_excerpt(raw_excerpt, max_excerpt_length), thumbnail_url


class SitemapFetcher(BaseFetcher):
    """Fetches new article URLs from an XML sitemap and enriches unseen pages."""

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
        matching_urls: list[str] = []
        seen_in_feed: set[str] = set()

        for elem in root.iter():
            if _local_name(elem.tag) != "loc" or not elem.text:
                continue
            loc = elem.text.strip()
            if not loc or loc in seen_in_feed:
                continue
            if _matches_prefixes(loc, source.url_prefixes):
                seen_in_feed.add(loc)
                matching_urls.append(loc)

        if not matching_urls:
            return [], []

        # First run: seed all matching URLs without fetching individual article pages
        if not is_initialized:
            return [], matching_urls

        unseen_urls = [u for u in matching_urls if u not in seen_ids]
        if not unseen_urls:
            return [], []

        selected_urls = unseen_urls[: settings.max_new_posts_per_source]
        new_posts: list[Post] = []
        ids_to_mark: list[str] = []

        for article_url in selected_urls:
            title = _slug_to_title(article_url)
            excerpt = ""
            thumbnail_url: str | None = None

            try:
                page_resp = self.session.get(
                    article_url,
                    headers=DEFAULT_HEADERS,
                    timeout=settings.request_timeout_seconds,
                )
                page_resp.raise_for_status()
                title, excerpt, thumbnail_url = _extract_article_metadata(
                    page_resp.text,
                    article_url,
                    settings.excerpt_max_length,
                )
            except requests.RequestException as exc:
                print(f"[{source.id}] Warning: failed to fetch metadata for {article_url}: {exc}")

            post = Post(
                id=article_url,
                title=title,
                url=article_url,
                excerpt=excerpt,
                source_name=source.name,
                source_icon=source.icon,
                platform=source.platform or "Web",
                platform_icon="🌐",
                published_at=None,
                thumbnail_url=thumbnail_url,
            )
            new_posts.append(post)
            ids_to_mark.append(article_url)

        return new_posts, ids_to_mark
