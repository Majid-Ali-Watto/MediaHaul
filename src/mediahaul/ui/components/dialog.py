"""Message and confirmation dialogs in the app's style, in place of the system's plain message boxes."""

from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from ... import APP_NAME
from .. import theme, widgets
from ..icons import icon
from ..theme import Fonts

WIDTH = 440
TEXT_WIDTH = WIDTH - 44 * 2 - 16  # beside the icon tile


class MessageDialog(ctk.CTkToplevel):
    """A modal dialog: an icon tile, a title, a message and a row of buttons. `result` is the value of the
    button pressed; closing the window or Escape gives the first (leftmost) button's: put the safe choice there."""

    def __init__(self, master, fonts: Fonts, title: str, message: str, buttons: list[tuple[str, object, bool]],
                 glyph: str = "alert", color=theme.ACCENT, tile=theme.ACCENT_SOFT):
        """`buttons`: (text, value, primary) from left to right; the primary one also answers Enter."""
        super().__init__(master, fg_color=theme.BG)
        self.title(APP_NAME)
        self.resizable(False, False)
        self.transient(master)
        self.result = buttons[0][1]
        self.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self, text="", image=icon(glyph, 22, color), fg_color=tile, width=44, height=44,
                     corner_radius=12).grid(row=0, column=0, rowspan=2, sticky="n", padx=(22, 16), pady=(22, 0))
        ctk.CTkLabel(self, text=title, font=fonts.heading, text_color=theme.TEXT, anchor="w", justify="left",
                     wraplength=TEXT_WIDTH).grid(row=0, column=1, sticky="ew", padx=(0, 22), pady=(22, 4))
        ctk.CTkLabel(self, text=message, font=fonts.body, text_color=theme.MUTED, anchor="w", justify="left",
                     wraplength=TEXT_WIDTH, width=TEXT_WIDTH,  # as wide for short messages
                     ).grid(row=1, column=1, sticky="ew", padx=(0, 22))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=2, column=0, columnspan=2, sticky="e", padx=22, pady=(22, 20))
        default = None
        for text, value, primary in buttons:
            button = widgets.button(row, text, lambda v=value: self._close(v), fonts.button, primary=primary,
                                    width=96)
            button.pack(side="left", padx=(8, 0))
            if primary:
                default = value

        self.bind("<Escape>", lambda e: self._close(self.result))
        if default is not None:
            self.bind("<Return>", lambda e: self._close(default))
        self.protocol("WM_DELETE_WINDOW", lambda: self._close(self.result))
        self._centre_on(master)
        self.after(100, lambda: make_modal(self))

    def _close(self, value) -> None:
        self.result = value
        self.grab_release()
        self.destroy()

    def _centre_on(self, master) -> None:
        self.update_idletasks()
        width, height = max(self.winfo_reqwidth(), WIDTH), self.winfo_reqheight()
        x = master.winfo_rootx() + (master.winfo_width() - width) // 2
        y = master.winfo_rooty() + max(0, (master.winfo_height() - height) // 3)
        self.geometry(f"+{max(0, x)}+{max(0, y)}")


def make_modal(window: tk.Toplevel) -> None:
    """Keeps input in `window` until it closes. Call once it is visible (grabbing an unmapped window fails)."""
    try:
        window.grab_set()
    except tk.TclError:
        pass  # still usable, just not modal
    window.focus_force()


def ask(master, fonts: Fonts, title: str, message: str, yes: str = "OK", no: str = "Cancel") -> bool:
    """Waits for the answer; True when `yes` was pressed."""
    dialog = MessageDialog(master, fonts, title, message, [(no, False, False), (yes, True, True)])
    master.wait_window(dialog)
    return dialog.result


def show_error(master, fonts: Fonts, title: str, message: str) -> None:
    dialog = MessageDialog(master, fonts, title, message, [("OK", None, True)], color=theme.ERROR)
    master.wait_window(dialog)


def choose(master, fonts: Fonts, title: str, message: str, buttons: list[tuple[str, object, bool]]):
    """Waits for a button (see MessageDialog) and returns its value; closing gives the first button's."""
    dialog = MessageDialog(master, fonts, title, message, buttons)
    master.wait_window(dialog)
    return dialog.result
