"""Renders MediaHaul with sample data and saves the README's screenshots (Linux, X11 or XWayland).

    .venv/bin/python scripts/screenshots.py docs/screenshots Dark
    .venv/bin/python scripts/screenshots.py docs/screenshots Light

The window shows for a moment. Settings and the download list go to a temporary folder, so yours are untouched.
"""

import sys
import tempfile
from pathlib import Path
from unittest import mock

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter

from mediahaul import history, settings
from mediahaul.core import MediaInfo, PlaylistEntry, Progress

out, mode = Path(sys.argv[1]), sys.argv[2]
out.mkdir(parents=True, exist_ok=True)
temp = Path(tempfile.mkdtemp())
mock.patch.object(settings, "default_path", return_value=temp / "settings.json").start()
mock.patch.object(history, "default_path", return_value=temp / "downloads.json").start()
ctk.set_appearance_mode(mode)


def picture(a, b, c):
    """A soft abstract thumbnail: a gradient with two blurred shapes."""
    image = Image.new("RGB", (640, 360), a)
    draw = ImageDraw.Draw(image)
    for y in range(360):
        t = y / 359
        draw.line([(0, y), (640, y)], fill=tuple(round(a[i] * (1 - t) + b[i] * t) for i in range(3)))
    draw.ellipse((380, 40, 620, 280), fill=c)
    draw.polygon([(0, 360), (220, 170), (420, 360)], fill=tuple(max(0, v - 40) for v in b))
    return image.filter(ImageFilter.GaussianBlur(6))


THUMBS = [picture((255, 150, 90), (120, 60, 170), (255, 220, 120)),
          picture((40, 120, 200), (20, 40, 90), (140, 220, 255)),
          picture((60, 170, 120), (20, 70, 60), (230, 250, 160)),
          picture((230, 80, 120), (60, 30, 90), (255, 190, 200))]

root = ctk.CTk(className="mediahaul")
root.geometry("1000x940+40+40")
from mediahaul.ui.app import MediaHaulApp  # noqa: E402  (after the paths are patched)

app = MediaHaulApp(root)
app.queue._start = lambda item: None
app.queue.set_limit(3)
app.downloads.limit_switch.set("3")
app.composer._folder = "/home/you/Videos"
root.geometry("880x1040+40+20")
app.composer._show_folder()


def preview(url, info, thumb):
    app.composer.set_url(url)
    app.checked_url = app.url_text = url
    app._on_preview(app.lookup_id, info)
    app._on_preview_thumbnail(app.lookup_id, thumb)


def start(url, info, thumb):
    app.check_link = lambda: None
    preview(url, info, thumb)
    app.download()
    return max(i for i in app.queue.items if app.queue.items[i].parent is None)


# A paused audio download.
app.composer._mode_selected(app.composer._mode_labels["audio"])
paused = start("https://example.com/watch?v=2", MediaInfo(title="Jazz piano for a slow Sunday", uploader="Blue Room",
                                                          duration=2710, thumbnail_url="x"), THUMBS[3])
app._on_item(paused, "progress", Progress(percent=45, text="1.8 MB/s · 41.0 MB of 91.2 MB", title=""))
app.pause(paused)
app._on_item(paused, "finished", "paused")
app.composer._mode_selected(app.composer._mode_labels["video"])

# A finished video.
done = start("https://example.com/watch?v=1", MediaInfo(title="Mountain sunrise timelapse in 4K", uploader="Skyline",
                                                         duration=372, heights=[2160, 1080], thumbnail_url="x"),
             THUMBS[1])
app._on_item(done, "progress", Progress(percent=100, text="", title=""))
app._on_item(done, "saved", "/home/you/Videos/Mountain sunrise timelapse in 4K.mp4", True)
app._on_item(done, "finished", "done")

# A playlist downloading three videos at once.
titles = ["Morning focus", "Rainy café", "Deep work session", "Late night coding", "Ocean waves", "Forest walk"]
entries = [PlaylistEntry(i, t, 1500 + 97 * i) for i, t in enumerate(titles, 1)]
videos = [({"url": f"https://example.com/v{i}", "title": t}, {"playlist_index": i}) for i, t in enumerate(titles, 1)]
group = start("https://example.com/playlist?list=1",
              MediaInfo(title="Lo-fi beats to study to", uploader="Calm Collective", playlist_count=6,
                        entries=entries, videos=videos, heights=[1080, 720]), THUMBS[0])
kids = app.queue.items[group].children
app._on_item(kids[0], "progress", Progress(percent=100, text="", title=""))
app._on_item(kids[0], "saved", "/x/001 - Morning focus.mp4", True)
app._on_item(kids[0], "finished", "done")
for kid, (pct, text, speed) in zip(kids[1:4], [(64, "4.2 MB/s · 0:18 left · 61.0 MB of 95.3 MB", 4.2e6),
                                              (38, "3.1 MB/s · 0:41 left · 38.6 MB of 101.6 MB", 3.1e6),
                                              (12, "2.7 MB/s · 1:05 left · 11.2 MB of 93.4 MB", 2.7e6)], strict=True):
    app._on_item(kid, "progress", Progress(percent=pct, text=text, title="", speed=speed))

# A playlist link in the preview, ready to choose videos from.
names = ["City lights", "Desert road", "Northern lights", "Harbour at dawn", "Snowy peaks", "Autumn forest",
         "Night market", "Island hopping", "Canyon flight", "Glacier lake", "Old town streets", "Rice terraces"]
pentries = [PlaylistEntry(i, f"{n} — travel film", 240 + 31 * i) for i, n in enumerate(names, 1)]
pvideos = [({"url": f"https://example.com/t{i}", "title": n}, {"playlist_index": i}) for i, n in enumerate(names, 1)]
app.check_link = lambda: None
preview("https://example.com/playlist?list=travel",
        MediaInfo(title="Travel films from around the world", uploader="Wander Studio", playlist_count=12,
                  entries=pentries, videos=pvideos, heights=[2160, 1440, 1080, 720]), THUMBS[2])
app._on_videos_chosen(app.lookup_id, {1, 2, 3, 5, 8, 9, 10, 12})


def x11_capture(window_id, width, height):
    """The window's own pixels, through Xlib: under XWayland the root window can't be read, a window can."""
    import ctypes
    xlib = ctypes.cdll.LoadLibrary("libX11.so.6")
    xlib.XOpenDisplay.restype = ctypes.c_void_p
    xlib.XGetImage.restype = ctypes.c_void_p
    xlib.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                               ctypes.c_uint, ctypes.c_ulong, ctypes.c_int]
    xlib.XGetPixel.restype = ctypes.c_ulong
    xlib.XGetPixel.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]

    class XImage(ctypes.Structure):
        _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int),
                    ("format", ctypes.c_int), ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int),
                    ("bitmap_unit", ctypes.c_int), ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int),
                    ("depth", ctypes.c_int), ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int)]

    display = xlib.XOpenDisplay(None)
    pointer = xlib.XGetImage(display, window_id, 0, 0, width, height, 0xFFFFFFFF, 2)  # ZPixmap
    if not pointer:
        raise OSError("XGetImage failed")
    info = ctypes.cast(pointer, ctypes.POINTER(XImage)).contents
    raw = ctypes.string_at(info.data, info.bytes_per_line * height)
    image = Image.frombuffer("RGBX", (width, height), raw, "raw", "BGRX", info.bytes_per_line, 1).convert("RGB")
    xlib.XCloseDisplay(display)
    return image


def grab(widget, name):
    widget.update()
    widget.lift()
    widget.update()
    image = x11_capture(widget.winfo_id(), widget.winfo_width(), widget.winfo_height())
    image.save(out / name)
    print("saved", out / name, image.size)


def shoot():
    grab(root, f"main-{mode.lower()}.png")
    if mode == "Dark":
        app.choose_videos()
        root.after(600, lambda: (grab(app.picker, "choose-videos.png"), root.destroy()))
    else:
        root.destroy()


root.after(1500, shoot)
root.mainloop()
