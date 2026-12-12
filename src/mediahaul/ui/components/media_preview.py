from __future__ import annotations

from collections.abc import Callable

import customtkinter as ctk
from PIL import Image

from ...core import MediaInfo, format_duration
from ...system import IS_MACOS
from .. import theme, widgets
from ..icons import icon
from ..theme import Fonts
from ..thumbnails import rounded

THUMB_SIZE = (208, 117)
MAX_TITLE_CHARS = 110


class MediaPreview(ctk.CTkFrame):
    """What the link points to. Shows a getting-started hint, a loading state, the media, or an error."""

    def __init__(self, master, fonts: Fonts, on_choose: Callable[[], None]):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(1, weight=1)
        self._fonts = fonts
        self._image: ctk.CTkImage | None = None  # kept referenced so Tk doesn't drop it
        self._blank = ctk.CTkImage(Image.new("RGBA", (2, 2), (0, 0, 0, 0)), size=THUMB_SIZE)

        # Hint and error: an icon tile and two lines of text.
        self._note = ctk.CTkFrame(self, fg_color="transparent")
        self._note.grid_columnconfigure(1, weight=1)
        self._note_icon = ctk.CTkLabel(self._note, text="", width=44, height=44, corner_radius=12)
        self._note_icon.grid(row=0, column=0, rowspan=2, padx=(0, 14))
        self._note_title = ctk.CTkLabel(self._note, text="", font=fonts.strong, text_color=theme.TEXT, anchor="w",
                                        height=20)
        self._note_title.grid(row=0, column=1, sticky="sew")
        self._note_text = ctk.CTkLabel(self._note, text="", font=fonts.small, text_color=theme.MUTED, anchor="w",
                                       justify="left", height=18)
        self._note_text.grid(row=1, column=1, sticky="new")
        self._note.bind("<Configure>", lambda e: self._note_text.configure(wraplength=max(200, e.width - 70)))

        # Media: thumbnail with a duration badge, chips, title and details.
        self._media = ctk.CTkFrame(self, fg_color="transparent")
        self._media.grid_columnconfigure(1, weight=1)
        self._thumb = ctk.CTkLabel(self._media, text="", image=self._blank, width=THUMB_SIZE[0],
                                   height=THUMB_SIZE[1], corner_radius=12, fg_color=theme.SECONDARY)
        self._thumb.grid(row=0, column=0, rowspan=4, sticky="nw", padx=(0, 18))
        self._duration = ctk.CTkLabel(self._thumb, text="", font=fonts.section, text_color=theme.WHITE,
                                      fg_color=theme.BADGE_BG, corner_radius=0, height=18, padx=5)
        self._chips = ctk.CTkFrame(self._media, fg_color="transparent")
        self._chips.grid(row=0, column=1, sticky="w", pady=(2, 6))
        self._title = ctk.CTkLabel(self._media, text="", font=fonts.media, text_color=theme.TEXT, anchor="w",
                                   justify="left")
        self._title.grid(row=1, column=1, sticky="ew")
        self._meta = ctk.CTkLabel(self._media, text="", font=fonts.small, text_color=theme.MUTED, anchor="w")
        self._meta.grid(row=2, column=1, sticky="ew", pady=(4, 0))
        # Playlists: which of its videos will be downloaded, and a button to change that.
        self._choice = ctk.CTkFrame(self._media, fg_color="transparent")
        widgets.button(self._choice, "Choose videos", on_choose, fonts.small, icon_name="check", height=30,
                       corner_radius=8).pack(side="left")
        self._choice_text = ctk.CTkLabel(self._choice, text="", font=fonts.small, text_color=theme.MUTED)
        self._choice_text.pack(side="left", padx=(10, 0))
        self._media.bind("<Configure>", lambda e: self._title.configure(
            wraplength=max(200, e.width - THUMB_SIZE[0] - 24)))

        self.show_hint()

    @property
    def media_title(self) -> str:
        return self._title.cget("text") if self._media.winfo_manager() else ""

    def show_hint(self) -> None:
        self._show_note("download", theme.ACCENT, theme.ACCENT_SOFT, "Paste a link to get started",
                        "YouTube, Instagram, Facebook, TikTok, X, Vimeo, SoundCloud and 1000+ other sites. "
                        f"Press Enter to preview, {'⌘' if IS_MACOS else 'Ctrl+'}Enter to download.")

    def show_error(self, title: str, text: str = "") -> None:
        self._show_note("alert", theme.ERROR, theme.ACCENT_SOFT, title, text)

    def show_loading(self) -> None:
        self._image = None
        self._thumb.configure(image=self._blank, fg_color=theme.SECONDARY)
        self._duration.place_forget()
        self._set_chips([])
        self._choice.grid_remove()
        self._title.configure(text="Looking up the link…", text_color=theme.MUTED)
        self._meta.configure(text="")
        self._show(self._media)

    def show_media(self, info: MediaInfo) -> None:
        title = info.title if len(info.title) <= MAX_TITLE_CHARS else info.title[:MAX_TITLE_CHARS - 1] + "…"
        self._title.configure(text=title, text_color=theme.TEXT)
        meta = [info.uploader] if info.uploader else []
        if info.is_playlist:
            meta.append(f"{info.playlist_count} videos")
        self._meta.configure(text="  ·  ".join(meta))
        chips = [("MIX" if info.is_mix else "PLAYLIST", theme.ACCENT_SOFT, theme.ACCENT)] if info.is_playlist else []
        if info.heights:
            chips.append((f"Up to {info.heights[0]}p", theme.SECONDARY, theme.MUTED))
        self._set_chips(chips)
        if info.entries:
            self.set_selection(len(info.entries), len(info.entries))
            self._choice.grid(row=3, column=1, sticky="w", pady=(12, 0))
        else:
            self._choice.grid_remove()
        if info.duration:
            self._duration.configure(text=format_duration(info.duration))
            self._duration.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
        else:
            self._duration.place_forget()
        self._show(self._media)

    def set_selection(self, count: int, total: int) -> None:
        """Shows how many of a playlist's videos are chosen."""
        text = f"All {total} videos" if count == total else f"{count} of {total} videos"
        self._choice_text.configure(text=text, text_color=theme.MUTED if count else theme.ERROR)

    def set_thumbnail(self, image: Image.Image) -> None:
        picture = rounded(image, THUMB_SIZE, 12)
        self._image = ctk.CTkImage(light_image=picture, dark_image=picture, size=THUMB_SIZE)
        self._thumb.configure(image=self._image, fg_color="transparent")

    def _show_note(self, glyph: str, color, tile, title: str, text: str) -> None:
        self._note_icon.configure(image=icon(glyph, 22, color), fg_color=tile)
        self._note_title.configure(text=title)
        self._note_text.configure(text=text)
        self._show(self._note)

    def _show(self, frame: ctk.CTkFrame) -> None:
        other = self._media if frame is self._note else self._note
        other.grid_remove()
        frame.grid(row=0, column=0, columnspan=2, sticky="ew")

    def _set_chips(self, chips: list[tuple[str, tuple, tuple]]) -> None:
        for child in self._chips.winfo_children():
            child.destroy()
        for text, fg, color in chips:
            widgets.chip(self._chips, text, self._fonts.section, fg, color).pack(side="left", padx=(0, 6))
        # An empty frame takes CustomTkinter's default height (200 px), pushing the title far down: hide it.
        if chips:
            self._chips.grid()
        else:
            self._chips.grid_remove()
