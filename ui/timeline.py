"""Interactive Computing Timeline view (1830-2023 + Undated Archive)."""

from __future__ import annotations

from typing import Any, Callable

from nicegui import ui

from ui.detail_modal import render_exhibit_card, render_load_more_control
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
    era_counts = state.catalog.era_counts
    display_limit = {"count": PAGE_SIZE}

    with ui.column().classes("w-full max-w-[1600px] mx-auto px-6 py-5 gap-5"):
        era_strip = ui.element("div").classes("w-full grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5")
        era_banner = ui.card().classes("w-full p-4 kiosk-subpanel rounded-2xl")
        with era_banner:
            with ui.column().classes("gap-0.5"):
                banner_title = ui.label("").classes("text-xl font-bold")
                banner_sub = ui.label("").classes("text-sm opacity-75")

        cards_grid = ui.element("div").classes(
            "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4"
        )
        more_row = ui.row().classes("w-full justify-center py-3")

        def draw_era_strip() -> None:
            era_strip.clear()
            with era_strip:
                for era in eras:
                    is_active = era["id"] == state.selected_era_id
                    props = f'{"color=primary" if is_active else "outline"} aria-pressed="{str(is_active).lower()}"'
                    with ui.button(on_click=lambda _, eid=era["id"]: select_era(eid)).props(props).classes(
                        "kiosk-btn-touch flex-col py-3 px-2 h-auto text-left"
                    ):
                        ui.label(era["label"]).classes("text-sm font-extrabold")
                        ui.label(f"{era_counts.get(era['id'], 0)} items").classes("text-xs opacity-80")

        def select_era(era_id: str) -> None:
            state.touch()
            state.selected_era_id = era_id
            display_limit["count"] = PAGE_SIZE
            draw_era_strip()
            draw_cards(reset=True)

        def load_more() -> None:
            state.touch()
            prev = display_limit["count"]
            display_limit["count"] += PAGE_SIZE
            draw_cards(reset=False, prev_limit=prev)

        def draw_cards(reset: bool = True, prev_limit: int = 0) -> None:
            active_era = next((e for e in eras if e["id"] == state.selected_era_id), eras[0])
            items = state.catalog.exhibits_for_era(active_era["id"])
            visible_count = min(display_limit["count"], len(items))

            banner_title.set_text(f"{active_era['label']} — {active_era['title']}")
            banner_sub.set_text(
                f"Showing {visible_count} of {len(items)} exhibits sorted chronologically"
            )

            if reset:
                cards_grid.clear()
                slice_items = items[:visible_count]
            else:
                slice_items = items[prev_limit:visible_count]

            with cards_grid:
                for exhibit in slice_items:
                    render_exhibit_card(exhibit, state, on_open_detail)

            render_load_more_control(more_row, len(items), visible_count, "Exhibits", load_more)

        draw_era_strip()
        draw_cards(reset=True)
