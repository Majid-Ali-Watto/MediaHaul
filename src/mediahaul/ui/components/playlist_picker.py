from __future__ import annotations

from collections.abc import Callable

import customtkinter as ctk

from ...core import PlaylistEntry, format_duration
from .. import theme, widgets
from ..check_list import CheckList
from ..theme import Fonts
from .dialog import make_modal


class PlaylistPicker(ctk.CTkToplevel):
    """A dialog for choosing which of a playlist's videos to download.

    Calls on_done with the chosen 1-based positions when the user confirms; closing or Cancel changes nothing.
    Nothing is looked up: the list is the one the link's preview already has.
    """

    def __init__(self, master, fonts: Fonts, title: str, entries: list[PlaylistEntry], selected: set[int],
                 on_done: Callable[[set[int]], None]):
        super().__init__(master, fg_color=theme.BG)
        self.title("Choose videos")
        self.geometry("600x640")
        self.minsize(480, 420)
        self.transient(master)
        self._on_done = on_done
        self._entries = entries
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=22, pady=(20, 12))
        head.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(head, text="Choose videos", font=fonts.heading, text_color=theme.TEXT, anchor="w").grid(
            row=0, column=0, sticky="ew")
        ctk.CTkLabel(head, text=widgets.elide(title, fonts.small, 540), font=fonts.small, text_color=theme.MUTED,
                     anchor="w").grid(row=1, column=0, sticky="ew")

        tools = ctk.CTkFrame(self, fg_color="transparent")
        tools.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 10))
        tools.grid_columnconfigure(0, weight=1)
        self._filter = widgets.entry(tools, fonts.body, placeholder_text="Filter by title", height=36)
        self._filter.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self._filter.bind("<KeyRelease>", lambda e: self._apply_filter())
        widgets.button(tools, "Select all", lambda: self._set_visible(True), fonts.small, width=88, height=36).grid(
            row=0, column=1, padx=(0, 6))
        widgets.button(tools, "Select none", lambda: self._set_visible(False), fonts.small, width=96,
                       height=36).grid(row=0, column=2)

        rows = [(e.index, f"{e.index}.  {e.title}", format_duration(e.duration) if e.duration else "")
                for e in entries]
        self._list = CheckList(self, fonts.body, fonts.small, rows, selected, on_change=self._update_count)
        self._list.grid(row=2, column=0, sticky="nsew", padx=22)

        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.grid(row=3, column=0, sticky="ew", padx=22, pady=16)
        foot.grid_columnconfigure(0, weight=1)
        self._count = ctk.CTkLabel(foot, text="", font=fonts.small, text_color=theme.MUTED, anchor="w")
        self._count.grid(row=0, column=0, sticky="w")
        widgets.button(foot, "Cancel", self.close, fonts.button, width=96).grid(row=0, column=1, padx=(0, 8))
        self._done = widgets.button(foot, "Done", self._confirm, fonts.button, primary=True, icon_name="check",
                                    width=150)
        self._done.grid(row=0, column=2)
        self._update_count()

        self.bind("<Escape>", lambda e: self.close())
        self.bind("<Return>", lambda e: self._confirm())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(100, lambda: make_modal(self))  # once visible

    def close(self) -> None:
        self.grab_release()
        self.destroy()

    @property
    def selected(self) -> set[int]:
        return set(self._list.checked)

    def _visible(self) -> list[int]:
        needle = self._filter.get().strip().lower()
        return [e.index for e in self._entries if not needle or needle in e.title.lower()]

    def _apply_filter(self) -> None:
        self._list.show(self._visible())

    def _set_visible(self, value: bool) -> None:
        """Select all and Select none act on the rows the filter shows."""
        self._list.set_checked(set(self._visible()), value)
        self._update_count()

    def _update_count(self) -> None:
        count, total = len(self.selected), len(self._entries)
        self._count.configure(text=f"{count} of {total} selected")
        self._done.configure(state="normal" if count else "disabled",
                             text="Choose all" if count == total else f"Choose {count}")

    def _confirm(self) -> None:
        if self.selected:
            self._on_done(self.selected)
            self.close()
