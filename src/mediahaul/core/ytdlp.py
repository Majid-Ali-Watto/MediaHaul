"""Settings and glue shared by everything that drives yt-dlp."""

from __future__ import annotations

import sys
from collections.abc import Callable

from .formatting import error_message

BASE_OPTIONS = {"quiet": True, "no_warnings": True, "color": "no_color"}

# Browsers whose sign-ins yt-dlp can use (its names, and how they are shown). Safari exists only on macOS.
BROWSERS = {name: label for name, label in (
    ("chrome", "Chrome"), ("firefox", "Firefox"), ("edge", "Edge"), ("safari", "Safari"), ("brave", "Brave"),
    ("opera", "Opera"), ("vivaldi", "Vivaldi"), ("chromium", "Chromium"),
) if name != "safari" or sys.platform == "darwin"}


def sign_in_options(browser: str) -> dict:
    """Options that send the cookies of `browser` (a key of BROWSERS), so sites see the user as signed in.
    Sites that need an account (Facebook, private Instagram posts, Vimeo, Reddit…) work only this way."""
    return {"cookiesfrombrowser": (browser,)} if browser in BROWSERS else {}


class ErrorLogger:
    """A yt-dlp logger that passes error messages to `on_error` and drops the rest of its output."""

    def __init__(self, on_error: Callable[[str], None] = lambda message: None):
        self._on_error = on_error

    def debug(self, msg: str) -> None:
        pass

    info = warning = debug

    def error(self, msg: str) -> None:
        self._on_error(error_message(msg))
