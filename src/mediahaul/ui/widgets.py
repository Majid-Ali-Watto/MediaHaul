"""Styled widget factories and helpers, so every component draws things the same way."""

from __future__ import annotations

from collections.abc import Callable

import customtkinter as ctk

from . import theme
from .icons import icon


class Card(ctk.CTkFrame):
    """A rounded, bordered panel. Components subclass it."""

    def __init__(self, master, corner_radius: int = 18, **kwargs):
        super().__init__(master, fg_color=theme.CARD, border_color=theme.CARD_BORDER, border_width=1,
                         corner_radius=corner_radius, **kwargs)
        self.grid_columnconfigure(0, weight=1)


def section_label(parent, text: str, font: ctk.CTkFont) -> ctk.CTkLabel:
    return ctk.CTkLabel(parent, text=text.upper(), font=font, text_color=theme.MUTED, anchor="w", height=16)


def button(parent, text: str, command: Callable, font: ctk.CTkFont, primary: bool = False,
           icon_name: str | None = None, **kwargs) -> ctk.CTkButton:
    kwargs.setdefault("height", 38)
    kwargs.setdefault("corner_radius", 10)
    color = (theme.WHITE, theme.WHITE) if primary else theme.TEXT
    return ctk.CTkButton(
        parent, text=text, command=command, font=font,
        image=icon(icon_name, 16, color) if icon_name else None, compound="left",
        fg_color=theme.ACCENT if primary else theme.SECONDARY,
        hover_color=theme.ACCENT_HOVER if primary else theme.SECONDARY_HOVER,
        text_color=color, text_color_disabled=theme.MUTED, **kwargs)


def icon_button(parent, icon_name: str, command: Callable, color=theme.MUTED, size: int = 34) -> ctk.CTkButton:
    """A square, borderless button showing only an icon."""
    return ctk.CTkButton(parent, text="", image=icon(icon_name, 18, color), command=command, width=size,
                         height=size, corner_radius=size // 2 - 4, fg_color="transparent",
                         hover_color=theme.SECONDARY_HOVER)


def entry(parent, font: ctk.CTkFont, **kwargs) -> ctk.CTkEntry:
    kwargs.setdefault("height", 38)
    kwargs.setdefault("fg_color", theme.FIELD)
    kwargs.setdefault("border_width", 1)
    return ctk.CTkEntry(parent, corner_radius=10, border_color=theme.FIELD_BORDER, text_color=theme.TEXT,
                        placeholder_text_color=theme.FAINT, font=font, **kwargs)


def segmented(parent, values: list[str], command: Callable[[str], None], font: ctk.CTkFont,
              **kwargs) -> ctk.CTkSegmentedButton:
    """A pill-shaped switch between a few options."""
    return ctk.CTkSegmentedButton(
        parent, values=values, command=command, corner_radius=10, border_width=3, font=font,
        fg_color=theme.SECONDARY, unselected_color=theme.SECONDARY, unselected_hover_color=theme.SECONDARY_HOVER,
        selected_color=theme.SELECTED, selected_hover_color=theme.SELECTED, text_color=theme.TEXT,
        text_color_disabled=theme.MUTED, **kwargs)


def chip(parent, text: str, font: ctk.CTkFont, fg=theme.SECONDARY, text_color=theme.MUTED) -> ctk.CTkLabel:
    """A small rounded tag, such as "PLAYLIST" or "Up to 1080p"."""
    return ctk.CTkLabel(parent, text=text, font=font, fg_color=fg, text_color=text_color, corner_radius=6,
                        height=22, padx=8)


def notice(parent, text: str, font: ctk.CTkFont) -> ctk.CTkLabel:
    """A yellow banner for something the user should fix."""
    return ctk.CTkLabel(parent, text=text, font=font, fg_color=theme.WARNING_BG, text_color=theme.WARNING_TEXT,
                        corner_radius=12, justify="left", anchor="w", wraplength=760)


def elide(text: str, font: ctk.CTkFont, width: int) -> str:
    """`text` cut to fit `width` pixels, ending in "…" when shortened."""
    if width <= 0 or font.measure(text) <= width:
        return text
    low, high = 0, len(text)
    while low < high:  # longest prefix that fits with the ellipsis
        middle = (low + high + 1) // 2
        if font.measure(text[:middle].rstrip() + "…") <= width:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip() + "…"
