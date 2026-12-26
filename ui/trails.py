"""Curated Story Trails guided narrative view."""

from __future__ import annotations

from typing import Any, Callable

from nicegui import ui

from ui.detail_modal import render_exhibit_card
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
    trail_counts = {t["id"]: len(state.catalog.exhibits_for_trail(t["id"])) for t in trails}
    display_limit = {"count": PAGE_SIZE}

    with ui.element("div").classes("w-full max-w-[1600px] mx-auto px-6 py-5 grid grid-cols-1 lg:grid-cols-12 gap-6"):
        # Left column: Story Trail Selector
        trail_menu = ui.column().classes("lg:col-span-4 gap-3")

        # Right column: Active Trail Header + Cards
        with ui.column().classes("lg:col-span-8 gap-4"):
            trail_header = ui.card().classes("w-full p-5 kiosk-subpanel rounded-2xl")
            trail_grid = ui.element("div").classes(
                "w-full grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4"
            )
            more_row = ui.row().classes("w-full justify-center py-3")

        def select_trail(trail_id: str) -> None:
            state.touch()
            state.selected_trail_id = trail_id
            display_limit["count"] = PAGE_SIZE
            draw_trails()

        def draw_trails() -> None:
            active = next((t for t in trails if t["id"] == state.selected_trail_id), trails[0])
            items = state.catalog.exhibits_for_trail(active["id"])
            visible = items[: display_limit["count"]]

            trail_menu.clear()
            with trail_menu:
                ui.label("Choose a Story Trail").classes("text-sm font-bold uppercase tracking-wider opacity-75")
                for idx, trail in enumerate(trails, start=1):
                    is_active = trail["id"] == active["id"]
                    card_cls = (
                        "w-full p-4 cursor-pointer rounded-xl kiosk-trail-active"
                        if is_active
                        else "w-full p-4 cursor-pointer rounded-xl kiosk-subpanel hover:opacity-90"
                    )
                    with ui.card().classes(card_cls).on(
                        "click", lambda _, tid=trail["id"]: select_trail(tid)
                    ):
                        with ui.row().classes("w-full items-center justify-between no-wrap"):
                            ui.label(f"Trail {idx}").classes("text-xs font-bold uppercase opacity-75")
                            ui.label(f"{trail_counts[trail['id']]} exhibits").classes(
                                "text-xs px-2 py-0.5 rounded-full kiosk-chip-accent"
                            )
                        ui.label(trail["title"]).classes("text-base font-bold leading-snug pt-1")
                        ui.label(trail["subtitle"]).classes("text-xs opacity-80 pt-1")

            trail_header.clear()
            with trail_header:
                ui.label(active["title"]).classes("text-2xl font-extrabold")
                ui.label(active["subtitle"]).classes("text-sm opacity-85 pt-1")
                ui.label(
                    f"Showing {len(visible)} of {len(items)} exhibits in this trail"
                ).classes("text-xs font-semibold opacity-70 pt-2")

            trail_grid.clear()
            with trail_grid:
                for step_num, exhibit in enumerate(visible, start=1):
                    render_exhibit_card(
                        exhibit,
                        state,
                        on_open_detail,
                        badge_text=f"#{step_num}",
                    )

            more_row.clear()
            if len(visible) < len(items):
                with more_row:
                    remaining = len(items) - len(visible)
                    step = min(PAGE_SIZE, remaining)
                    ui.button(
                        f"Load {step} More Trail Exhibits ({remaining} remaining)",
                        icon="expand_more",
                        on_click=lambda: _show_more(state, display_limit, draw_trails),
                    ).props("outline size=lg").classes("kiosk-btn-touch px-6")

        draw_trails()


def _show_more(state: KioskState, limit_box: dict[str, int], redraw: Callable[[], None]) -> None:
    """Expand visible items in the active Story Trail."""
    state.touch()
    limit_box["count"] += PAGE_SIZE
    redraw()
