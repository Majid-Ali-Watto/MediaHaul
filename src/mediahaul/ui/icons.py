"""Line icons drawn with Pillow on a 24-unit grid, so the app ships no image files.

Each icon is drawn 8x larger than needed and scaled down, which gives smooth edges, and comes in a
light-mode and a dark-mode colour so it follows the theme like the rest of the UI.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from functools import cache

import customtkinter as ctk
from PIL import Image, ImageDraw

from . import theme

GRID = 24
SUPERSAMPLE = 8
STROKE = 2.0


class _Pen:
    """Draws on the 24-unit grid with round line caps and joins."""

    def __init__(self, draw: ImageDraw.ImageDraw, scale: float, color: str):
        self.draw, self.scale, self.color = draw, scale, color
        self.width = max(1, round(STROKE * scale))

    def _p(self, x: float, y: float) -> tuple[float, float]:
        return x * self.scale, y * self.scale

    def dot(self, x: float, y: float, radius: float | None = None) -> None:
        r = (radius * self.scale) if radius else self.width / 2
        cx, cy = self._p(x, y)
        self.draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=self.color)

    def line(self, *points: tuple[float, float]) -> None:
        self.draw.line([self._p(*p) for p in points], fill=self.color, width=self.width, joint="curve")
        for p in points:
            self.dot(*p)

    def rect(self, x0, y0, x1, y1, radius: float = 2, fill: bool = False) -> None:
        box = (*self._p(x0, y0), *self._p(x1, y1))
        if fill:
            self.draw.rounded_rectangle(box, radius=radius * self.scale, fill=self.color)
        else:
            self.draw.rounded_rectangle(box, radius=radius * self.scale, outline=self.color, width=self.width)

    def circle(self, cx, cy, r, fill: bool = False) -> None:
        box = (*self._p(cx - r, cy - r), *self._p(cx + r, cy + r))
        if fill:
            self.draw.ellipse(box, fill=self.color)
        else:
            self.draw.ellipse(box, outline=self.color, width=self.width)

    def arc(self, cx, cy, r, start: float, end: float) -> None:
        """Degrees, clockwise from 3 o'clock, with round ends."""
        self.draw.arc((*self._p(cx - r, cy - r), *self._p(cx + r, cy + r)), start, end, fill=self.color,
                      width=self.width)
        for angle in (start, end):
            self.dot(cx + r * math.cos(math.radians(angle)), cy + r * math.sin(math.radians(angle)))

    def polygon(self, *points: tuple[float, float]) -> None:
        self.draw.polygon([self._p(*p) for p in points], fill=self.color)


def _download(p: _Pen):
    p.line((12, 4), (12, 15))
    p.line((7, 10), (12, 15), (17, 10))
    p.line((5, 20), (19, 20))


def _clipboard(p: _Pen):
    p.rect(5, 4, 19, 21, radius=2.5)
    p.rect(9, 2.5, 15, 6, radius=1.2, fill=True)
    p.line((9, 12), (15, 12))
    p.line((9, 16), (13, 16))


def _globe(p: _Pen):
    p.circle(12, 12, 9)
    p.line((3.5, 12), (20.5, 12))
    p.draw.ellipse((*p._p(8, 3), *p._p(16, 21)), outline=p.color, width=p.width)


def _pause(p: _Pen):
    p.rect(6.5, 5, 10, 19, radius=1.2, fill=True)
    p.rect(14, 5, 17.5, 19, radius=1.2, fill=True)


def _play(p: _Pen):
    p.polygon((7.5, 4.5), (19, 12), (7.5, 19.5))


def _retry(p: _Pen):
    p.arc(12, 12, 7.5, 200, 500)
    p.polygon((2.5, 6.5), (9.5, 6.5), (6, 12))  # arrow head at the arc's start


def _close(p: _Pen):
    p.line((6, 6), (18, 18))
    p.line((18, 6), (6, 18))


def _folder(p: _Pen):
    p.line((3, 7), (3, 18), (4, 19), (20, 19), (21, 18), (21, 9), (20, 8), (12, 8), (10, 5), (4, 5), (3, 6), (3, 7))


def _chevron_down(p: _Pen):
    p.line((6, 9), (12, 15), (18, 9))


def _chevron_right(p: _Pen):
    p.line((9, 6), (15, 12), (9, 18))


def _check(p: _Pen):
    p.line((5, 12.5), (10, 17), (19, 7))


def _alert(p: _Pen):
    p.circle(12, 12, 9)
    p.line((12, 7.5), (12, 13))
    p.dot(12, 16.5, radius=1.3)


def _sun(p: _Pen):
    p.circle(12, 12, 4)
    for i in range(8):
        a = math.radians(i * 45)
        p.line((12 + 7 * math.cos(a), 12 + 7 * math.sin(a)), (12 + 9.5 * math.cos(a), 12 + 9.5 * math.sin(a)))


def _moon(p: _Pen):
    p.circle(11, 13, 8.5, fill=True)
    # Cut a crescent: ImageDraw writes pixels directly, so a transparent fill erases.
    p.draw.ellipse((*p._p(10, 0.5), *p._p(24, 14.5)), fill=(0, 0, 0, 0))


def _monitor(p: _Pen):
    p.rect(3, 4, 21, 16, radius=2)
    p.line((12, 16), (12, 20))
    p.line((8, 20), (16, 20))


def _video(p: _Pen):
    p.rect(2.5, 6, 15.5, 18, radius=2.5)
    p.polygon((16.5, 10.5), (21.5, 7.5), (21.5, 16.5), (16.5, 13.5))


def _music(p: _Pen):
    p.line((9, 17), (9, 5), (20, 3), (20, 15))
    p.circle(6.5, 17.5, 2.7, fill=True)
    p.circle(17.5, 15.5, 2.7, fill=True)


GLYPHS: dict[str, Callable[[_Pen], None]] = {
    "download": _download, "paste": _clipboard, "link": _globe, "pause": _pause, "play": _play,
    "retry": _retry, "close": _close, "folder": _folder, "check": _check, "chevron-down": _chevron_down,
    "chevron-right": _chevron_right, "alert": _alert,
    "sun": _sun, "moon": _moon, "monitor": _monitor, "video": _video, "music": _music,
}


def render(name: str, pixels: int, color: str) -> Image.Image:
    canvas = pixels * SUPERSAMPLE
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    GLYPHS[name](_Pen(ImageDraw.Draw(image), canvas / GRID, color))
    return image.resize((pixels, pixels), Image.LANCZOS)


@cache
def icon(name: str, size: int = 18, color: tuple[str, str] | str = theme.TEXT) -> ctk.CTkImage:
    """A theme-aware icon `size` points wide, rendered at 2x for sharp HiDPI displays.

    Cached for the life of the Tk root window: after destroying a root, call icon.cache_clear().
    """
    light, dark = (color, color) if isinstance(color, str) else color
    return ctk.CTkImage(light_image=render(name, size * 2, light), dark_image=render(name, size * 2, dark),
                        size=(size, size))
