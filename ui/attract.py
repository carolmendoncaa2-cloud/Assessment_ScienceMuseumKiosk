"""Silent Attract Mode screen for the 16:9 museum kiosk."""

from __future__ import annotations

import random
from typing import Any, Callable

from nicegui import ui

from ui.detail_modal import attach_image_fallback, make_keyboard_accessible
from ui.state import KioskState, resolve_image_src

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SPOTLIGHT_IDENTIFIERS: tuple[str, ...] = (
    "1967-70",
    "1989-530",
    "1983-1438",
    "1974-503",
    "1996-6",
    "2013-62",
    "Y2005.106.1",
    "2021-80",
    "2023-81",
    "2021-559",
)
ROTATE_INTERVAL_SECONDS = 5.0


# ---------------------------------------------------------------------------
# View Renderer
# ---------------------------------------------------------------------------


def render_attract_view(
    state: KioskState,
    on_open_detail: Callable[[dict[str, Any]], None],
) -> None:
    """Render a silent, slow-cycling visual attract screen with clear touch cues."""
    by_ident = {e["identifier"]: e for e in state.catalog.top_level_exhibits}
    highlights = [by_ident[i] for i in SPOTLIGHT_IDENTIFIERS if i in by_ident]
    if len(highlights) < 6:
        highlights = state.catalog.top_level_exhibits[:10]

    mosaic_items = list(highlights[:8])
    random.Random(42).shuffle(mosaic_items)
    idx_holder = {"index": 0}

    wrapper = ui.element("div").classes(
        "w-full min-h-screen flex flex-col justify-between p-8 md:p-12 cursor-pointer kiosk-attract-bg"
    )
    make_keyboard_accessible(
        wrapper,
        "Computing and Data Processing exhibition. Touch or press Enter to begin exploring.",
        lambda: state.navigate("wall", record_history=False),
    )
    with wrapper:
        # Top header
        with ui.row().classes("w-full items-center justify-between"):
            with ui.column().classes("gap-1"):
                ui.label("SCIENCE MUSEUM GROUP COLLECTION").classes(
                    "text-sm font-bold tracking-[0.2em] uppercase opacity-75"
                )
                ui.label("Computing & Data Processing").classes("text-4xl md:text-5xl font-extrabold")
            ui.label(f"{len(state.catalog.top_level_exhibits)} Curated Exhibits • 1830–2023").classes(
                "px-4 py-2 rounded-full text-sm font-semibold kiosk-chip-accent"
            )

        # Center 16:9 split: rotating spotlight + thumbnail collage
        with ui.element("div").classes("w-full grid grid-cols-1 lg:grid-cols-12 gap-8 items-center my-6"):
            spotlight_box = ui.card().classes("lg:col-span-6 p-6 kiosk-card rounded-2xl")
            make_keyboard_accessible(
                spotlight_box,
                "Featured exhibit spotlight. Open details.",
                lambda: on_open_detail(highlights[idx_holder["index"] % len(highlights)]),
                stop_propagation=True,
            )

            with ui.element("div").classes("lg:col-span-6 grid grid-cols-4 gap-3"):
                for item in mosaic_items:
                    with ui.card().classes("p-0 overflow-hidden rounded-xl kiosk-card h-36"):
                        attach_image_fallback(
                            ui.image(resolve_image_src(item)).classes("w-full h-full object-cover"),
                            alt_text=item["title"],
                        )

        def draw_spotlight() -> None:
            item = highlights[idx_holder["index"] % len(highlights)]
            spotlight_box.clear()
            with spotlight_box:
                with ui.row().classes("gap-5 items-center no-wrap"):
                    attach_image_fallback(
                        ui.image(resolve_image_src(item)).classes(
                            "w-48 h-48 object-cover rounded-xl shrink-0 bg-slate-950/60"
                        ),
                        alt_text=item["title"],
                    )
                    with ui.column().classes("gap-2"):
                        ui.label(f"Spotlight • {item['date_display']}").classes(
                            "text-xs font-bold uppercase tracking-wider kiosk-accent-text"
                        )
                        ui.label(item["title"]).classes("text-2xl font-bold leading-snug")
                        ui.label(item["summary"]).classes("text-base opacity-85 line-clamp-3")

        draw_spotlight()

        def advance_spotlight() -> None:
            if state.active_view != "attract":
                return
            idx_holder["index"] += 1
            draw_spotlight()

        state.cancel_attract_timer()
        state.attract_timer = ui.timer(ROTATE_INTERVAL_SECONDS, advance_spotlight)

        # Bottom Touch CTA Bar
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-4"):
            ui.label("From brass gears to microcontrollers — touch anywhere to begin exploring").classes(
                "text-lg opacity-85"
            )
            with ui.row().classes("gap-3"):
                ui.button(
                    "Explore Curiosity Wall",
                    icon="grid_view",
                    on_click=lambda: state.navigate("wall", record_history=False),
                ).props("color=primary size=lg").classes("kiosk-btn-touch kiosk-pulse px-6")
                ui.button(
                    "Timeline (1830–2023)",
                    icon="timeline",
                    on_click=lambda: state.navigate("timeline", record_history=False),
                ).props("outline size=lg").classes("kiosk-btn-touch px-5")
                ui.button(
                    "Story Trails",
                    icon="auto_stories",
                    on_click=lambda: state.navigate("trails", record_history=False),
                ).props("outline size=lg").classes("kiosk-btn-touch px-5")
