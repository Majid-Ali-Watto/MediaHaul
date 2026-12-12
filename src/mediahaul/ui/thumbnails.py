"""Fetching video thumbnails and shaping them for display."""

from __future__ import annotations

import io

import yt_dlp
from PIL import Image, ImageDraw, ImageOps

MAX_BYTES = 5 * 1024 * 1024
BASE_SIZE = (640, 360)


def fetch_thumbnail(url: str) -> Image.Image:
    """Downloads a thumbnail, cropped to 16:9. Uses yt-dlp's networking, which brings its own certificate
    bundle and honours proxy settings. Raises on any failure."""
    if not url.startswith(("https://", "http://")):
        raise ValueError(f"not a web address: {url}")
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl, ydl.urlopen(url) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("thumbnail too large")
    return ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), BASE_SIZE, Image.LANCZOS)


def rounded(image: Image.Image, size: tuple[int, int], radius: int) -> Image.Image:
    """`image` scaled to `size` (at 2x for sharp HiDPI) with transparent rounded corners."""
    width, height = size[0] * 2, size[1] * 2
    result = ImageOps.fit(image, (width, height), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), radius=radius * 2, fill=255)
    result.putalpha(mask)
    return result
