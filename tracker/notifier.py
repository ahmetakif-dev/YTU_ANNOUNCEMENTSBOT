"""Telegram Bot API notifier with HTML formatting and small media previews."""

from __future__ import annotations

import html
import time

import requests

from tracker.models import Post


class TelegramNotifier:
    """Formats and sends Post notifications to a Telegram chat."""

    def __init__(
        self,
        bot_token: str | None,
        chat_id: str | None,
        use_small_media_preview: bool = True,
        session: requests.Session | None = None,
        timeout: int = 15,
        message_delay_seconds: float = 0.5,
    ) -> None:
        self.bot_token = (bot_token or "").strip() or None
        self.chat_id = (chat_id or "").strip() or None
        self.use_small_media_preview = use_small_media_preview
        self.session = session or requests.Session()
        self.timeout = timeout
        self.message_delay_seconds = message_delay_seconds
        self._sent_count = 0

    def format_message(self, post: Post) -> str:
        """Render a Post into an HTML-escaped Telegram message."""
        source_name = html.escape(post.source_name, quote=True)
        platform = html.escape(post.platform, quote=True)
        title = html.escape(post.title, quote=True)
        url = html.escape(post.url, quote=True)

        header = (
            f"{post.source_icon} <b>Kaynak:</b> {source_name}  |  "
            f"{post.platform_icon} <b>Platform:</b> {platform}"
        )

        excerpt_clean = (post.excerpt or "").strip()
        title_clean = (post.title or "").strip()
        include_excerpt = bool(excerpt_clean) and excerpt_clean.lower() != title_clean.lower()

        if include_excerpt:
            excerpt = html.escape(excerpt_clean, quote=True)
            body = f"📌 <b>{title}</b>\n📝 {excerpt}"
        else:
            body = f"📌 <b>{title}</b>"

        footer = f'🔗 <a href="{url}">Gönderiye Git</a>'
        return f"{header}\n\n{body}\n\n{footer}"

    def _build_payload(self, post: Post, message: str) -> dict[str, object]:
        if self.use_small_media_preview:
            link_preview_options: dict[str, object] = {
                "is_disabled": False,
                "url": post.url,
                "prefer_small_media": True,
                "show_above_text": False,
            }
        else:
            link_preview_options = {"is_disabled": True}

        return {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": "HTML",
            "link_preview_options": link_preview_options,
        }

    def _extract_retry_after(self, resp: requests.Response) -> float:
        try:
            data = resp.json()
            if isinstance(data, dict):
                params = data.get("parameters")
                if isinstance(params, dict) and params.get("retry_after") is not None:
                    return max(0.0, min(float(params["retry_after"]), 30.0))
        except ValueError:
            pass

        header_val = resp.headers.get("Retry-After")
        if header_val:
            try:
                return max(0.0, min(float(header_val), 30.0))
            except ValueError:
                pass
        return 1.0

    def send_post(self, post: Post) -> bool:
        """Send a single Post notification to Telegram. Returns True on success."""
        message = self.format_message(post)

        if not self.bot_token or not self.chat_id:
            print(f"[TEST MODE]\n{message}\n")
            return True

        if self._sent_count > 0 and self.message_delay_seconds > 0:
            time.sleep(self.message_delay_seconds)

        api_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = self._build_payload(post, message)

        try:
            resp = self.session.post(api_url, json=payload, timeout=self.timeout)
            if resp.status_code == 429:
                wait_seconds = self._extract_retry_after(resp)
                print(f"[Telegram] Rate limited (429). Retrying after {wait_seconds:.1f}s...")
                time.sleep(wait_seconds)
                resp = self.session.post(api_url, json=payload, timeout=self.timeout)

            resp.raise_for_status()
            self._sent_count += 1
            return True
        except requests.RequestException as exc:
            print(f"[Telegram] Failed to send notification for {post.url}: {exc}")
            return False
