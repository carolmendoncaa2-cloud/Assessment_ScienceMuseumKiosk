"""NiceGUI entrypoint for the 16:9 Science Museum Computing & Data Processing kiosk."""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from nicegui import app, ui

from ui.attract import render_attract_view
from ui.detail_modal import ExhibitDetailModal
from ui.state import (
    ASSETS_DIR,
    INACTIVITY_COUNTDOWN_SECONDS,
    INACTIVITY_PROMPT_SECONDS,
    KioskState,
    MuseumCatalog,
)
from ui.timeline import render_timeline_view
from ui.trails import render_trails_view
from ui.wall import render_wall_view

# ---------------------------------------------------------------------------
# Constants & Global Catalog
# ---------------------------------------------------------------------------

APP_TITLE = "Science Museum Kiosk — Computing & Data Processing"
DEFAULT_PORT = 8080

KIOSK_CSS = """
:root {
  --kiosk-bg: #0b1120;
  --kiosk-surface: #131c31;
  --kiosk-surface-alt: #1b2742;
  --kiosk-border: rgba(148, 163, 184, 0.24);
  --kiosk-text: #f1f5f9;
  --kiosk-accent: #38bdf8;
  --kiosk-accent-bg: rgba(56, 189, 248, 0.16);
}
body {
  background: var(--kiosk-bg);
  color: var(--kiosk-text);
  margin: 0;
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
.kiosk-root {
  min-height: 100vh;
  background: var(--kiosk-bg);
  color: var(--kiosk-text);
}
.kiosk-root.high-contrast {
  --kiosk-bg: #000000;
  --kiosk-surface: #0a0a0a;
  --kiosk-surface-alt: #141414;
  --kiosk-border: #ffffff;
  --kiosk-text: #ffffff;
  --kiosk-accent: #fde047;
  --kiosk-accent-bg: rgba(253, 224, 71, 0.22);
}
.kiosk-root.large-text {
  font-size: 1.18rem;
}
.kiosk-root.large-text .text-xs {
  font-size: 0.9rem !important;
}
.kiosk-root.large-text .text-sm {
  font-size: 1.05rem !important;
}
.kiosk-attract-bg {
  background: radial-gradient(circle at top right, rgba(56, 189, 248, 0.18), transparent 45%), var(--kiosk-bg);
}
.kiosk-topbar {
  background: var(--kiosk-surface);
  border-bottom: 1px solid var(--kiosk-border);
}
.kiosk-card {
  background: var(--kiosk-surface) !important;
  color: var(--kiosk-text) !important;
  border: 1px solid var(--kiosk-border);
}
.kiosk-card:hover {
  border-color: var(--kiosk-accent);
  transform: translateY(-2px);
}
.kiosk-subpanel, .kiosk-modal {
  background: var(--kiosk-surface-alt) !important;
  color: var(--kiosk-text) !important;
  border: 1px solid var(--kiosk-border);
}
.kiosk-trail-active {
  background: var(--kiosk-accent-bg) !important;
  color: var(--kiosk-text) !important;
  border: 2px solid var(--kiosk-accent);
}
.kiosk-badge-date {
  background: rgba(15, 23, 42, 0.85);
  color: #f8fafc;
}
.kiosk-badge-parts {
  background: var(--kiosk-accent);
  color: #0f172a;
}
.kiosk-chip-muted {
  background: rgba(148, 163, 184, 0.18);
  color: var(--kiosk-text);
}
.kiosk-chip-accent {
  background: var(--kiosk-accent-bg);
  color: var(--kiosk-accent);
}
.kiosk-accent-text {
  color: var(--kiosk-accent);
}
.kiosk-btn-touch {
  min-width: 48px;
  min-height: 48px;
}
.kiosk-qr-svg {
  width: 96px;
  height: 96px;
  background: #ffffff;
  border-radius: 8px;
  padding: 4px;
}
@keyframes kioskPulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.45); }
  50% { box-shadow: 0 0 0 10px rgba(56, 189, 248, 0); }
}
.kiosk-pulse {
  animation: kioskPulse 2.4s infinite;
}
"""

CATALOG = MuseumCatalog()


# ---------------------------------------------------------------------------
# Page Setup & UI Helpers
# ---------------------------------------------------------------------------


def configure_static_assets(assets_dir: Path = ASSETS_DIR) -> None:
    """Mount local /assets directory so cached thumbnails and SVG fallback serve offline."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    app.add_static_files("/assets", str(assets_dir))


@ui.page("/", title=APP_TITLE)
def kiosk_page() -> None:
    """Render the single-page NiceGUI museum kiosk experience for each visitor session."""
    ui.add_head_html(f"<style>{KIOSK_CSS}</style>")

    state = KioskState(catalog=CATALOG)
    detail_modal = ExhibitDetailModal(state)
    state.on_open_detail = detail_modal.open

    root = ui.element("div").classes("kiosk-root w-full")
    root.on("pointerdown", state.touch, throttle=1.0)
    root.on("wheel", state.touch, throttle=1.0)
    root.on("keydown", state.touch, throttle=1.0)
    idle_dialog = ui.dialog()
    idle_state = {"prompt_open": False, "countdown": INACTIVITY_COUNTDOWN_SECONDS}
    idle_countdown_label: ui.label | None = None

    with idle_dialog:
        with ui.card().classes("kiosk-modal p-6 max-w-md text-center gap-4"):
            ui.label("Still exploring?").classes("text-2xl font-extrabold")
            idle_countdown_label = ui.label(
                f"Returning to the start screen in {INACTIVITY_COUNTDOWN_SECONDS}s..."
            ).classes("text-base opacity-85")
            with ui.row().classes("w-full justify-center gap-3"):
                ui.button(
                    "Yes, Keep Exploring",
                    icon="touch_app",
                    on_click=lambda: _keep_exploring(),
                ).props("color=primary size=lg").classes("kiosk-btn-touch")
                ui.button(
                    "Start Over",
                    icon="home",
                    on_click=lambda: _force_reset(),
                ).props("outline size=lg").classes("kiosk-btn-touch")

    def _keep_exploring() -> None:
        idle_state["prompt_open"] = False
        idle_state["countdown"] = INACTIVITY_COUNTDOWN_SECONDS
        idle_dialog.close()
        state.touch()

    def _force_reset() -> None:
        idle_state["prompt_open"] = False
        idle_state["countdown"] = INACTIVITY_COUNTDOWN_SECONDS
        idle_dialog.close()
        detail_modal.dialog.close()
        state.reset_session()

    def apply_accessibility_classes() -> None:
        root.classes(
            add=" ".join(
                cls
                for cls, enabled in (
                    ("high-contrast", state.high_contrast),
                    ("large-text", state.large_text),
                )
                if enabled
            ),
            remove=" ".join(
                cls
                for cls, enabled in (
                    ("high-contrast", not state.high_contrast),
                    ("large-text", not state.large_text),
                )
                if enabled
            ),
        )

    def toggle_contrast() -> None:
        state.touch()
        state.high_contrast = not state.high_contrast
        apply_accessibility_classes()

    def toggle_large_text() -> None:
        state.touch()
        state.large_text = not state.large_text
        apply_accessibility_classes()

    def render_shell() -> None:
        apply_accessibility_classes()
        root.clear()
        with root:
            if state.active_view == "attract":
                render_attract_view(state, detail_modal.open)
                return

            # Persistent Top Bar
            with ui.row().classes("w-full items-center justify-between px-6 py-3 gap-3 kiosk-topbar flex-wrap"):
                with ui.row().classes("items-center gap-2"):
                    ui.button("Home", icon="home", on_click=lambda: state.navigate("attract")).props(
                        "outline"
                    ).classes("kiosk-btn-touch")
                    ui.button("Back", icon="arrow_back", on_click=state.go_back).props("outline").classes(
                        "kiosk-btn-touch"
                    )
                    ui.label("Computing & Data Processing").classes("text-lg font-extrabold pl-2 hidden sm:block")

                with ui.row().classes("items-center gap-2 flex-wrap"):
                    for view_id, label, icon in (
                        ("wall", "Curiosity Wall", "grid_view"),
                        ("timeline", "Timeline", "timeline"),
                        ("trails", "Story Trails", "auto_stories"),
                    ):
                        props = "color=primary" if state.active_view == view_id else "outline"
                        ui.button(
                            label,
                            icon=icon,
                            on_click=lambda _, v=view_id: state.navigate(v),
                        ).props(props).classes("kiosk-btn-touch")

                with ui.row().classes("items-center gap-2"):
                    ui.button("Aa Text", on_click=toggle_large_text).props("outline").classes("kiosk-btn-touch")
                    ui.button("Contrast", icon="contrast", on_click=toggle_contrast).props("outline").classes(
                        "kiosk-btn-touch"
                    )

            # Active Page Content
            if state.active_view == "wall":
                render_wall_view(state, detail_modal.open)
            elif state.active_view == "timeline":
                render_timeline_view(state, detail_modal.open)
            elif state.active_view == "trails":
                render_trails_view(state, detail_modal.open)

    state.on_change = render_shell
    render_shell()

    def check_inactivity() -> None:
        if state.active_view == "attract":
            return
        elapsed = time.monotonic() - state.last_activity
        if not idle_state["prompt_open"] and elapsed >= INACTIVITY_PROMPT_SECONDS:
            idle_state["prompt_open"] = True
            idle_state["countdown"] = INACTIVITY_COUNTDOWN_SECONDS
            if idle_countdown_label is not None:
                idle_countdown_label.set_text(
                    f"Returning to the start screen in {idle_state['countdown']}s..."
                )
            idle_dialog.open()
        elif idle_state["prompt_open"]:
            idle_state["countdown"] -= 1
            if idle_state["countdown"] <= 0:
                _force_reset()
            elif idle_countdown_label is not None:
                idle_countdown_label.set_text(
                    f"Returning to the start screen in {idle_state['countdown']}s..."
                )

    ui.timer(1.0, check_inactivity)


def main() -> None:
    """Parse CLI arguments and launch the NiceGUI kiosk web server."""
    parser = argparse.ArgumentParser(description="Run the NiceGUI Science Museum Kiosk application.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", DEFAULT_PORT)))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--reload", action="store_true", help="Enable NiceGUI auto-reload for development.")
    args = parser.parse_args()

    configure_static_assets()
    ui.run(
        title=APP_TITLE,
        host=args.host,
        port=args.port,
        reload=args.reload,
        show=False,
        dark=True,
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
