"""Interactive Computing Timeline view (1830-2023 + Undated Archive)."""

from __future__ import annotations

from typing import Any, Callable

from nicegui import ui

from ui.detail_modal import render_exhibit_card
from ui.state import KioskState, PAGE_SIZE

# ---------------------------------------------------------------------------
# View Renderer
# ---------------------------------------------------------------------------


def render_timeline_view(
    state: KioskState,
    on_open_detail: Callable[[dict[str, Any]], None],
) -> None:
    """Render the 16:9 horizontal 6-era timeline scrubber plus Undated Archive."""
    eras = list(state.catalog.eras) + [
        {"id": "undated", "label": "Undated", "title": "Undated Reference Archive", "start": None, "end": None}
    ]
    era_counts = {era["id"]: len(state.catalog.exhibits_for_era(era["id"])) for era in eras}
    display_limit = {"count": PAGE_SIZE}

    with ui.column().classes("w-full max-w-[1600px] mx-auto px-6 py-5 gap-5"):
        # Horizontal 16:9 Era Strip
        era_strip = ui.element("div").classes("w-full grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5")
        era_banner = ui.card().classes("w-full p-4 kiosk-subpanel rounded-2xl")
        cards_grid = ui.element("div").classes(
            "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4"
        )
        more_row = ui.row().classes("w-full justify-center py-3")

        def select_era(era_id: str) -> None:
            state.touch()
            state.selected_era_id = era_id
            display_limit["count"] = PAGE_SIZE
            draw_timeline()

        def draw_timeline() -> None:
            active_era = next((e for e in eras if e["id"] == state.selected_era_id), eras[0])
            items = state.catalog.exhibits_for_era(active_era["id"])
            visible = items[: display_limit["count"]]

            era_strip.clear()
            with era_strip:
                for era in eras:
                    is_active = era["id"] == active_era["id"]
                    btn_props = "color=primary" if is_active else "outline"
                    with ui.button(on_click=lambda _, eid=era["id"]: select_era(eid)).props(btn_props).classes(
                        "kiosk-btn-touch flex-col py-3 px-2 h-auto text-left"
                    ):
                        ui.label(era["label"]).classes("text-sm font-extrabold")
                        ui.label(f"{era_counts[era['id']]} items").classes("text-xs opacity-80")

            era_banner.clear()
            with era_banner:
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                    with ui.column().classes("gap-0.5"):
                        ui.label(f"{active_era['label']} — {active_era['title']}").classes("text-xl font-bold")
                        ui.label(
                            f"Showing {len(visible)} of {len(items)} exhibits sorted chronologically"
                        ).classes("text-sm opacity-75")

            cards_grid.clear()
            with cards_grid:
                for exhibit in visible:
                    render_exhibit_card(exhibit, state, on_open_detail)

            more_row.clear()
            if len(visible) < len(items):
                with more_row:
                    remaining = len(items) - len(visible)
                    step = min(PAGE_SIZE, remaining)
                    ui.button(
                        f"Show {step} More in {active_era['label']} ({remaining} remaining)",
                        icon="expand_more",
                        on_click=lambda: _show_more(state, display_limit, draw_timeline),
                    ).props("outline size=lg").classes("kiosk-btn-touch px-6")

        draw_timeline()


def _show_more(state: KioskState, limit_box: dict[str, int], redraw: Callable[[], None]) -> None:
    """Expand the number of visible items in the selected timeline era."""
    state.touch()
    limit_box["count"] += PAGE_SIZE
    redraw()
