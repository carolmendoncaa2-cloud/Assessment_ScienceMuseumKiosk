"""Reusable exhibit components: cards, detail modal, pagination, a11y, and QR handoff."""

from __future__ import annotations

import html
import io
from typing import Any, Callable

import qrcode
import qrcode.image.svg
from nicegui import ui

from ui.state import (
    PAGE_SIZE,
    PLACEHOLDER_IMAGE,
    KioskState,
    is_safe_uid,
    log_kiosk_event,
    resolve_image_src,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SMG_OBJECT_BASE_URL = "https://collection.sciencemuseumgroup.org.uk/objects"


# ---------------------------------------------------------------------------
# Shared UI, Accessibility & QR Helpers
# ---------------------------------------------------------------------------


def escape_prop(value: str) -> str:
    """Escape text for safe inclusion inside Quasar/HTML quoted props."""
    return html.escape(value, quote=True)


def attach_activity_listeners(element: ui.element, state: KioskState) -> ui.element:
    """Bind throttled pointer, wheel, and keyboard activity handlers to reset idle timer."""
    element.on("pointerdown", state.touch, throttle=1.0)
    element.on("wheel", state.touch, throttle=1.0)
    element.on("keydown", state.touch, throttle=1.0)
    return element


def make_keyboard_accessible(
    element: ui.element,
    aria_label: str,
    on_activate: Callable[[], None],
    stop_propagation: bool = False,
) -> ui.element:
    """Make a clickable container keyboard-focusable and screen-reader accessible."""
    safe_label = escape_prop(aria_label)
    element.props(f'tabindex="0" role="button" aria-label="{safe_label}"')
    click_event = "click.stop" if stop_propagation else "click"
    enter_event = "keydown.enter.prevent.stop" if stop_propagation else "keydown.enter.prevent"
    space_event = "keydown.space.prevent.stop" if stop_propagation else "keydown.space.prevent"
    element.on(click_event, lambda _: on_activate())
    element.on(enter_event, lambda _: on_activate())
    element.on(space_event, lambda _: on_activate())
    return element


def attach_image_fallback(img: ui.image, alt_text: str | None = None) -> ui.image:
    """Attach alt text and client-side error fallback to the local offline SVG."""
    if alt_text:
        img.props(f'alt="{escape_prop(alt_text)}"')

    def _on_error() -> None:
        if img.source != PLACEHOLDER_IMAGE:
            img.set_source(PLACEHOLDER_IMAGE)

    img.on("error", _on_error)
    return img


def render_load_more_control(
    container: ui.element,
    total_count: int,
    visible_count: int,
    noun: str,
    on_load_more: Callable[[], None],
) -> None:
    """Render shared pagination button when more exhibits remain to be displayed."""
    container.clear()
    if visible_count < total_count:
        remaining = total_count - visible_count
        step = min(PAGE_SIZE, remaining)
        with container:
            ui.button(
                f"Load {step} More {noun} ({remaining} remaining)",
                icon="expand_more",
                on_click=on_load_more,
            ).props("outline size=lg").classes("kiosk-btn-touch px-6")


def build_qr_svg(uid: str) -> str:
    """Generate a crisp inline SVG QR code linking to the Science Museum object page."""
    if not is_safe_uid(uid):
        raise ValueError(f"Unsafe exhibit uid for QR generation: {uid!r}")
    target_url = f"{SMG_OBJECT_BASE_URL}/{uid}"
    img = qrcode.make(
        target_url,
        image_factory=qrcode.image.svg.SvgPathImage,
        box_size=8,
        border=2,
    )
    buf = io.BytesIO()
    img.save(buf)
    svg_text = buf.getvalue().decode("utf-8")
    return svg_text.replace(
        "<svg ",
        '<svg class="kiosk-qr-svg" role="img" aria-label="QR code to save exhibit on phone" ',
        1,
    )


def render_exhibit_card(
    exhibit: dict[str, Any],
    state: KioskState,
    on_open: Callable[[dict[str, Any]], None],
    badge_text: str | None = None,
) -> None:
    """Render a touch- and keyboard-accessible exhibit card across Wall, Timeline, and Trails."""
    child_count = len(state.catalog.get_children(exhibit))
    img_src = resolve_image_src(exhibit)
    aria = f"{exhibit['title']}, {exhibit['date_display']}. Open exhibit details."

    card = ui.card().classes("kiosk-card cursor-pointer overflow-hidden transition-all")
    make_keyboard_accessible(card, aria, lambda item=exhibit: on_open(item))
    with card:
        with ui.element("div").classes("relative w-full h-44 bg-slate-900/60 overflow-hidden"):
            attach_image_fallback(
                ui.image(img_src).classes("w-full h-full object-cover"),
                alt_text=exhibit["title"],
            )
            ui.label(exhibit["date_display"]).classes(
                "absolute top-2 left-2 px-2.5 py-1 rounded-full text-xs font-semibold kiosk-badge-date"
            )
            if child_count > 0:
                ui.label(f"+{child_count} parts").classes(
                    "absolute top-2 right-2 px-2.5 py-1 rounded-full text-xs font-semibold kiosk-badge-parts"
                )
            elif badge_text:
                ui.label(badge_text).classes(
                    "absolute top-2 right-2 px-2.5 py-1 rounded-full text-xs font-semibold kiosk-badge-parts"
                )

        with ui.column().classes("p-4 gap-1.5 w-full"):
            ui.label(exhibit["title"]).classes("font-bold leading-snug line-clamp-2 kiosk-card-title")
            ui.label(exhibit["summary"]).classes("text-sm opacity-80 line-clamp-2")
            with ui.row().classes("gap-1.5 flex-wrap pt-1"):
                for obj_type in exhibit["object_types"][:2]:
                    ui.label(obj_type).classes("text-xs px-2 py-0.5 rounded kiosk-chip-muted")
                if exhibit["makers_canonical"]:
                    ui.label(exhibit["makers_canonical"][0]).classes("text-xs px-2 py-0.5 rounded kiosk-chip-accent")


# ---------------------------------------------------------------------------
# Exhibit Detail Modal
# ---------------------------------------------------------------------------


class ExhibitDetailModal:
    """16:9 two-column exhibit modal with progressive disclosure, parts drill-down, and QR."""

    def __init__(self, state: KioskState) -> None:
        """Create a reusable NiceGUI dialog bound to session state."""
        self.state = state
        self.dialog = ui.dialog().props("maximized=false")
        with self.dialog:
            self.container = ui.card().classes("kiosk-modal w-[90vw] max-w-5xl p-0 overflow-hidden")
            attach_activity_listeners(self.container, state)

    def open(self, exhibit: dict[str, Any]) -> None:
        """Populate and display the detail modal for the selected exhibit."""
        self.state.touch()
        log_kiosk_event("open_exhibit", {"uid": exhibit["uid"], "identifier": exhibit["identifier"]})
        self.container.clear()

        children = self.state.catalog.get_children(exhibit)
        parent = (
            self.state.catalog.by_uid.get(exhibit["parent_uid"])
            if exhibit.get("parent_uid")
            else None
        )

        with self.container:
            # Header bar
            with ui.row().classes("w-full items-center justify-between px-6 py-4 border-b border-slate-700/40"):
                with ui.column().classes("gap-0.5"):
                    ui.label(exhibit["title"]).classes("text-xl font-bold leading-tight")
                    ui.label(f"Accession {exhibit['identifier']} • {exhibit['date_display']}").classes(
                        "text-sm opacity-75"
                    )
                with ui.row().classes("gap-2 items-center"):
                    if parent and parent["licence_verified"] and parent["curatorial_included"]:
                        ui.button(
                            f"Parent: {parent['identifier']}",
                            icon="arrow_upward",
                            on_click=lambda _, p=parent: self.open(p),
                        ).props("outline").classes("kiosk-btn-touch")
                    ui.button("Close", icon="close", on_click=self._close).props("color=primary").classes(
                        "kiosk-btn-touch"
                    )

            # Two-column 16:9 content body
            with ui.element("div").classes("w-full grid grid-cols-1 md:grid-cols-12 gap-6 p-6 max-h-[75vh] overflow-y-auto"):
                # Left column: Photo + Attribution + QR
                with ui.column().classes("md:col-span-5 gap-4"):
                    attach_image_fallback(
                        ui.image(resolve_image_src(exhibit)).classes(
                            "w-full h-64 object-contain rounded-xl bg-slate-950/60 p-2"
                        ),
                        alt_text=exhibit["title"],
                    )
                    with ui.card().classes("w-full p-3 kiosk-subpanel gap-1"):
                        ui.label("Image Attribution & Licence").classes(
                            "text-xs font-bold uppercase tracking-wide opacity-75"
                        )
                        ui.label(f"Credit: {exhibit['image_credit']}").classes("text-xs")
                        ui.label(f"Copyright: {exhibit['image_copyright']}").classes("text-xs")
                        ui.label(f"Licence: {exhibit['image_licence']}").classes("text-xs font-semibold")

                    # QR code "Send to Phone"
                    with ui.card().classes("w-full p-3 kiosk-subpanel"):
                        with ui.row().classes("items-center gap-3 no-wrap"):
                            ui.html(build_qr_svg(exhibit["uid"])).classes("shrink-0")
                            with ui.column().classes("gap-1"):
                                ui.label("Send to Your Phone").classes("text-sm font-bold")
                                ui.label(
                                    "Scan to open this exhibit on the Science Museum Group website and read more later."
                                ).classes("text-xs opacity-80")

                # Right column: Summary + Progressive Disclosure + Components
                with ui.column().classes("md:col-span-7 gap-4"):
                    ui.label(exhibit["description"]).classes("text-base leading-relaxed")

                    with ui.row().classes("gap-2 flex-wrap"):
                        for obj_type in exhibit["object_types"]:
                            ui.label(obj_type).classes("px-3 py-1 rounded-full text-xs font-semibold kiosk-chip-accent")

                    with ui.expansion("More Curatorial Details", icon="info", value=True).classes(
                        "w-full kiosk-subpanel rounded-xl"
                    ):
                        with ui.column().classes("gap-2 p-2 text-sm"):
                            makers = ", ".join(exhibit["makers_display"]) or "Unknown maker"
                            places = " | ".join(exhibit["places"]) or "Unknown place"
                            materials = ", ".join(exhibit["materials"]) or "Not recorded"
                            ui.label(f"Maker(s): {makers}")
                            ui.label(f"Origin / Place: {places}")
                            ui.label(f"Materials: {materials}")
                            ui.label(f"Catalog UID: {exhibit['uid']}")

                    if children:
                        with ui.expansion(
                            f"Parts & Items in This Set ({len(children)})",
                            icon="layers",
                            value=len(children) <= 6,
                        ).classes("w-full kiosk-subpanel rounded-xl"):
                            with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-2 gap-2 p-2"):
                                for child in children[:24]:
                                    child_card = ui.card().classes(
                                        "p-2.5 cursor-pointer kiosk-subpanel hover:opacity-90"
                                    )
                                    make_keyboard_accessible(
                                        child_card,
                                        f"{child['title']} ({child['identifier']})",
                                        lambda c=child: self.open(c),
                                    )
                                    with child_card:
                                        with ui.row().classes("items-center gap-2 no-wrap"):
                                            attach_image_fallback(
                                                ui.image(resolve_image_src(child)).classes(
                                                    "w-12 h-12 object-cover rounded shrink-0"
                                                ),
                                                alt_text=child["title"],
                                            )
                                            with ui.column().classes("gap-0.5 min-w-0"):
                                                ui.label(child["title"]).classes("text-xs font-bold line-clamp-1")
                                                ui.label(child["identifier"]).classes("text-xs opacity-70")
                                if len(children) > 24:
                                    ui.label(
                                        f"Showing first 24 of {len(children)} parts in this set."
                                    ).classes("text-xs opacity-75 col-span-full pt-1")

        self.dialog.open()

    def _close(self) -> None:
        """Close the modal and refresh activity timer."""
        self.state.touch()
        self.dialog.close()
