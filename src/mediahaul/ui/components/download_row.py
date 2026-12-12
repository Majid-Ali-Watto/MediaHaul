from __future__ import annotations

import os
from collections.abc import Callable

import customtkinter as ctk
from PIL import Image

from ...core import MediaInfo, Progress
from .. import theme, widgets
from ..icons import icon
from ..theme import Fonts
from ..thumbnails import rounded

THUMB_SIZE = (120, 68)
ACTIONS_WIDTH = 120  # room kept for the buttons on the right


# Buttons for each state (see DownloadQueue). "remove" cancels a running download, or takes a finished one off
# the list.
BUTTONS = {
    "queued": ["pause", "remove"], "downloading": ["pause", "remove"], "pausing": [], "cancelling": [],
    "paused": ["resume", "remove"], "done": ["open", "remove"], "errors": ["retry", "open", "remove"],
    "failed": ["retry", "remove"],
}


class DownloadRow(widgets.Card):
    """One download in the list: thumbnail, title, progress, status, and the buttons that fit its state.

    A playlist's row is a group (make_group()): its videos are compact rows inside it, which can be folded away.
    """

    def __init__(self, master, fonts: Fonts, url: str, summary: str, on_pause: Callable[[], None],
                 on_resume: Callable[[], None], on_remove: Callable[[], None], on_open: Callable[[], None],
                 compact: bool = False):
        super().__init__(master, corner_radius=10 if compact else 14)
        self._fonts = fonts
        self._compact = compact
        self._title = url
        self._summary = summary
        self._percent: float | None = None
        self.speed: float | None = None  # of the last progress report
        self.saved_paths: list[str] = []
        self._saved: list[str] = []
        self._existing = 0  # files that were already downloaded
        self._errors: list[str] = []
        self._image: ctk.CTkImage | None = None
        self.thumbnail_url: str | None = None
        self._actions = {"pause": on_pause, "resume": on_resume, "retry": on_resume, "remove": on_remove,
                         "open": on_open}
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self._children: ctk.CTkFrame | None = None
        self._child_rows: list[DownloadRow] = []
        self._toggle: ctk.CTkButton | None = None

        self._thumb = ctk.CTkLabel(self, text="", image=icon("video", 22, theme.FAINT), width=THUMB_SIZE[0],
                                   height=THUMB_SIZE[1], corner_radius=10, fg_color=theme.SECONDARY)
        if compact:  # a video inside a playlist's row: no thumbnail, flatter
            self.configure(fg_color=theme.FIELD, border_width=0)
        else:
            self._thumb.grid(row=0, column=0, padx=(12, 14), pady=12, sticky="w")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=0, column=1, sticky="ew", padx=(14, 0) if compact else 0, pady=8 if compact else 12)
        body.grid_columnconfigure(0, weight=1)
        self._title_label = ctk.CTkLabel(body, text=url, font=fonts.strong, text_color=theme.TEXT, anchor="w",
                                         height=20)
        self._title_label.grid(row=0, column=0, columnspan=2, sticky="ew")
        self._meta_label = ctk.CTkLabel(body, text=summary, font=fonts.tiny, text_color=theme.MUTED, anchor="w",
                                        height=16)
        if summary:
            self._meta_label.grid(row=1, column=0, columnspan=2, sticky="ew")
        self._bar = ctk.CTkProgressBar(body, height=6, corner_radius=3, fg_color=theme.SECONDARY,
                                       progress_color=theme.SECONDARY)
        self._bar.set(0)
        self._bar.grid(row=2, column=0, sticky="ew", pady=(6, 3) if compact else (8, 4))
        self._percent_label = ctk.CTkLabel(body, text="", font=fonts.section, text_color=theme.TEXT, width=40,
                                           anchor="e", height=16)
        self._percent_label.grid(row=2, column=1, sticky="e", padx=(10, 0), pady=(8, 4))
        self._status_label = ctk.CTkLabel(body, text="", font=fonts.tiny, text_color=theme.MUTED, anchor="w",
                                          height=16)
        self._status_label.grid(row=3, column=0, columnspan=2, sticky="ew")
        self._status_text, self._status_color = "", theme.MUTED
        body.bind("<Configure>", lambda e: self._fit_text(e.width))

        self._buttons = ctk.CTkFrame(self, fg_color="transparent", width=ACTIONS_WIDTH)
        self._buttons.grid(row=0, column=2, padx=(8, 10), sticky="e")
        self._button_names: list[str] = []
        self._indeterminate = False
        self.state = ""
        self.set_state("queued")

    # ---- playlist groups ----

    @property
    def percent(self) -> float | None:
        return self._percent

    def make_group(self, folded: bool = False) -> None:
        """Turns this row into a playlist's: its videos go in a list below, which the arrow folds away."""
        if self._children is not None:
            return
        self._children = ctk.CTkFrame(self, fg_color="transparent")
        self._children.grid_columnconfigure(0, weight=1)
        self._children.grid(row=1, column=0, columnspan=3, sticky="ew", padx=12, pady=(0, 12))
        if folded:
            self._children.grid_remove()
        self._show_buttons(self._button_names)

    def add_child(self, **kwargs) -> DownloadRow:
        row = DownloadRow(self._children, self._fonts, summary="", compact=True, **kwargs)
        row.grid(row=len(self._child_rows), column=0, sticky="ew", pady=(0, 6))
        self._child_rows.append(row)
        return row

    def remove_child(self, row: DownloadRow) -> None:
        self._child_rows.remove(row)
        row.destroy()
        for index, child in enumerate(self._child_rows):
            child.grid(row=index)

    def _fold(self) -> None:
        if self._children.winfo_manager():
            self._children.grid_remove()
        else:
            self._children.grid()
        self._show_buttons(self._button_names)

    def set_group_progress(self, percent: float, text: str, color=theme.MUTED) -> None:
        """The playlist's figure, worked out from its videos."""
        self._animate(False)
        self._percent = percent
        self._bar.set(percent / 100)
        finished = self.state in ("done", "errors", "failed")
        self._bar.configure(progress_color=theme.SUCCESS if self.state == "done" else
                            theme.FAINT if finished or self.state == "paused" else theme.ACCENT)
        self._percent_label.configure(text="" if self.state == "done" else f"{percent:.0f}%")
        self._set_status(text, color)

    # ---- content ----

    def set_info(self, info: MediaInfo, chosen: int | None = None) -> None:
        """`chosen` is how many of a playlist's videos are downloaded, when not all of them."""
        self._title = info.title
        self.thumbnail_url = info.thumbnail_url
        if info.is_playlist:
            count = f"{chosen} of {info.playlist_count}" if chosen is not None else str(info.playlist_count)
            self._summary = f"{self._summary}  ·  Playlist, {count} videos"
        self._fit_text(self._title_label.winfo_width())

    def set_thumbnail(self, image: Image.Image) -> None:
        picture = rounded(image, THUMB_SIZE, 10)
        self._image = ctk.CTkImage(light_image=picture, dark_image=picture, size=THUMB_SIZE)
        self._thumb.configure(image=self._image, fg_color="transparent")

    def set_progress(self, progress: Progress) -> None:
        if progress.percent is None:
            self._animate(True)
        else:
            self._animate(False)
            self._percent = progress.percent
            self._bar.set(progress.percent / 100)
            self._bar.configure(progress_color=theme.ACCENT)
            self._percent_label.configure(text=f"{progress.percent:.0f}%")
        self.speed = progress.speed
        parts = []
        if progress.playlist_index and progress.playlist_count and not self._compact:
            parts.append(f"Video {progress.playlist_index} of {progress.playlist_count}")
        if progress.text:
            parts.append(progress.text)
        self._set_status("  ·  ".join(parts) or "Downloading…")

    def set_step(self, message: str) -> None:
        self._set_status(message)

    def add_saved(self, path: str, downloaded: bool) -> None:
        self.saved_paths.append(path)
        if downloaded:
            self._saved.append(os.path.basename(path))
        else:
            self._existing += 1

    def add_error(self, message: str) -> None:
        self._errors.append(message)

    # ---- keeping the list between runs ----

    def snapshot(self) -> dict:
        """What the row shows, as plain data for restore() in a later run."""
        return {"title": self._title, "summary": self._summary, "thumbnail": self.thumbnail_url,
                "percent": self._percent, "saved": self.saved_paths, "downloaded": self._saved,
                "existing": self._existing, "errors": self._errors}

    def restore(self, record: dict) -> None:
        """Shows a snapshot() again; title and summary are given when the row is made. Call set_state() after."""
        def strings(key):
            value = record.get(key)
            return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []

        thumbnail = record.get("thumbnail")
        self.thumbnail_url = thumbnail if isinstance(thumbnail, str) else None
        percent = record.get("percent")
        if isinstance(percent, (int, float)) and 0 <= percent <= 100:
            self._percent = float(percent)
            self._bar.set(percent / 100)
            self._percent_label.configure(text=f"{percent:.0f}%")
        self.saved_paths, self._saved, self._errors = strings("saved"), strings("downloaded"), strings("errors")
        existing = record.get("existing")
        self._existing = existing if isinstance(existing, int) else 0

    # ---- state ----

    def set_state(self, state: str) -> None:
        """state: queued, downloading, pausing, paused, done, errors or failed (see DownloadQueue)."""
        self.state = state
        if state != "downloading":
            self.speed = None
        self._show_buttons(BUTTONS[state])
        if state == "queued":
            self._set_status("Waiting for a free download slot")
        elif state == "downloading":
            if self._percent is None:
                self._animate(True)
            self._set_status("Starting…" if self._percent is None else "Resuming…")
        elif state == "pausing":
            self._set_status("Pausing…")
        elif state == "cancelling":
            self._set_status("Cancelling…")
        elif state == "paused":
            self._animate(False)
            self._bar.configure(progress_color=theme.FAINT if self._percent else theme.SECONDARY)
            self._set_status("Paused" + (f" at {self._percent:.0f}%" if self._percent else ""))
        elif state in ("done", "errors", "failed"):
            self._finish(state)

    def _finish(self, result: str) -> None:
        self._animate(False)
        last_error = self._errors[-1] if self._errors else "Download failed."
        if result == "done":
            self._bar.set(1)
            self._bar.configure(progress_color=theme.SUCCESS)
            self._percent_label.configure(text="")
            if self._saved:
                what = self._saved[0] if len(self._saved) == 1 else f"{len(self._saved)} files"
                self._set_status(f"✓  Saved {what}", theme.SUCCESS)
            else:
                self._set_status("✓  Already downloaded", theme.SUCCESS)
        elif result == "errors":
            self._bar.configure(progress_color=theme.FAINT)
            self._set_status(f"Saved {len(self._saved)}, {len(self._errors)} failed: {last_error}", theme.ERROR)
        else:
            self._bar.set(0)
            self._bar.configure(progress_color=theme.SECONDARY)
            self._percent_label.configure(text="")
            self._set_status(last_error, theme.ERROR)

    def reset_for_retry(self) -> None:
        self._errors.clear()
        self._status_color = theme.MUTED

    # ---- helpers ----

    def _show_buttons(self, names: list[str]) -> None:
        self._button_names = names
        for child in self._buttons.winfo_children():
            child.destroy()
        glyphs = {"pause": "pause", "resume": "play", "retry": "retry", "remove": "close", "open": "folder"}
        size = 30 if self._compact else 34
        for name in names:
            widgets.icon_button(self._buttons, glyphs[name], self._actions[name], size=size).pack(side="left", padx=1)
        if self._children is not None:
            folded = not self._children.winfo_manager()
            widgets.icon_button(self._buttons, "chevron-right" if folded else "chevron-down", self._fold,
                                size=size).pack(side="left", padx=(6, 1))

    def _animate(self, on: bool) -> None:
        if on and not self._indeterminate:
            self._bar.configure(mode="indeterminate", progress_color=theme.ACCENT)
            self._bar.start()
        elif not on and self._indeterminate:
            self._bar.stop()
            self._bar.configure(mode="determinate")
            self._bar.set((self._percent or 0) / 100)
        self._indeterminate = on

    def _set_status(self, text: str, color=theme.MUTED) -> None:
        self._status_text, self._status_color = text, color
        self._fit_text(self._status_label.winfo_width())

    def _fit_text(self, width: int) -> None:
        width = max(width, 120)
        self._title_label.configure(text=widgets.elide(self._title, self._fonts.strong, width))
        self._meta_label.configure(text=widgets.elide(self._summary, self._fonts.tiny, width))
        self._status_label.configure(text=widgets.elide(self._status_text, self._fonts.tiny, width),
                                     text_color=self._status_color)
