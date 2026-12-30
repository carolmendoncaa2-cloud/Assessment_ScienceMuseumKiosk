"""Visual Curiosity Wall with one-tap broad categories, Era, Maker, and Surprise Me."""

from __future__ import annotations

import random
from typing import Any, Callable

from nicegui import ui

from ui.detail_modal import render_exhibit_card, render_load_more_control
from ui.state import KioskState, PAGE_SIZE

# ---------------------------------------------------------------------------
# View Renderer
# ---------------------------------------------------------------------------


def render_wall_view(
    state: KioskState,
    on_open_detail: Callable[[dict[str, Any]], None],
) -> None:
    """Render a zero-typing Curiosity Wall with category pills, Era, Maker, and Surprise Me."""
    era_options = {"all": "All Eras"}
    for era in state.catalog.eras:
        era_options[era["id"]] = era["label"]
    era_options["undated"] = "Undated"

    maker_options = {
        "all": "All Makers",
        **{maker: f"{maker} ({count})" for maker, count in state.catalog.maker_counts},
    }

    current_matches: dict[str, list[dict[str, Any]]] = {"items": []}

    def surprise_me() -> None:
        state.touch()
        pool = current_matches["items"] or state.catalog.top_level_exhibits
        on_open_detail(random.choice(pool))

    with ui.column().classes("w-full max-w-[1600px] mx-auto px-6 py-5 gap-4"):
        with ui.card().classes("w-full p-4 kiosk-subpanel rounded-2xl gap-3"):
            # Row 1: One-tap Object Type category pills
            category_pills_row = ui.row().classes("w-full items-center gap-2 flex-wrap")

            # Row 2: Era, Maker, Surprise Me, and Clear
            with ui.row().classes("w-full items-center justify-between gap-3 flex-wrap"):
                with ui.row().classes("items-center gap-3 flex-wrap"):
                    ui.select(
                        options=era_options,
                        value=state.era_filter,
                        label="Era",
                        on_change=lambda e: _update_filter("era_filter", e.value),
                    ).props("outlined dense").classes("min-w-[190px]")

                    ui.select(
                        options=maker_options,
                        value=state.maker_filter,
                        label="Maker",
                        on_change=lambda e: _update_filter("maker_filter", e.value),
                    ).props("outlined dense").classes("min-w-[240px]")

                with ui.row().classes("items-center gap-2"):
                    ui.button("Surprise Me", icon="casino", on_click=surprise_me).props(
                        "color=secondary"
                    ).classes("kiosk-btn-touch px-5")
                    ui.button("Clear", icon="restart_alt", on_click=state.reset_filters).props(
                        "outline"
                    ).classes("kiosk-btn-touch")

        results_header = ui.row().classes("w-full items-center justify-between")
        count_label: ui.label | None = None
        with results_header:
            count_label = ui.label("").classes("text-sm font-semibold opacity-80")
            ui.label("Tap any card to inspect details, parts, and QR link").classes(
                "text-xs opacity-65"
            )

        grid_container = ui.element("div").classes(
            "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4"
        )
        load_more_row = ui.row().classes("w-full justify-center py-3")

        def draw_pills() -> None:
            category_pills_row.clear()
            with category_pills_row:
                all_active = state.category_filter == "all"
                ui.button(
                    f"All ({len(state.catalog.top_level_exhibits)})",
                    on_click=lambda: _select_category("all"),
                ).props(
                    f'{"color=primary" if all_active else "outline"} aria-pressed="{str(all_active).lower()}"'
                ).classes("kiosk-btn-touch px-4")

                for cat in state.catalog.broad_categories:
                    count = state.catalog.category_counts.get(cat, 0)
                    if count == 0:
                        continue
                    is_active = state.category_filter == cat
                    ui.button(
                        f"{cat} ({count})",
                        on_click=lambda _, c=cat: _select_category(c),
                    ).props(
                        f'{"color=primary" if is_active else "outline"} aria-pressed="{str(is_active).lower()}"'
                    ).classes("kiosk-btn-touch px-4")

        def _select_category(category_key: str) -> None:
            state.touch()
            state.category_filter = category_key
            state.wall_limit = PAGE_SIZE
            draw_pills()
            redraw_grid(reset=True)

        def _update_filter(attr: str, value: Any) -> None:
            state.touch()
            setattr(state, attr, value)
            state.wall_limit = PAGE_SIZE
            redraw_grid(reset=True)

        def _load_more() -> None:
            state.touch()
            prev_limit = state.wall_limit
            state.wall_limit += PAGE_SIZE
            redraw_grid(reset=False, prev_limit=prev_limit)

        def redraw_grid(reset: bool = True, prev_limit: int = 0) -> None:
            if reset:
                current_matches["items"] = state.catalog.filter_top_level(
                    category=state.category_filter,
                    era_id=state.era_filter,
                    maker=state.maker_filter,
                )
            matches = current_matches["items"]
            visible_count = min(state.wall_limit, len(matches))

            if count_label is not None:
                count_label.set_text(f"Showing {visible_count} of {len(matches)} curated exhibits")

            if reset:
                grid_container.clear()
                slice_items = matches[:visible_count]
            else:
                slice_items = matches[prev_limit:visible_count]

            with grid_container:
                if reset and not slice_items:
                    with ui.card().classes("col-span-full p-8 text-center kiosk-subpanel"):
                        ui.label("No exhibits matched that combination.").classes("text-lg font-bold")
                        ui.button("Reset Filters", on_click=state.reset_filters).props("color=primary").classes(
                            "kiosk-btn-touch mt-3"
                        )
                else:
                    for exhibit in slice_items:
                        render_exhibit_card(exhibit, state, on_open_detail)

            render_load_more_control(load_more_row, len(matches), visible_count, "Exhibits", _load_more)

        draw_pills()
        redraw_grid(reset=True)
