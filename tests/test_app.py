"""Tests for kiosk catalog filtering, QR generation, session state, and app imports."""

from __future__ import annotations

import json
from pathlib import Path

from nicegui import Client

import app as kiosk_app
from ui.attract import render_attract_view
from ui.detail_modal import ExhibitDetailModal, build_qr_svg
from ui.state import (
    EXHIBITS_JSON_PATH,
    PLACEHOLDER_IMAGE,
    KioskState,
    MuseumCatalog,
    log_kiosk_event,
    resolve_image_src,
)
from ui.timeline import render_timeline_view
from ui.trails import render_trails_view
from ui.wall import render_wall_view

# ---------------------------------------------------------------------------
# Catalog, Filter & Image Resolution Tests
# ---------------------------------------------------------------------------


def test_catalog_loads_and_excludes_unverified_records() -> None:
    """MuseumCatalog exposes only verified, included exhibits in browse collections."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)
    assert len(catalog.all_exhibits) == 1089
    assert len(catalog.top_level_exhibits) == 868
    assert all(e["licence_verified"] and e["curatorial_included"] for e in catalog.verified_exhibits)
    assert all(
        e["parent_uid"] is None and e["batch_representative_uid"] is None
        for e in catalog.top_level_exhibits
    )


def test_catalog_filters_and_timeline_ordering() -> None:
    """Facet filtering, search queries, and timeline era sorting behave predictably."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)

    calcs = catalog.filter_top_level(object_type="calculator")
    assert len(calcs) > 30
    assert all("calculator" in c["object_types"] for c in calcs)

    ferranti = catalog.filter_top_level(maker="Ferranti")
    assert len(ferranti) > 10

    babbage = catalog.filter_top_level(query="Babbage")
    assert any("Babbage" in item["title"] or "Babbage" in item["description"] for item in babbage)

    era_1970s = catalog.exhibits_for_era("1970-1979")
    years = [item["year_start"] for item in era_1970s if item["year_start"] is not None]
    assert years == sorted(years)

    undated = catalog.exhibits_for_era("undated")
    assert len(undated) > 100
    assert all(item["era_id"] is None for item in undated)


def test_story_trails_and_children_lookup() -> None:
    """All 6 Story Trails return curated exhibits and CTL parent resolves 85 children."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)
    for trail in catalog.story_trails:
        items = catalog.exhibits_for_trail(trail["id"])
        assert len(items) > 0

    ctl = next(e for e in catalog.top_level_exhibits if e["identifier"] == "Y1984.170")
    assert len(catalog.get_children(ctl)) == 85


def test_resolve_image_src_uses_cache_and_fallback(tmp_path: Path) -> None:
    """resolve_image_src prefers local cached JPEG and falls back to SVG when unverified."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)
    sample = catalog.top_level_exhibits[0]
    src = resolve_image_src(sample)
    assert src.startswith("/assets/images/")

    fake = {"uid": "missing_uid", "local_image": None, "licence_verified": False, "image_url": ""}
    assert resolve_image_src(fake, assets_dir=tmp_path) == PLACEHOLDER_IMAGE


# ---------------------------------------------------------------------------
# State, QR & Analytics Tests
# ---------------------------------------------------------------------------


def test_kiosk_state_navigation_and_reset() -> None:
    """KioskState tracks view history, resets filters, and returns to attract mode."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)
    state = KioskState(catalog=catalog)
    assert state.active_view == "attract"

    state.navigate("wall", record_history=False)
    state.navigate("timeline")
    assert state.active_view == "timeline"
    assert state.history == ["wall"]

    state.go_back()
    assert state.active_view == "wall"

    state.era_filter = "1980-1989"
    state.search_query = "Sinclair"
    state.reset_session()
    assert state.active_view == "attract"
    assert state.era_filter == "all"
    assert state.search_query == ""


def test_build_qr_svg_and_anonymous_analytics(tmp_path: Path) -> None:
    """QR builder outputs valid SVG and analytics logs contain no PII."""
    svg = build_qr_svg("co8415027")
    assert "<svg" in svg
    assert "kiosk-qr-svg" in svg
    assert "<path" in svg

    log_file = tmp_path / "analytics.jsonl"
    log_kiosk_event("open_exhibit", {"uid": "co8415027"}, log_path=log_file)
    entry = json.loads(log_file.read_text(encoding="utf-8").strip())
    assert entry["event"] == "open_exhibit"
    assert entry["details"] == {"uid": "co8415027"}


def test_app_module_syntax_and_catalog_ready() -> None:
    """app.py exposes configured catalog and NiceGUI page entrypoint cleanly."""
    assert len(kiosk_app.CATALOG.top_level_exhibits) == 868
    assert callable(kiosk_app.kiosk_page)
    assert callable(kiosk_app.main)


def test_all_views_and_detail_modal_render_without_error() -> None:
    """Attract, Wall, Timeline, Story Trails, and ExhibitDetailModal render cleanly."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)
    state = KioskState(catalog=catalog)
    with Client.auto_index_client:
        modal = ExhibitDetailModal(state)
        render_attract_view(state, modal.open)
        render_wall_view(state, modal.open)
        render_timeline_view(state, modal.open)
        render_trails_view(state, modal.open)
        ctl = next(e for e in catalog.top_level_exhibits if e["identifier"] == "Y1984.170")
        modal.open(ctl)
        modal.dialog.close()
