from __future__ import annotations

from collections.abc import Callable

import customtkinter as ctk

from .. import theme, widgets
from ..icons import icon
from ..theme import Fonts
from .download_row import DownloadRow


class DownloadsPanel(ctk.CTkFrame):
    """The list of downloads, newest first, with an empty state when there are none."""

    def __init__(self, master, fonts: Fonts, limit: int, limits: list[int], on_open_folder: Callable[[], None],
                 on_limit_change: Callable[[int], None], on_clear_finished: Callable[[], None]):
        super().__init__(master, fg_color="transparent")
        self._fonts = fonts
        self._rows: list[DownloadRow] = []
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 8))
        header.grid_columnconfigure(2, weight=1)
        ctk.CTkLabel(header, text="Downloads", font=fonts.heading, text_color=theme.TEXT, height=28).grid(
            row=0, column=0, sticky="w")
        self._count = widgets.chip(header, "0", fonts.section)
        self._count.grid(row=0, column=1, sticky="w", padx=(8, 0))
        ctk.CTkButton(header, text="Clear finished", command=on_clear_finished, font=fonts.small,
                      text_color=theme.MUTED, fg_color="transparent", hover_color=theme.SECONDARY_HOVER, width=100,
                      height=30, corner_radius=8).grid(row=0, column=3, sticky="e", padx=(0, 10))
        # How many download at the same time.
        at_once = ctk.CTkFrame(header, fg_color="transparent")
        at_once.grid(row=0, column=4, sticky="e", padx=(0, 6))
        ctk.CTkLabel(at_once, text="At once", font=fonts.small, text_color=theme.MUTED).pack(side="left", padx=(0, 8))
        self.limit_switch = widgets.segmented(at_once, [str(n) for n in limits],
                                              lambda value: on_limit_change(int(value)), fonts.small, height=30)
        self.limit_switch.set(str(limit))
        self.limit_switch.pack(side="left")
        ctk.CTkButton(header, text="Open folder", image=icon("folder", 16, theme.MUTED), compound="left",
                      command=on_open_folder, font=fonts.small, text_color=theme.MUTED, fg_color="transparent",
                      hover_color=theme.SECONDARY_HOVER, width=110, height=30, corner_radius=8).grid(
            row=0, column=5, sticky="e")

        self._list = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0,
                                            scrollbar_button_color=theme.SECONDARY_HOVER,
                                            scrollbar_button_hover_color=theme.FAINT)
        self._list.grid(row=1, column=0, sticky="nsew")
        self._list.grid_columnconfigure(0, weight=1)

        self._empty = widgets.Card(self._list)
        self._empty.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self._empty, text="", image=icon("download", 26, theme.FAINT), width=56, height=56,
                     corner_radius=16, fg_color=theme.SECONDARY).grid(row=0, column=0, pady=(26, 10))
        ctk.CTkLabel(self._empty, text="No downloads yet", font=fonts.strong, text_color=theme.TEXT).grid(
            row=1, column=0)
        ctk.CTkLabel(self._empty, text="Downloads you start show up here with their progress. "
                                       "Several download at once; add more any time.",
                     font=fonts.small, text_color=theme.MUTED, wraplength=420).grid(row=2, column=0, pady=(2, 26))
        self._refresh()

    def add_row(self, **kwargs) -> DownloadRow:
        row = DownloadRow(self._list, self._fonts, **kwargs)
        self._rows.insert(0, row)
        self._refresh()
        return row

    def remove_row(self, row: DownloadRow) -> None:
        self._rows.remove(row)
        row.destroy()
        self._refresh()

    def _refresh(self) -> None:
        for index, row in enumerate(self._rows):
            row.grid(row=index, column=0, sticky="ew", pady=(0, 10), padx=(0, 4))
        if self._rows:
            self._empty.grid_remove()
        else:
            self._empty.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self._count.configure(text=str(len(self._rows)))
