"""Unit tests for tracker.state."""

from __future__ import annotations

import json
from pathlib import Path

from tracker.state import StateManager


def test_initialization_with_missing_file(tmp_path: Path) -> None:
    """Fresh StateManager starts empty, uninitialized, and clean."""
    state_path = tmp_path / "state.json"
    state = StateManager(str(state_path))

    assert state.is_dirty is False
    assert state.is_initialized("yt_openai") is False
    assert state.get_seen_ids("yt_openai") == set()
    assert state.to_dict() == {"sources": {}}


def test_legacy_ytu_key_migration(tmp_path: Path) -> None:
    """Legacy flat ERASMUS/YDY/OGI state migrates to YTU_* keys and marks dirty."""
    state_path = tmp_path / "state.json"
    legacy_data = {
        "ERASMUS": "https://erasmus.yildiz.edu.tr/duyuru/1",
        "YDY": "https://ybd.yildiz.edu.tr/duyuru/2",
        "OGI": "https://ogi.yildiz.edu.tr/duyuru/3",
        "CUSTOM": "https://example.com/4",
        "EMPTY": "   ",
    }
    state_path.write_text(json.dumps(legacy_data), encoding="utf-8")

    state = StateManager(str(state_path))

    assert state.is_dirty is True
    assert state.is_initialized("YTU_ERASMUS") is True
    assert state.is_initialized("YTU_YDY") is True
    assert state.is_initialized("YTU_OGI") is True
    assert state.is_initialized("CUSTOM") is True
    assert state.is_initialized("EMPTY") is False

    assert state.get_seen_ids("YTU_ERASMUS") == {"https://erasmus.yildiz.edu.tr/duyuru/1"}
    assert state.get_seen_ids("YTU_YDY") == {"https://ybd.yildiz.edu.tr/duyuru/2"}
    assert state.get_seen_ids("YTU_OGI") == {"https://ogi.yildiz.edu.tr/duyuru/3"}
    assert state.get_seen_ids("CUSTOM") == {"https://example.com/4"}


def test_mark_seen_deduplication_and_dirty_tracking(tmp_path: Path) -> None:
    """mark_seen deduplicates IDs, ignores blanks, and tracks dirty state."""
    state_path = tmp_path / "state.json"
    state = StateManager(str(state_path))

    changed = state.mark_seen("src1", ["a", "b", "a", "", "c"])
    assert changed is True
    assert state.is_dirty is True
    assert state.is_initialized("src1") is True
    assert state.to_dict()["sources"]["src1"]["seen_ids"] == ["a", "b", "c"]

    # Marking only already-seen IDs makes no change
    state.save()
    assert state.is_dirty is False
    changed_again = state.mark_seen("src1", ["a", "c"])
    assert changed_again is False
    assert state.is_dirty is False


def test_mark_seen_max_items_bounding(tmp_path: Path) -> None:
    """mark_seen trims oldest IDs when exceeding max_items."""
    state_path = tmp_path / "state.json"
    state = StateManager(str(state_path))

    state.mark_seen("src1", ["id1", "id2", "id3", "id4", "id5"], max_items=3)
    assert state.to_dict()["sources"]["src1"]["seen_ids"] == ["id3", "id4", "id5"]

    state.mark_seen("src1", ["id6", "id7"], max_items=3)
    assert state.to_dict()["sources"]["src1"]["seen_ids"] == ["id5", "id6", "id7"]
    assert state.get_seen_ids("src1") == {"id5", "id6", "id7"}


def test_persistence_save_and_reload(tmp_path: Path) -> None:
    """save() writes UTF-8 JSON to disk and a new StateManager reloads it accurately."""
    state_path = tmp_path / "nested" / "state.json"
    state = StateManager(str(state_path))
    state.mark_seen("yt_onur_tirpan", ["vid1", "vid2"])
    state.mark_seen("YTU_OGI", ["https://ogi.yildiz.edu.tr/duyuru/özel"])
    state.save()

    assert state.is_dirty is False
    assert state_path.exists()

    reloaded = StateManager(str(state_path))
    assert reloaded.is_dirty is False
    assert reloaded.is_initialized("yt_onur_tirpan") is True
    assert reloaded.get_seen_ids("yt_onur_tirpan") == {"vid1", "vid2"}
    assert reloaded.get_seen_ids("YTU_OGI") == {"https://ogi.yildiz.edu.tr/duyuru/özel"}


def test_load_deduplicates_existing_json_and_handles_corrupt_file(tmp_path: Path) -> None:
    """Loading deduplicates seen_ids in JSON and gracefully handles corrupted files."""
    dup_path = tmp_path / "dup_state.json"
    dup_path.write_text(
        json.dumps(
            {
                "sources": {
                    "s1": {"seen_ids": ["x", "y", "x", "", 123], "initialized": True}
                }
            }
        ),
        encoding="utf-8",
    )
    state = StateManager(str(dup_path))
    assert state.to_dict()["sources"]["s1"]["seen_ids"] == ["x", "y"]

    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("{broken json", encoding="utf-8")
    corrupt_state = StateManager(str(corrupt_path))
    assert corrupt_state.to_dict() == {"sources": {}}
