"""Tests for kiosk catalog filtering, QR generation, session state, and app imports."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import httpx
import nicegui.storage
import pytest
from nicegui import Client, core, ui
from nicegui.testing import User

import app as kiosk_app
from ui.attract import render_attract_view
from ui.detail_modal import ExhibitDetailModal, build_qr_svg, render_exhibit_card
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
    """Broad category, era, maker filters, and timeline era sorting behave predictably."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)

    calcs = catalog.filter_top_level(category="Calculators")
    assert len(calcs) > 100
    assert all(c["broad_category"] == "Calculators" for c in calcs)

    ferranti = catalog.filter_top_level(maker="Ferranti")
    assert len(ferranti) >= 60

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

    state.category_filter = "Calculators"
    state.era_filter = "1980-1989"
    state.maker_filter = "Casio"
    state.reset_session()
    assert state.active_view == "attract"
    assert state.category_filter == "all"
    assert state.era_filter == "all"
    assert state.maker_filter == "all"


def test_build_qr_svg_and_anonymous_analytics(tmp_path: Path) -> None:
    """QR builder outputs valid SVG and analytics logs contain no PII."""
    svg = build_qr_svg("co8415027")
    assert "<svg" in svg
    assert "kiosk-qr-svg" in svg
    assert "<path" in svg
    with pytest.raises(ValueError):
        build_qr_svg("../bad_uid")

    log_file = tmp_path / "analytics.jsonl"
    log_kiosk_event("open_exhibit", {"uid": "co8415027"}, log_path=log_file)
    entry = json.loads(log_file.read_text(encoding="utf-8").strip())
    assert entry["event"] == "open_exhibit"
    assert entry["details"] == {"uid": "co8415027"}


def test_analytics_log_rotation_and_timer_cleanup(tmp_path: Path) -> None:
    """Analytics logs rotate cleanly when max_bytes is reached and timers cancel on leave."""
    log_file = tmp_path / "analytics.jsonl"
    for i in range(6):
        log_kiosk_event("navigate", {"step": i}, log_path=log_file, max_bytes=100)
    rotated = tmp_path / "analytics.jsonl.1"
    assert log_file.exists()
    assert rotated.exists()

    class DummyTimer:
        def __init__(self) -> None:
            self.cancelled = False

        def cancel(self) -> None:
            self.cancelled = True

    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)
    state = KioskState(catalog=catalog)
    dummy = DummyTimer()
    state.attract_timer = dummy
    state.navigate("wall", record_history=False)
    assert dummy.cancelled is True
    assert state.attract_timer is None


@pytest.mark.anyio
async def test_e2e_kiosk_navigation_with_nicegui_user() -> None:
    """Simulate visitor flow across Attract, Curiosity Wall, Modal, Timeline, and Trails."""
    with Client.auto_index_client:
        importlib.reload(kiosk_app)
    core.app.config.add_run_config(
        reload=False,
        title=kiosk_app.APP_TITLE,
        viewport="",
        favicon=None,
        dark=True,
        language="en-US",
        binding_refresh_interval=0.1,
        reconnect_timeout=3.0,
        message_history_length=1000,
        tailwind=True,
        prod_js=True,
        show_welcome_message=False,
    )
    nicegui.storage.set_storage_secret("test-kiosk-secret")
    try:
        async with core.app.router.lifespan_context(core.app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(core.app), base_url="http://test"
            ) as client:
                user = User(client)
                await user.open("/")
                await user.should_see("Computing & Data Processing")

                user.find("Explore Curiosity Wall").click()
                await user.should_see("Showing 24 of 868 curated exhibits")

                user.find("Load 24 More Exhibits").click()
                await user.should_see("Showing 48 of 868 curated exhibits")

                user.find("Calculators").click()
                await user.should_see("Showing 24 of 144 curated exhibits")

                user.find("Aa Text").click()
                user.find("Contrast").click()

                user.find("Surprise Me").click()
                await user.should_see("Send to Your Phone")
                user.find("Close").click()

                user.find("Timeline").click()
                await user.should_see("1830–1949 — Mechanical & Early Theory")

                user.find("Story Trails").click()
                await user.should_see("Choose a Story Trail")
    finally:
        core.app.reset()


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
        assert modal.dialog.value is True


def test_exhibit_card_accessibility_attributes() -> None:
    """render_exhibit_card adds keyboard focus, button role, aria-label, and image alt."""
    catalog = MuseumCatalog(EXHIBITS_JSON_PATH)
    state = KioskState(catalog=catalog)
    sample = catalog.top_level_exhibits[0]
    with Client.auto_index_client as client:
        render_exhibit_card(sample, state, lambda _: None)
        cards = [el for el in client.elements.values() if el.tag == "q-card"]
        images = [el for el in client.elements.values() if isinstance(el, ui.image)]
        assert cards, "Expected rendered q-card"
        assert cards[-1]._props.get("tabindex") == "0"
        assert cards[-1]._props.get("role") == "button"
        assert "aria-label" in cards[-1]._props
        assert images and images[-1]._props.get("alt") == sample["title"]
