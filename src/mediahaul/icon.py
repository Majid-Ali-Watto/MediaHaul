"""The app icon, drawn in code so the repository holds no binary assets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

ACCENT = (229, 72, 77, 255)
WHITE = (255, 255, 255, 255)
_VERSION = 1  # bump when the drawing changes, so cached icon files are regenerated


def render_icon(size: int = 256, margin: float = 0.0) -> Image.Image:
    """A red rounded square with a white download arrow. `margin` is the transparent border, as a fraction."""
    canvas = 1024
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, canvas - 1, canvas - 1), radius=230, fill=ACCENT)
    draw.rounded_rectangle((452, 200, 572, 560), radius=60, fill=WHITE)  # arrow shaft
    draw.polygon([(282, 490), (742, 490), (512, 730)], fill=WHITE)  # arrow head
    draw.rounded_rectangle((262, 790, 762, 870), radius=40, fill=WHITE)  # tray
    inner = round(size * (1 - 2 * margin))
    result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    offset = (size - inner) // 2
    result.paste(image.resize((inner, inner), Image.LANCZOS), (offset, offset))
    return result


@dataclass
class IconFiles:
    png: Path
    ico: Path  # Windows
    icns: Path  # macOS


def ensure_icon_files(folder: Path) -> IconFiles:
    """Writes the icon in each platform's format to `folder`, once."""
    name = f"icon-{_VERSION}"
    files = IconFiles(folder / f"{name}.png", folder / f"{name}.ico", folder / f"{name}.icns")
    if not (files.png.exists() and files.ico.exists() and files.icns.exists()):
        folder.mkdir(parents=True, exist_ok=True)
        render_icon(512).save(files.png)
        render_icon(256).save(files.ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
        render_icon(1024, margin=0.1).save(files.icns)  # macOS icons leave room around the shape
    return files
