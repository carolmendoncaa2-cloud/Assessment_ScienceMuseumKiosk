"""Shared kiosk data store, session state, accessibility, idle reset, and analytics."""

from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
EXHIBITS_JSON_PATH = BASE_DIR / "data" / "exhibits.json"
ASSETS_DIR = BASE_DIR / "assets"
ANALYTICS_LOG_PATH = BASE_DIR / "data" / "analytics.jsonl"
ANALYTICS_MAX_BYTES = 1_048_576  # 1 MiB local rotation cap
PLACEHOLDER_IMAGE = "/assets/placeholder.svg"

INACTIVITY_PROMPT_SECONDS = 60.0
INACTIVITY_COUNTDOWN_SECONDS = 10
PAGE_SIZE = 24


# ---------------------------------------------------------------------------
# Data Repository & Helpers
# ---------------------------------------------------------------------------


class MuseumCatalog:
    """In-memory read-only catalog loaded from data/exhibits.json."""

    def __init__(self, json_path: Path = EXHIBITS_JSON_PATH) -> None:
        """Load normalized exhibit records and build lookup indices."""
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        self.metadata: dict[str, Any] = payload["metadata"]
        self.all_exhibits: list[dict[str, Any]] = payload["exhibits"]
        self.by_uid: dict[str, dict[str, Any]] = {e["uid"]: e for e in self.all_exhibits}

        self.verified_exhibits: list[dict[str, Any]] = [
            e for e in self.all_exhibits if e["licence_verified"] and e["curatorial_included"]
        ]
        self.top_level_exhibits: list[dict[str, Any]] = [
            e
            for e in self.verified_exhibits
            if e["parent_uid"] is None and e["batch_representative_uid"] is None
        ]
        self.eras: list[dict[str, Any]] = self.metadata.get("eras", [])
        self.story_trails: list[dict[str, str]] = self.metadata.get("story_trails", [])

        self.top_object_types = self._top_facets("object_types", limit=24)
        self.top_makers = self._top_facets("makers_canonical", limit=24)
        self.top_materials = self._top_facets("materials", limit=18)

    def _top_facets(self, key: str, limit: int) -> list[str]:
        """Return most frequent facet values across visible top-level exhibits."""
        counts: Counter[str] = Counter()
        for item in self.top_level_exhibits:
            for val in item.get(key, []):
                counts[val] += 1
        return [val for val, _ in counts.most_common(limit)]

    def get_children(self, exhibit: dict[str, Any]) -> list[dict[str, Any]]:
        """Return verified child or batch sibling items belonging to an exhibit."""
        uids = exhibit.get("child_uids", []) + exhibit.get("batch_uids", [])
        children: list[dict[str, Any]] = []
        for uid in uids:
            child = self.by_uid.get(uid)
            if child and child["licence_verified"] and child["curatorial_included"]:
                children.append(child)
        return children

    def filter_top_level(
        self,
        era_id: str = "all",
        object_type: str = "all",
        maker: str = "all",
        material: str = "all",
        query: str = "",
    ) -> list[dict[str, Any]]:
        """Filter top-level curated exhibits by facet selections and text query."""
        q = query.strip().lower()
        results: list[dict[str, Any]] = []
        for item in self.top_level_exhibits:
            if era_id != "all":
                if era_id == "undated":
                    if item["era_id"] is not None:
                        continue
                elif item["era_id"] != era_id:
                    continue
            if object_type != "all" and object_type not in item["object_types"]:
                continue
            if maker != "all" and maker not in item["makers_canonical"]:
                continue
            if material != "all" and material not in item["materials"]:
                continue
            if q:
                haystack = " ".join(
                    [
                        item["title"],
                        item["description"],
                        item["identifier"],
                        " ".join(item["object_types"]),
                        " ".join(item["makers_display"]),
                        " ".join(item["places"]),
                    ]
                ).lower()
                if q not in haystack:
                    continue
            results.append(item)
        return results

    def exhibits_for_era(self, era_id: str) -> list[dict[str, Any]]:
        """Return top-level exhibits matching a timeline era (or 'undated') sorted by year."""
        items = self.filter_top_level(era_id=era_id)
        return sorted(items, key=lambda x: (x["year_start"] or 9999, x["title"].lower()))

    def exhibits_for_trail(self, trail_id: str) -> list[dict[str, Any]]:
        """Return curated exhibits in a Story Trail, preserving logical order."""
        items = [e for e in self.verified_exhibits if trail_id in e["story_trails"]]
        if trail_id == "ctl-minicomputer":
            return sorted(items, key=lambda x: (x["parent_uid"] is not None, x["identifier"]))
        if trail_id == "bbc-microbit":
            return sorted(items, key=lambda x: x["identifier"])
        return sorted(
            [e for e in items if e["parent_uid"] is None and e["batch_representative_uid"] is None],
            key=lambda x: (x["year_start"] or 9999, x["title"].lower()),
        )


def resolve_image_src(exhibit: dict[str, Any], assets_dir: Path = ASSETS_DIR) -> str:
    """Resolve local cached thumbnail if present on disk, else fallback to remote URL or SVG."""
    local_rel = exhibit.get("local_image")
    if local_rel:
        candidate = assets_dir.parent / local_rel.lstrip("/")
        if candidate.exists() and candidate.stat().st_size > 0:
            return local_rel
    direct_cache = assets_dir / "images" / f"{exhibit['uid']}.jpg"
    if direct_cache.exists() and direct_cache.stat().st_size > 0:
        return f"/assets/images/{exhibit['uid']}.jpg"
    if exhibit.get("licence_verified") and exhibit.get("image_url"):
        return exhibit["image_url"]
    return PLACEHOLDER_IMAGE


def log_kiosk_event(
    event_type: str,
    details: dict[str, Any] | None = None,
    log_path: Path = ANALYTICS_LOG_PATH,
    max_bytes: int = ANALYTICS_MAX_BYTES,
) -> None:
    """Append an anonymous local analytics event with bounded file rotation (no PII)."""
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": event_type,
        "details": details or {},
    }
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        if log_path.exists() and log_path.stat().st_size >= max_bytes:
            rotated = log_path.with_suffix(f"{log_path.suffix}.1")
            if rotated.exists():
                rotated.unlink()
            log_path.replace(rotated)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        # Never interrupt kiosk UX if local disk logging fails.
        pass


# ---------------------------------------------------------------------------
# Per-Session Kiosk State
# ---------------------------------------------------------------------------


@dataclass
class KioskState:
    """Mutable per-client session state for navigation, filters, and accessibility."""

    catalog: MuseumCatalog
    active_view: str = "attract"
    history: list[str] = field(default_factory=list)
    era_filter: str = "all"
    object_type_filter: str = "all"
    maker_filter: str = "all"
    material_filter: str = "all"
    search_query: str = ""
    wall_limit: int = PAGE_SIZE
    selected_era_id: str = "1830-1949"
    selected_trail_id: str = "ctl-minicomputer"
    high_contrast: bool = False
    large_text: bool = False
    last_activity: float = field(default_factory=time.monotonic)
    attract_timer: Any = None
    on_change: Callable[[], None] | None = None
    on_open_detail: Callable[[dict[str, Any]], None] | None = None

    def cancel_attract_timer(self) -> None:
        """Cancel any active Attract Screen timer to prevent duplicate timers."""
        if self.attract_timer is not None:
            try:
                self.attract_timer.cancel()
            except Exception:
                pass
            self.attract_timer = None

    def touch(self) -> None:
        """Record user interaction to reset the inactivity timer."""
        self.last_activity = time.monotonic()

    def navigate(self, target_view: str, record_history: bool = True) -> None:
        """Switch kiosk view and maintain a shallow navigation stack."""
        self.touch()
        if target_view != "attract":
            self.cancel_attract_timer()
        if record_history and self.active_view != target_view and self.active_view != "attract":
            self.history.append(self.active_view)
        self.active_view = target_view
        log_kiosk_event("navigate", {"view": target_view})
        if self.on_change:
            self.on_change()

    def go_back(self) -> None:
        """Navigate back to the previous view or home wall."""
        self.touch()
        target = self.history.pop() if self.history else "wall"
        self.active_view = target
        if self.on_change:
            self.on_change()

    def reset_session(self) -> None:
        """Clear visitor filters/history and return cleanly to the silent Attract Screen."""
        self.active_view = "attract"
        self.history.clear()
        self.era_filter = "all"
        self.object_type_filter = "all"
        self.maker_filter = "all"
        self.material_filter = "all"
        self.search_query = ""
        self.wall_limit = PAGE_SIZE
        self.selected_era_id = "1830-1949"
        self.selected_trail_id = "ctl-minicomputer"
        self.touch()
        log_kiosk_event("session_reset")
        if self.on_change:
            self.on_change()

    def reset_filters(self) -> None:
        """Reset all Curiosity Wall search and facet filters."""
        self.touch()
        self.era_filter = "all"
        self.object_type_filter = "all"
        self.maker_filter = "all"
        self.material_filter = "all"
        self.search_query = ""
        self.wall_limit = PAGE_SIZE
        if self.on_change:
            self.on_change()
