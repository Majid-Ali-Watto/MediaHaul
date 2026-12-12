from __future__ import annotations

from collections.abc import Callable

import customtkinter as ctk

from ... import APP_NAME
from ...icon import render_icon
from .. import theme
from ..icons import icon
from ..theme import Fonts

APPEARANCES = {"System": "monitor", "Light": "sun", "Dark": "moon"}


class ThemeSwitch(ctk.CTkFrame):
    """Three icon buttons in a pill: follow the system, light, or dark."""

    def __init__(self, master, selected: str, on_change: Callable[[str], None]):
        super().__init__(master, fg_color=theme.SECONDARY, corner_radius=12)
        self._on_change = on_change
        self._buttons: dict[str, ctk.CTkButton] = {}
        for column, (name, glyph) in enumerate(APPEARANCES.items()):
            button = ctk.CTkButton(self, text="", image=icon(glyph, 16, theme.MUTED), width=34, height=28,
                                   corner_radius=9, hover_color=theme.SECONDARY_HOVER,
                                   command=lambda n=name: self.select(n, notify=True))
            button.grid(row=0, column=column, padx=3, pady=3)
            self._buttons[name] = button
        self.select(selected if selected in APPEARANCES else "System")

    def select(self, name: str, notify: bool = False) -> None:
        for other, button in self._buttons.items():
            chosen = other == name
            button.configure(fg_color=theme.SELECTED if chosen else "transparent",
                             image=icon(APPEARANCES[other], 16, theme.TEXT if chosen else theme.MUTED))
        if notify:
            self._on_change(name)


class Header(ctk.CTkFrame):
    """App logo and name, plus the theme switch."""

    def __init__(self, master, fonts: Fonts, appearance: str, on_appearance: Callable[[str], None]):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(1, weight=1)
        self._logo = ctk.CTkImage(render_icon(80), size=(40, 40))
        ctk.CTkLabel(self, text="", image=self._logo).grid(row=0, column=0, rowspan=2, padx=(0, 12))
        ctk.CTkLabel(self, text=APP_NAME, font=fonts.title, text_color=theme.TEXT, anchor="w", height=24).grid(
            row=0, column=1, sticky="sw")
        ctk.CTkLabel(self, text="Videos, playlists and audio from 1000+ sites", font=fonts.small,
                     text_color=theme.MUTED, anchor="w", height=18).grid(row=1, column=1, sticky="nw")
        ThemeSwitch(self, appearance, on_appearance).grid(row=0, column=2, rowspan=2, sticky="e")
