"""Persistent state management with backward-compatible legacy migration."""

from __future__ import annotations

import json
import os
from typing import Iterable

LEGACY_YTU_KEY_MAP: dict[str, str] = {
    "ERASMUS": "YTU_ERASMUS",
    "YDY": "YTU_YDY",
    "OGI": "YTU_OGI",
}


class StateManager:
    """Manages per-source seen item IDs and initialization status in state.json."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._sources: dict[str, dict[str, object]] = {}
        self._dirty = False
        self._load()

    @property
    def is_dirty(self) -> bool:
        """Whether in-memory state has unsaved changes."""
        return self._dirty

    def _load(self) -> None:
        if not os.path.exists(self.path):
            return

        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Warning: failed to load state file {self.path}: {exc}")
            return

        if not isinstance(raw, dict):
            return

        if isinstance(raw.get("sources"), dict):
            for source_id, entry in raw["sources"].items():
                if not isinstance(source_id, str) or not isinstance(entry, dict):
                    continue
                raw_ids = entry.get("seen_ids", [])
                seen_ids: list[str] = []
                seen_set: set[str] = set()
                if isinstance(raw_ids, list):
                    for item in raw_ids:
                        if isinstance(item, str) and item and item not in seen_set:
                            seen_ids.append(item)
                            seen_set.add(item)
                initialized = bool(entry.get("initialized", bool(seen_ids)))
                self._sources[source_id] = {
                    "seen_ids": seen_ids,
                    "initialized": initialized,
                }
            return

        # Backward-compatible migration from legacy flat {site_code: url} format
        migrated = False
        for key, value in raw.items():
            if not isinstance(key, str) or not isinstance(value, str) or not value.strip():
                continue
            target_id = LEGACY_YTU_KEY_MAP.get(key, key)
            entry = self._sources.setdefault(
                target_id, {"seen_ids": [], "initialized": True}
            )
            seen_list = entry["seen_ids"]
            assert isinstance(seen_list, list)
            val = value.strip()
            if val not in seen_list:
                seen_list.append(val)
            entry["initialized"] = True
            migrated = True

        if migrated:
            self._dirty = True

    def is_initialized(self, source_id: str) -> bool:
        """Return True if the source has already completed its initial baseline seed."""
        entry = self._sources.get(source_id)
        if not entry:
            return False
        return bool(entry.get("initialized", False))

    def get_seen_ids(self, source_id: str) -> set[str]:
        """Return the set of item IDs already seen for the given source."""
        entry = self._sources.get(source_id)
        if not entry:
            return set()
        seen_list = entry.get("seen_ids", [])
        if not isinstance(seen_list, list):
            return set()
        return {item for item in seen_list if isinstance(item, str)}

    def mark_seen(
        self,
        source_id: str,
        item_ids: Iterable[str],
        max_items: int = 500,
    ) -> bool:
        """Record item IDs as seen for source_id, preserving order, deduplicating, and trimming oldest."""
        entry = self._sources.get(source_id)
        if entry is None:
            entry = {"seen_ids": [], "initialized": False}
            self._sources[source_id] = entry

        existing = entry["seen_ids"]
        assert isinstance(existing, list)

        changed = False
        if not entry.get("initialized", False):
            entry["initialized"] = True
            changed = True

        seen_set = set(existing)
        for item_id in item_ids:
            if not isinstance(item_id, str) or not item_id:
                continue
            if item_id not in seen_set:
                existing.append(item_id)
                seen_set.add(item_id)
                changed = True

        if max_items > 0 and len(existing) > max_items:
            del existing[:-max_items]
            changed = True

        if changed:
            self._dirty = True
        return changed

    def to_dict(self) -> dict[str, object]:
        """Return the serializable state dictionary."""
        return {"sources": self._sources}

    def save(self) -> None:
        """Persist state to disk with UTF-8 encoding."""
        parent = os.path.dirname(os.path.abspath(self.path))
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        self._dirty = False
