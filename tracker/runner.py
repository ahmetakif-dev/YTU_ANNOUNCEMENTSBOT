"""Main orchestration runner for the Tech News & Creator Tracker Bot."""

from __future__ import annotations

import os

import requests

from tracker.config import load_config
from tracker.fetchers import get_fetcher
from tracker.notifier import TelegramNotifier
from tracker.state import StateManager


def run_tracker(
    targets_path: str = "targets.json",
    state_path: str = "state.json",
    dry_run: bool = False,
) -> dict[str, int]:
    """Execute one full check cycle across all enabled sources.

    Returns:
        Summary dictionary with keys: checked, seeded, notified, errors.
    """
    settings, sources = load_config(targets_path)
    state = StateManager(state_path)
    session = requests.Session()

    bot_token = None if dry_run else os.getenv("TELEGRAM_TOKEN")
    chat_id = None if dry_run else os.getenv("TELEGRAM_CHAT_ID")
    notifier = TelegramNotifier(
        bot_token=bot_token,
        chat_id=chat_id,
        use_small_media_preview=settings.use_small_media_preview,
        session=session,
        timeout=settings.request_timeout_seconds,
    )

    summary = {
        "checked": 0,
        "seeded": 0,
        "notified": 0,
        "errors": 0,
    }

    if not sources:
        print(f"Warning: no valid sources configured in {targets_path}.")
        return summary

    for source in sources:
        if not source.enabled:
            continue

        if source.group == "ytu_announcements" and not settings.enable_ytu_announcements:
            continue

        summary["checked"] += 1
        max_seen = source.max_seen_ids or settings.max_seen_ids_per_source

        try:
            fetcher = get_fetcher(source.fetcher_type, session=session)
            is_initialized = state.is_initialized(source.id)
            seen_ids = state.get_seen_ids(source.id)

            new_posts, all_ids_to_mark = fetcher.fetch(
                source=source,
                settings=settings,
                seen_ids=seen_ids,
                is_initialized=is_initialized,
            )

            if not is_initialized:
                if all_ids_to_mark:
                    state.mark_seen(source.id, all_ids_to_mark, max_items=max_seen)
                    summary["seeded"] += 1
                    print(f"[{source.id}] Initial seed recorded ({len(all_ids_to_mark)} items).")
                else:
                    print(f"[{source.id}] No items found during initial seed.")
                continue

            post_ids = {post.id for post in new_posts}
            non_post_ids = [item_id for item_id in all_ids_to_mark if item_id not in post_ids]
            if non_post_ids:
                state.mark_seen(source.id, non_post_ids, max_items=max_seen)

            if not new_posts:
                print(f"[{source.id}] No new posts.")
                continue

            print(f"[{source.id}] {len(new_posts)} new post(s) detected.")
            for post in new_posts:
                sent = notifier.send_post(post)
                if sent:
                    state.mark_seen(source.id, [post.id], max_items=max_seen)
                    summary["notified"] += 1
                else:
                    summary["errors"] += 1

        except Exception as exc:
            print(f"[{source.id}] Error: {exc}")
            summary["errors"] += 1

    if not dry_run and state.is_dirty:
        state.save()
        print(f"{state_path} updated.")

    return summary
