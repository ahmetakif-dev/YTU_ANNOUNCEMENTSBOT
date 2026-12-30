"""HTML CSS-selector fetcher for university announcements and static pages."""

from __future__ import annotations

import urllib.parse
import warnings

import urllib3
from bs4 import BeautifulSoup

from tracker.fetchers.base import BaseFetcher, DEFAULT_HEADERS, clean_text, truncate_excerpt
from tracker.models import Post, Settings, SourceConfig

MAX_ITEMS_TO_INSPECT = 25


class HTMLSelectorFetcher(BaseFetcher):
    """Scrapes links and titles using a CSS selector."""

    def fetch(
        self,
        source: SourceConfig,
        settings: Settings,
        seen_ids: set[str],
        is_initialized: bool,
    ) -> tuple[list[Post], list[str]]:
        if not source.url or not source.selector:
            return [], []

        if source.verify_ssl:
            resp = self.session.get(
                source.url,
                headers=DEFAULT_HEADERS,
                timeout=settings.request_timeout_seconds,
                verify=True,
            )
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", urllib3.exceptions.InsecureRequestWarning)
                resp = self.session.get(
                    source.url,
                    headers=DEFAULT_HEADERS,
                    timeout=settings.request_timeout_seconds,
                    verify=False,
                )
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        elements = soup.select(source.selector)[:MAX_ITEMS_TO_INSPECT]

        items: list[dict[str, str]] = []
        seen_in_page: set[str] = set()

        for el in elements:
            anchor = el if el.name == "a" else el.find("a")
            href = (anchor.get("href") if anchor else el.get("href")) or ""
            href = str(href).strip()
            if not href:
                continue

            full_url = urllib.parse.urljoin(source.url.rstrip("/") + "/", href)
            if full_url in seen_in_page:
                continue

            title = clean_text(el.get_text(" ", strip=True))
            if not title:
                continue

            raw_snippet = ""
            title_attr = clean_text(str(el.get("title") or ""))
            if title_attr and title_attr.lower() != title.lower():
                raw_snippet = title_attr

            seen_in_page.add(full_url)
            items.append(
                {
                    "id": full_url,
                    "title": title,
                    "url": full_url,
                    "excerpt": truncate_excerpt(raw_snippet, settings.excerpt_max_length),
                }
            )

        if not items:
            return [], []

        all_ids = [item["id"] for item in items]
        if not is_initialized:
            return [], list(reversed(all_ids))

        unseen = [item for item in items if item["id"] not in seen_ids]
        if not unseen:
            return [], []

        selected = list(reversed(unseen))[: settings.max_new_posts_per_source]
        new_posts: list[Post] = []
        ids_to_mark: list[str] = []

        for item in selected:
            post = Post(
                id=item["id"],
                title=item["title"],
                url=item["url"],
                excerpt=item["excerpt"],
                source_name=source.name,
                source_icon=source.icon,
                platform=source.platform or "Web",
                platform_icon="🌐",
            )
            new_posts.append(post)
            ids_to_mark.append(post.id)

        return new_posts, ids_to_mark
