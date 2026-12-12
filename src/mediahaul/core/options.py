"""The choices a user makes (format, quality, playlist) translated into yt-dlp options."""

from __future__ import annotations

import re

from .ytdlp import BASE_OPTIONS, sign_in_options

VIDEO = "video"
AUDIO = "audio"
BEST = "Best"
DEFAULT_HEIGHTS = [2160, 1440, 1080, 720, 480, 360]
AUDIO_QUALITIES = [BEST, "320 kbps", "192 kbps", "128 kbps"]

# Single videos go to "<folder>/<title>.ext",
# playlists to "<folder>/Playlist - <playlist>/001 - <title>.ext".
OUTPUT_TEMPLATE = "%(playlist_title&Playlist - {}|.)s/%(playlist_index&{:03d} - |)s%(title)s.%(ext)s"


def _number(label: str) -> int | None:
    """720 from "720p", 192 from "192 kbps", None from "Best"."""
    match = re.match(r"\d+", label)
    return int(match.group()) if match else None


def playlist_items_spec(indexes: list[int]) -> str:
    """yt-dlp's playlist_items value for 1-based positions: [1, 2, 3, 7] -> "1-3,7"."""
    ranges: list[list[int]] = []
    for index in sorted(set(indexes)):
        if ranges and index == ranges[-1][1] + 1:
            ranges[-1][1] = index
        else:
            ranges.append([index, index])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in ranges)


def build_options(folder: str, mode: str, quality: str = BEST, whole_playlist: bool = True,
                  ffmpeg: bool = True, playlist_items: list[int] | None = None, browser: str = "") -> dict:
    """yt-dlp options for one download. `quality` is a label as shown to the user: "Best", "720p" or "192 kbps".
    `playlist_items` limits a playlist to those 1-based positions; None downloads all of it.
    `browser` signs in with that browser's cookies (see ytdlp.BROWSERS); "" doesn't."""
    options = {
        **BASE_OPTIONS,
        **sign_in_options(browser),
        "paths": {"home": folder},
        "outtmpl": OUTPUT_TEMPLATE,
        "noplaylist": not whole_playlist,
        "continuedl": True,
        "retries": 10,
        "fragment_retries": 10,
        "socket_timeout": 30,
        # One unavailable playlist video is reported and skipped instead of stopping the rest.
        "ignoreerrors": "only_download",
    }
    if playlist_items:
        options["playlist_items"] = playlist_items_spec(playlist_items)
    if mode == AUDIO:
        if ffmpeg:
            bitrate = _number(quality)
            options["format"] = "ba/b"
            options["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(bitrate) if bitrate else "0",  # 0 = best variable bitrate
            }]
        else:
            options["format"] = "ba[ext=m4a]/ba/b"  # saved as is: converting needs ffmpeg
    else:
        height = _number(quality)
        # Highest resolution up to the chosen one, preferring MP4/M4A streams for player compatibility.
        options["format_sort"] = [f"res:{height}" if height else "res", "ext:mp4:m4a"]
        if ffmpeg:
            options["format"] = "bv*+ba/b"
            options["merge_output_format"] = "mp4"
        else:
            options["format"] = "b"  # only files that already contain both video and sound
    return options
