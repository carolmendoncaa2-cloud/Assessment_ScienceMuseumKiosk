"""Visual Curiosity Wall & faceted explorer view."""

from __future__ import annotations

import random
from typing import Any, Callable

from nicegui import ui

from ui.detail_modal import render_exhibit_card
from ui.state import KioskState, PAGE_SIZE

# ---------------------------------------------------------------------------
# View Renderer
# ---------------------------------------------------------------------------


def render_wall_view(
    state: KioskState,
    on_open_detail: Callable[[dict[str, Any]], None],
) -> None:
    """Render the Visual Curiosity Wall with touch facet filters and Surprise Me."""
    era_options = {"all": "All Eras"}
    for era in state.catalog.eras:
        era_options[era["id"]] = era["label"]
    era_options["undated"] = "Undated"

    type_options = {"all": "All Object Types", **{t: t.title() for t in state.catalog.top_object_types}}
    maker_options = {"all": "All Makers", **{m: m for m in state.catalog.top_makers}}
    material_options = {"all": "All Materials", **{m: m.title() for m in state.catalog.top_materials}}

    def surprise_me() -> None:
        state.touch()
        matches = state.catalog.filter_top_level(
            era_id=state.era_filter,
            object_type=state.object_type_filter,
            maker=state.maker_filter,
            material=state.material_filter,
            query=state.search_query,
        )
        pool = matches or state.catalog.top_level_exhibits
        on_open_detail(random.choice(pool))

    with ui.column().classes("w-full max-w-[1600px] mx-auto px-6 py-5 gap-4"):
        # Filter bar
        with ui.card().classes("w-full p-4 kiosk-subpanel rounded-2xl"):
            with ui.row().classes("w-full items-center gap-3 flex-wrap"):
                search_input = (
                    ui.input(
                        placeholder="Search exhibits, makers, places...",
                        value=state.search_query,
                        on_change=lambda e: _update_filter(state, "search_query", e.value or "", refresh_grid),
                    )
                    .props("outlined clearable dense debounce=250")
                    .classes("min-w-[260px] flex-1")
                )
                search_input.on("focus", state.touch)

                ui.select(
                    options=era_options,
                    value=state.era_filter,
                    label="Era",
                    on_change=lambda e: _update_filter(state, "era_filter", e.value, refresh_grid),
                ).props("outlined dense").classes("min-w-[155px]")

                ui.select(
                    options=type_options,
                    value=state.object_type_filter,
                    label="Object Type",
                    on_change=lambda e: _update_filter(state, "object_type_filter", e.value, refresh_grid),
                ).props("outlined dense").classes("min-w-[180px]")

                ui.select(
                    options=maker_options,
                    value=state.maker_filter,
                    label="Maker",
                    on_change=lambda e: _update_filter(state, "maker_filter", e.value, refresh_grid),
                ).props("outlined dense").classes("min-w-[180px]")

                ui.select(
                    options=material_options,
                    value=state.material_filter,
                    label="Material",
                    on_change=lambda e: _update_filter(state, "material_filter", e.value, refresh_grid),
                ).props("outlined dense").classes("min-w-[160px]")

                ui.button("Surprise Me", icon="casino", on_click=surprise_me).props(
                    "color=secondary"
                ).classes("kiosk-btn-touch")
                ui.button("Clear", icon="restart_alt", on_click=state.reset_filters).props(
                    "outline"
                ).classes("kiosk-btn-touch")

        results_header = ui.row().classes("w-full items-center justify-between")
        grid_container = ui.element("div").classes(
            "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4"
        )
        load_more_row = ui.row().classes("w-full justify-center py-3")

        def refresh_grid() -> None:
            matches = state.catalog.filter_top_level(
                era_id=state.era_filter,
                object_type=state.object_type_filter,
                maker=state.maker_filter,
                material=state.material_filter,
                query=state.search_query,
            )
            visible = matches[: state.wall_limit]

            results_header.clear()
            with results_header:
                ui.label(f"Showing {len(visible)} of {len(matches)} curated exhibits").classes(
                    "text-sm font-semibold opacity-80"
                )
                ui.label("Tap any card to inspect details, parts, and QR link").classes(
                    "text-xs opacity-65"
                )

            grid_container.clear()
            with grid_container:
                if not visible:
                    with ui.card().classes("col-span-full p-8 text-center kiosk-subpanel"):
                        ui.label("No exhibits matched those filters.").classes("text-lg font-bold")
                        ui.button("Reset Filters", on_click=state.reset_filters).props("color=primary").classes(
                            "kiosk-btn-touch mt-3"
                        )
                else:
                    for exhibit in visible:
                        render_exhibit_card(exhibit, state, on_open_detail)

            load_more_row.clear()
            if len(visible) < len(matches):
                with load_more_row:
                    remaining = len(matches) - len(visible)
                    step = min(PAGE_SIZE, remaining)
                    ui.button(
                        f"Load {step} More Exhibits ({remaining} remaining)",
                        icon="expand_more",
                        on_click=lambda: _load_more(state, refresh_grid),
                    ).props("outline size=lg").classes("kiosk-btn-touch px-6")

        refresh_grid()


def _update_filter(state: KioskState, attr: str, value: Any, refresh_cb: Callable[[], None]) -> None:
    """Update one filter field, reset pagination, and redraw the grid."""
    state.touch()
    setattr(state, attr, value)
    state.wall_limit = PAGE_SIZE
    refresh_cb()


def _load_more(state: KioskState, refresh_cb: Callable[[], None]) -> None:
    """Increase Curiosity Wall page limit and redraw cards."""
    state.touch()
    state.wall_limit += PAGE_SIZE
    refresh_cb()
