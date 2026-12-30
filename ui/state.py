"""Shared kiosk data store, session state, accessibility, idle reset, and analytics."""

from __future__ import annotations

import json
import re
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
SAFE_UID_RE = re.compile(r"^[A-Za-z0-9_-]+$")

INACTIVITY_PROMPT_SECONDS = 60.0
INACTIVITY_COUNTDOWN_SECONDS = 10
PAGE_SIZE = 24
MIN_MAKER_EXHIBITS = 3


# ---------------------------------------------------------------------------
# Data Repository & Helpers
# ---------------------------------------------------------------------------


def is_safe_uid(uid: str) -> bool:
    """Return True if uid matches safe alphanumeric/dash/underscore characters."""
    return bool(uid and SAFE_UID_RE.match(uid))


def resolve_image_src(exhibit: dict[str, Any], assets_dir: Path = ASSETS_DIR) -> str:
    """Resolve local cached thumbnail if present on disk, else fallback to remote URL or SVG."""
    if assets_dir == ASSETS_DIR and exhibit.get("resolved_image"):
        return exhibit["resolved_image"]

    uid = exhibit.get("uid", "")
    local_rel = exhibit.get("local_image")
    if local_rel and is_safe_uid(uid):
        candidate = assets_dir.parent / local_rel.lstrip("/")
        if candidate.exists() and candidate.stat().st_size > 0:
            return local_rel
    if is_safe_uid(uid):
        direct_cache = assets_dir / "images" / f"{uid}.jpg"
        if direct_cache.exists() and direct_cache.stat().st_size > 0:
            return f"/assets/images/{uid}.jpg"
    if exhibit.get("licence_verified") and exhibit.get("image_url"):
        return exhibit["image_url"]
    return PLACEHOLDER_IMAGE


class MuseumCatalog:
    """In-memory read-only catalog loaded from data/exhibits.json."""

    def __init__(self, json_path: Path = EXHIBITS_JSON_PATH, assets_dir: Path = ASSETS_DIR) -> None:
        """Load normalized exhibit records and precompute lookup and count indices."""
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        self.metadata: dict[str, Any] = payload["metadata"]
        self.all_exhibits: list[dict[str, Any]] = payload["exhibits"]
        self.by_uid: dict[str, dict[str, Any]] = {e["uid"]: e for e in self.all_exhibits}

        # Precompute resolved image sources once at startup to avoid per-render stat() syscalls.
        for item in self.all_exhibits:
            item["resolved_image"] = self._compute_image_src(item, assets_dir)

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
        self.broad_categories: list[str] = self.metadata.get("broad_categories", [])

        self.category_counts: dict[str, int] = dict(
            Counter(item["broad_category"] for item in self.top_level_exhibits)
        )
        self.maker_counts: list[tuple[str, int]] = self._maker_facets(min_count=MIN_MAKER_EXHIBITS)
        self.era_items: dict[str, list[dict[str, Any]]] = self._build_era_index()
        self.era_counts: dict[str, int] = {eid: len(items) for eid, items in self.era_items.items()}
        self.trail_items: dict[str, list[dict[str, Any]]] = self._build_trail_index()
        self.trail_counts: dict[str, int] = {tid: len(items) for tid, items in self.trail_items.items()}

    @staticmethod
    def _compute_image_src(exhibit: dict[str, Any], assets_dir: Path) -> str:
        """Compute cached thumbnail path once at catalog load time."""
        uid = exhibit.get("uid", "")
        if is_safe_uid(uid):
            local_rel = exhibit.get("local_image")
            if local_rel:
                candidate = assets_dir.parent / local_rel.lstrip("/")
                if candidate.exists() and candidate.stat().st_size > 0:
                    return local_rel
            direct_cache = assets_dir / "images" / f"{uid}.jpg"
            if direct_cache.exists() and direct_cache.stat().st_size > 0:
                return f"/assets/images/{uid}.jpg"
        if exhibit.get("licence_verified") and exhibit.get("image_url"):
            return exhibit["image_url"]
        return PLACEHOLDER_IMAGE

    def _maker_facets(self, min_count: int) -> list[tuple[str, int]]:
        """Return canonical makers appearing at least min_count times, sorted by frequency."""
        counts: Counter[str] = Counter()
        for item in self.top_level_exhibits:
            for val in item.get("makers_canonical", []):
                counts[val] += 1
        return [
            (maker, cnt)
            for maker, cnt in counts.most_common()
            if cnt >= min_count
        ]

    def _build_era_index(self) -> dict[str, list[dict[str, Any]]]:
        """Precompute chronologically sorted exhibits per era and 'undated'."""
        buckets: dict[str, list[dict[str, Any]]] = {era["id"]: [] for era in self.eras}
        buckets["undated"] = []
        for item in self.top_level_exhibits:
            key = item["era_id"] if item["era_id"] is not None else "undated"
            if key in buckets:
                buckets[key].append(item)
        for key in buckets:
            buckets[key].sort(key=lambda x: (x["year_start"] or 9999, x["title"].lower()))
        return buckets

    def _build_trail_index(self) -> dict[str, list[dict[str, Any]]]:
        """Precompute ordered exhibit lists for all Story Trails."""
        trails_map: dict[str, list[dict[str, Any]]] = {}
        for trail in self.story_trails:
            tid = trail["id"]
            items = [e for e in self.verified_exhibits if tid in e["story_trails"]]
            if tid == "ctl-minicomputer":
                trails_map[tid] = sorted(items, key=lambda x: (x["parent_uid"] is not None, x["identifier"]))
            elif tid == "bbc-microbit":
                trails_map[tid] = sorted(items, key=lambda x: x["identifier"])
            else:
                trails_map[tid] = sorted(
                    [e for e in items if e["parent_uid"] is None and e["batch_representative_uid"] is None],
                    key=lambda x: (x["year_start"] or 9999, x["title"].lower()),
                )
        return trails_map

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
        category: str = "all",
        era_id: str = "all",
        maker: str = "all",
    ) -> list[dict[str, Any]]:
        """Filter top-level curated exhibits by broad category, era, and maker."""
        results: list[dict[str, Any]] = []
        for item in self.top_level_exhibits:
            if category != "all" and item.get("broad_category") != category:
                continue
            if era_id != "all":
                if era_id == "undated":
                    if item["era_id"] is not None:
                        continue
                elif item["era_id"] != era_id:
                    continue
            if maker != "all" and maker not in item["makers_canonical"]:
                continue
            results.append(item)
        return results

    def exhibits_for_era(self, era_id: str) -> list[dict[str, Any]]:
        """Return precomputed chronologically sorted exhibits for a timeline era."""
        return self.era_items.get(era_id, [])

    def exhibits_for_trail(self, trail_id: str) -> list[dict[str, Any]]:
        """Return precomputed curated exhibits for a Story Trail."""
        return self.trail_items.get(trail_id, [])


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
    category_filter: str = "all"
    era_filter: str = "all"
    maker_filter: str = "all"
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
        self.category_filter = "all"
        self.era_filter = "all"
        self.maker_filter = "all"
        self.wall_limit = PAGE_SIZE
        self.selected_era_id = "1830-1949"
        self.selected_trail_id = "ctl-minicomputer"
        self.touch()
        log_kiosk_event("session_reset")
        if self.on_change:
            self.on_change()

    def reset_filters(self) -> None:
        """Reset all Curiosity Wall category, era, and maker filters."""
        self.touch()
        self.category_filter = "all"
        self.era_filter = "all"
        self.maker_filter = "all"
        self.wall_limit = PAGE_SIZE
        if self.on_change:
            self.on_change()
