"""A long list of checkable rows, drawn on a single canvas.

One CustomTkinter checkbox per row takes tens of milliseconds each, so a playlist of a few hundred videos froze
the window for seconds. Canvas items cost next to nothing: any length draws at once.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable
from functools import cache

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from . import theme, widgets
from .icons import render

ROW_HEIGHT = 34
BOX = 20  # checkbox size
PAD = 12


def _color(value) -> str:
    """A theme colour for the current appearance mode."""
    if isinstance(value, str):
        return value
    return value[1] if ctk.get_appearance_mode() == "Dark" else value[0]


@cache
def _box_image(pixels: int, checked: bool, border: str, fill: str) -> Image.Image:
    big = pixels * 4
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if checked:
        draw.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * 0.3, fill=fill)
        mark = render("check", round(big * 0.8), theme.WHITE)
        image.alpha_composite(mark, (round(big * 0.1), round(big * 0.1)))
    else:
        draw.rounded_rectangle((2, 2, big - 3, big - 3), radius=big * 0.3, outline=border, width=round(big * 0.1))
    return image.resize((pixels, pixels), Image.LANCZOS)


class CheckList(ctk.CTkFrame):
    """Rows of (key, text, detail) with a checkbox each; the detail (a duration, say) sits on the right.

    Click a row to toggle it. on_change() is called after the user toggles one; set_checked() and show() don't
    call it.
    """

    def __init__(self, master, font: ctk.CTkFont, detail_font: ctk.CTkFont, rows: list[tuple[int, str, str]],
                 checked: set[int], on_change: Callable[[], None]):
        super().__init__(master, fg_color=theme.CARD, corner_radius=14, border_width=1,
                         border_color=theme.CARD_BORDER)
        self._font, self._detail_font = font, detail_font
        self._rows = rows
        self.checked = set(checked)
        self._shown = [key for key, _, _ in rows]
        self._on_change = on_change
        self._images: dict[bool, ImageTk.PhotoImage] = {}
        self._items: dict[int, int] = {}  # key -> its checkbox's canvas item

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._view = tk.Canvas(self, highlightthickness=0, borderwidth=0, takefocus=0)
        self._view.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        scrollbar = ctk.CTkScrollbar(self, command=self._view.yview, button_color=theme.SECONDARY_HOVER,
                                     button_hover_color=theme.FAINT)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 4), pady=8)
        self._view.configure(yscrollcommand=scrollbar.set)
        self._width = 0
        self._view.bind("<Configure>", self._resized)
        self._view.bind("<Button-1>", self._click)
        self._view.bind("<Motion>", self._hover)
        self._view.bind("<Leave>", lambda e: self._view.itemconfigure("hover", state="hidden"))
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):  # Windows and macOS; Linux up, down
            self._view.bind(sequence, self._wheel)

    # ---- public ----

    def show(self, keys: list[int]) -> None:
        """Shows only these rows, in list order (a filter)."""
        wanted = set(keys)
        self._shown = [key for key, _, _ in self._rows if key in wanted]
        self._view.yview_moveto(0)
        self._render()

    def set_checked(self, keys: set[int], value: bool) -> None:
        self.checked = self.checked | keys if value else self.checked - keys
        for key in keys:
            if key in self._items:
                self._view.itemconfigure(self._items[key], image=self._images[key in self.checked])

    # ---- drawing ----

    def _scale(self) -> float:
        return ctk.ScalingTracker.get_widget_scaling(self)

    def _row_height(self) -> int:
        return round(ROW_HEIGHT * self._scale())

    def _resized(self, event) -> None:
        if event.width != self._width:
            self._width = event.width
            self._render()

    def _set_appearance_mode(self, mode_string) -> None:  # CustomTkinter calls this on a light/dark switch
        super()._set_appearance_mode(mode_string)
        self._render()

    def _render(self) -> None:
        canvas, scale, row_height, width = self._view, self._scale(), self._row_height(), self._width
        canvas.delete("all")
        self._items.clear()
        canvas.configure(bg=_color(theme.CARD))
        box = round(BOX * scale)
        border, fill = _color(theme.FIELD_BORDER), _color(theme.ACCENT)
        self._images = {state: ImageTk.PhotoImage(_box_image(box, state, border, fill)) for state in (False, True)}
        font = tkfont.Font(font=self._apply_font_scaling(self._font))
        detail_font = tkfont.Font(font=self._apply_font_scaling(self._detail_font))
        pad = round(PAD * scale)
        text_x = pad + box + round(12 * scale)
        canvas.create_rectangle(0, 0, 0, 0, fill=_color(theme.SECONDARY), width=0, state="hidden", tags="hover")
        rows = {key: (text, detail) for key, text, detail in self._rows}
        text_color, detail_color = _color(theme.TEXT), _color(theme.MUTED)
        for number, key in enumerate(self._shown):
            text, detail = rows[key]
            middle = number * row_height + row_height // 2
            self._items[key] = canvas.create_image(pad, middle, image=self._images[key in self.checked], anchor="w")
            detail_width = detail_font.measure(detail) + round(16 * scale) if detail else 0
            canvas.create_text(text_x, middle, text=widgets.elide(text, font, width - text_x - pad - detail_width),
                               font=font, fill=text_color, anchor="w")
            if detail:
                canvas.create_text(width - pad, middle, text=detail, font=detail_font, fill=detail_color, anchor="e")
        canvas.configure(scrollregion=(0, 0, width, len(self._shown) * row_height),
                         yscrollincrement=max(1, row_height // 2))

    # ---- input ----

    def _row_at(self, y: int) -> int | None:
        """The number of the shown row at this window position."""
        number = int(self._view.canvasy(y)) // self._row_height()
        return number if 0 <= number < len(self._shown) else None

    def _click(self, event) -> None:
        number = self._row_at(event.y)
        if number is not None:
            key = self._shown[number]
            self.set_checked({key}, key not in self.checked)
            self._on_change()

    def _hover(self, event) -> None:
        number = self._row_at(event.y)
        if number is None:
            self._view.itemconfigure("hover", state="hidden")
            return
        top = number * self._row_height()
        self._view.coords("hover", 0, top, self._width, top + self._row_height())
        self._view.itemconfigure("hover", state="normal")
        self._view.tag_lower("hover")

    def _wheel(self, event) -> None:
        up = event.num == 4 or event.delta > 0
        self._view.yview_scroll(-3 if up else 3, "units")
