from __future__ import annotations

import os
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from ...core import AUDIO, BEST, BROWSERS, VIDEO
from ...system.launch import folder_chooser_command, run_folder_chooser
from .. import theme, widgets
from ..icons import icon
from ..theme import Fonts
from .media_preview import MediaPreview


class Composer(widgets.Card):
    """Where a download is set up: the link bar, its preview, and the format, quality and folder choices."""

    def __init__(self, master, fonts: Fonts, ffmpeg: bool, mode: str, whole_playlist: bool, folder: str, browser: str,
                 on_preview: Callable[[], None], on_paste: Callable[[], None], on_download: Callable[[], None],
                 on_mode_change: Callable[[str], None], on_quality_change: Callable[[str], None],
                 on_playlist_toggle: Callable[[bool], None], on_choose_videos: Callable[[], None],
                 on_browser_change: Callable[[str], None]):
        super().__init__(master)
        self._fonts = fonts
        self._mode = mode
        self._on_mode_change = on_mode_change
        self._on_playlist_toggle = on_playlist_toggle
        self._quality = tk.StringVar()
        self._whole_playlist = tk.BooleanVar(value=whole_playlist)
        self._folder = folder
        self._on_browser_change = on_browser_change
        self._browser_labels = {"": "No browser", **BROWSERS}
        self._browser = tk.StringVar(value=self._browser_labels.get(browser, "No browser"))

        # Link bar: one rounded field holding an icon, the entry and the Paste button.
        bar = ctk.CTkFrame(self, fg_color=theme.FIELD, border_color=theme.FIELD_BORDER, border_width=1,
                           corner_radius=14, height=54)
        bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 0))
        bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(bar, text="", image=icon("link", 18, theme.FAINT)).grid(row=0, column=0, padx=(16, 4))
        self.entry = widgets.entry(bar, fonts.body, height=46, border_width=0, fg_color=theme.FIELD,
                                   placeholder_text="Paste a video or playlist link")
        self.entry.grid(row=0, column=1, sticky="ew", pady=4)
        self.entry.bind("<Return>", lambda e: on_preview())
        self.entry.bind("<Escape>", lambda e: self.set_url(""))
        widgets.button(bar, "Paste", on_paste, fonts.button, icon_name="paste", width=92, height=38,
                       corner_radius=10).grid(row=0, column=2, padx=(4, 8), pady=7)

        self.preview = MediaPreview(self, fonts, on_choose_videos)
        self.preview.grid(row=1, column=0, sticky="ew", padx=20, pady=18)

        ctk.CTkFrame(self, height=1, fg_color=theme.DIVIDER, corner_radius=0).grid(row=2, column=0, sticky="ew")

        # Choices and the Download button.
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=3, column=0, sticky="ew", padx=20, pady=(16, 4))
        row.grid_columnconfigure(3, weight=1)
        for column, label in enumerate(("Format", "Quality", "Save to")):
            widgets.section_label(row, label, fonts.section).grid(row=0, column=column, sticky="w",
                                                                  padx=(0, 12), pady=(0, 6))
        self._mode_labels = {VIDEO: "Video", AUDIO: "Audio (MP3)" if ffmpeg else "Audio (M4A)"}
        self.mode_switch = widgets.segmented(row, list(self._mode_labels.values()), self._mode_selected,
                                             fonts.small, width=190, height=40)
        self.mode_switch.set(self._mode_labels[mode])
        self.mode_switch.grid(row=1, column=0, sticky="w", padx=(0, 12))

        self.quality_menu = ctk.CTkOptionMenu(
            row, variable=self._quality, values=[BEST], command=on_quality_change, width=124, height=40,
            corner_radius=10, font=fonts.body, dropdown_font=fonts.body, fg_color=theme.SECONDARY,
            button_color=theme.SECONDARY, button_hover_color=theme.SECONDARY_HOVER, text_color=theme.TEXT,
            dropdown_fg_color=theme.CARD, dropdown_hover_color=theme.SECONDARY, dropdown_text_color=theme.TEXT)
        self.quality_menu.grid(row=1, column=1, sticky="w", padx=(0, 12))

        self.folder_button = widgets.button(row, "", self.choose_folder, fonts.body, icon_name="folder",
                                            width=150, height=40, anchor="w")
        self.folder_button.configure(font=fonts.body)
        self.folder_button.grid(row=1, column=2, sticky="w")
        self._show_folder()

        self.download_button = widgets.button(row, "Download", on_download, fonts.big_button, primary=True,
                                              icon_name="download", width=156, height=44, corner_radius=12)
        self.download_button.grid(row=0, column=4, rowspan=2, sticky="se")

        extras = ctk.CTkFrame(self, fg_color="transparent")
        extras.grid(row=4, column=0, sticky="ew", padx=20, pady=(10, 16))
        extras.grid_columnconfigure(0, weight=1)
        self.playlist_switch = ctk.CTkSwitch(
            extras, text="Download the whole playlist when a link is part of one", variable=self._whole_playlist,
            onvalue=True, offvalue=False, command=self._playlist_toggled, font=fonts.small,
            text_color=theme.MUTED, progress_color=theme.ACCENT, fg_color=theme.SECONDARY_HOVER,
            button_color=theme.WHITE, button_hover_color="#f2f2f2", switch_width=36, switch_height=20,
            border_width=3)
        self.playlist_switch.grid(row=0, column=0, sticky="w")
        self._style_switch()

        # Sites that need an account get the cookies of a browser the user is signed in with.
        ctk.CTkLabel(extras, text="Sign in with", font=fonts.small, text_color=theme.MUTED).grid(
            row=0, column=1, padx=(12, 8))
        self.browser_menu = ctk.CTkOptionMenu(
            extras, variable=self._browser, values=list(self._browser_labels.values()), command=self._browser_chosen,
            width=118, height=30, corner_radius=8, font=fonts.small, dropdown_font=fonts.body,
            fg_color=theme.SECONDARY, button_color=theme.SECONDARY, button_hover_color=theme.SECONDARY_HOVER,
            text_color=theme.TEXT, dropdown_fg_color=theme.CARD, dropdown_hover_color=theme.SECONDARY,
            dropdown_text_color=theme.TEXT)
        self.browser_menu.grid(row=0, column=2)

    # ---- link ----

    @property
    def url(self) -> str:
        return self.entry.get().strip()

    def set_url(self, text: str) -> None:
        self.entry.delete(0, "end")
        if text:
            self.entry.insert(0, text)

    def focus(self) -> None:
        self.entry.focus_set()

    # ---- choices ----

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def quality(self) -> str:
        return self._quality.get()

    @property
    def whole_playlist(self) -> bool:
        return self._whole_playlist.get()

    @property
    def folder(self) -> str:
        return self._folder

    @property
    def browser(self) -> str:
        """The browser to sign in with, as yt-dlp names it; "" for none."""
        return next(name for name, label in self._browser_labels.items() if label == self._browser.get())

    def set_qualities(self, choices: list[str], selected: str) -> None:
        self.quality_menu.configure(values=choices)
        self._quality.set(selected if selected in choices else choices[0])

    def choose_folder(self) -> None:
        initial = self._folder if os.path.isdir(self._folder) else os.path.expanduser("~")
        command = folder_chooser_command(initial, "Save downloads to")
        if command is None:
            self._folder_chosen(filedialog.askdirectory(parent=self, initialdir=initial, title="Save downloads to"))
            return
        # The desktop's dialog runs as its own program; waiting on a thread keeps this window drawing.
        result: list = []

        def wait():
            try:
                result.append(run_folder_chooser(command))
            except OSError:
                result.append(OSError)

        def check():
            if not result:
                self.after(100, check)
                return
            self.folder_button.configure(state="normal")
            if result[0] is OSError:  # couldn't start it after all
                self._folder_chosen(filedialog.askdirectory(parent=self, initialdir=initial,
                                                            title="Save downloads to"))
            else:
                self._folder_chosen(result[0])

        self.folder_button.configure(state="disabled")
        threading.Thread(target=wait, daemon=True).start()
        check()

    def _folder_chosen(self, folder: str | None) -> None:
        if folder:
            self._folder = os.path.normpath(folder)
            self._show_folder()

    def _show_folder(self) -> None:
        name = Path(self._folder).name or self._folder
        self.folder_button.configure(text=" " + widgets.elide(name, self._fonts.body, 104))

    def _mode_selected(self, label: str) -> None:
        self._mode = next(mode for mode, text in self._mode_labels.items() if text == label)
        self._on_mode_change(self._mode)

    def _browser_chosen(self, label: str) -> None:
        self._on_browser_change(self.browser)

    def _playlist_toggled(self) -> None:
        self._style_switch()
        self._on_playlist_toggle(self.whole_playlist)

    def _style_switch(self) -> None:
        # A border in the track's colour insets the white knob, keeping it visible on a white card.
        self.playlist_switch.configure(border_color=theme.ACCENT if self.whole_playlist else theme.SECONDARY_HOVER)
