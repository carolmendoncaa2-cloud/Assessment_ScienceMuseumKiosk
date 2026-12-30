"""Curated Story Trails guided narrative view."""

from __future__ import annotations

from typing import Any, Callable

from nicegui import ui

from ui.detail_modal import make_keyboard_accessible, render_exhibit_card, render_load_more_control
from ui.state import KioskState, PAGE_SIZE

# ---------------------------------------------------------------------------
# View Renderer
# ---------------------------------------------------------------------------


def render_trails_view(
    state: KioskState,
    on_open_detail: Callable[[dict[str, Any]], None],
) -> None:
    """Render the 6 Curated Story Trails selector and guided exhibit grid."""
    trails = state.catalog.story_trails
    trail_counts = state.catalog.trail_counts
    display_limit = {"count": PAGE_SIZE}

    with ui.element("div").classes("w-full max-w-[1600px] mx-auto px-6 py-5 grid grid-cols-1 lg:grid-cols-12 gap-6"):
        trail_menu = ui.column().classes("lg:col-span-4 gap-3")

        with ui.column().classes("lg:col-span-8 gap-4"):
            trail_header = ui.card().classes("w-full p-5 kiosk-subpanel rounded-2xl")
            with trail_header:
                header_title = ui.label("").classes("text-2xl font-extrabold")
                header_sub = ui.label("").classes("text-sm opacity-85 pt-1")
                header_count = ui.label("").classes("text-xs font-semibold opacity-70 pt-2")

            trail_grid = ui.element("div").classes(
                "w-full grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4"
            )
            more_row = ui.row().classes("w-full justify-center py-3")

        def draw_trail_menu() -> None:
            trail_menu.clear()
            with trail_menu:
                ui.label("Choose a Story Trail").classes("text-sm font-bold uppercase tracking-wider opacity-75")
                for idx, trail in enumerate(trails, start=1):
                    is_active = trail["id"] == state.selected_trail_id
                    card_cls = (
                        "w-full p-4 cursor-pointer rounded-xl kiosk-trail-active"
                        if is_active
                        else "w-full p-4 cursor-pointer rounded-xl kiosk-subpanel hover:opacity-90"
                    )
                    card = ui.card().classes(card_cls)
                    make_keyboard_accessible(
                        card,
                        f"Trail {idx}: {trail['title']} ({trail_counts.get(trail['id'], 0)} exhibits)",
                        lambda tid=trail["id"]: select_trail(tid),
                    )
                    with card:
                        with ui.row().classes("w-full items-center justify-between no-wrap"):
                            ui.label(f"Trail {idx}").classes("text-xs font-bold uppercase opacity-75")
                            ui.label(f"{trail_counts.get(trail['id'], 0)} exhibits").classes(
                                "text-xs px-2 py-0.5 rounded-full kiosk-chip-accent"
                            )
                        ui.label(trail["title"]).classes("text-base font-bold leading-snug pt-1")
                        ui.label(trail["subtitle"]).classes("text-xs opacity-80 pt-1")

        def select_trail(trail_id: str) -> None:
            state.touch()
            state.selected_trail_id = trail_id
            display_limit["count"] = PAGE_SIZE
            draw_trail_menu()
            draw_trail_cards(reset=True)

        def load_more() -> None:
            state.touch()
            prev = display_limit["count"]
            display_limit["count"] += PAGE_SIZE
            draw_trail_cards(reset=False, prev_limit=prev)

        def draw_trail_cards(reset: bool = True, prev_limit: int = 0) -> None:
            active = next((t for t in trails if t["id"] == state.selected_trail_id), trails[0])
            items = state.catalog.exhibits_for_trail(active["id"])
            visible_count = min(display_limit["count"], len(items))

            header_title.set_text(active["title"])
            header_sub.set_text(active["subtitle"])
            header_count.set_text(f"Showing {visible_count} of {len(items)} exhibits in this trail")

            if reset:
                trail_grid.clear()
                slice_items = items[:visible_count]
                start_num = 1
            else:
                slice_items = items[prev_limit:visible_count]
                start_num = prev_limit + 1

            with trail_grid:
                for step_num, exhibit in enumerate(slice_items, start=start_num):
                    render_exhibit_card(
                        exhibit,
                        state,
                        on_open_detail,
                        badge_text=f"#{step_num}",
                    )

            render_load_more_control(more_row, len(items), visible_count, "Exhibits", load_more)

        draw_trail_menu()
        draw_trail_cards(reset=True)
