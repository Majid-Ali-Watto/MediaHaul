"""Looking up what a link points to, without downloading it."""

from __future__ import annotations

from dataclasses import dataclass, field

import yt_dlp

from .ytdlp import BASE_OPTIONS, ErrorLogger, sign_in_options


@dataclass
class PlaylistEntry:
    index: int  # 1-based position in the playlist, as yt-dlp's playlist_items counts
    title: str
    duration: float | None = None


@dataclass
class MediaInfo:
    title: str
    uploader: str = ""
    duration: float | None = None
    heights: list[int] = field(default_factory=list)  # available video heights, highest first
    thumbnail_url: str | None = None
    playlist_count: int | None = None  # number of videos, when the link is a playlist
    entries: list[PlaylistEntry] = field(default_factory=list)  # the playlist's videos
    # The same videos as yt-dlp listed them, ready to download without listing the playlist again (see
    # playlist_videos).
    videos: list[tuple[dict, dict]] = field(default_factory=list, repr=False)
    is_mix: bool = False  # a YouTube Mix: an endless radio playlist, so hundreds of videos


    @property
    def is_playlist(self) -> bool:
        return self.playlist_count is not None


def _heights(info: dict) -> list[int]:
    return sorted({f["height"] for f in info.get("formats") or []
                   if f.get("height") and f.get("vcodec") != "none"}, reverse=True)


def _thumbnail_url(info: dict) -> str | None:
    if info.get("thumbnail"):
        return info["thumbnail"]
    thumbnails = [t for t in info.get("thumbnails") or [] if t.get("url")]
    return thumbnails[-1]["url"] if thumbnails else None  # yt-dlp lists the preferred one last


def playlist_entries(raw_entries: list[dict | None]) -> list[PlaylistEntry]:
    """The videos of a flat playlist listing. Unavailable ones (None) are skipped but keep their position."""
    return [PlaylistEntry(index, entry.get("title") or entry.get("id") or f"Video {index}", entry.get("duration"))
            for index, entry in enumerate(raw_entries, start=1) if entry]


def fetch_info(url: str, whole_playlist: bool = True, browser: str = "") -> MediaInfo:
    """Looks up a link, signed in with `browser`'s cookies if given. A playlist is only listed, which is quick:
    its qualities come from fetch_heights(). Raises yt-dlp's DownloadError (or CookieLoadError) when the link
    can't be read."""
    options = {**_lookup_options(browser), "noplaylist": not whole_playlist, "extract_flat": "in_playlist"}
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)
    if info.get("_type") != "playlist":
        return MediaInfo(title=info.get("title") or "Untitled", uploader=info.get("uploader") or "",
                         duration=info.get("duration"), heights=_heights(info), thumbnail_url=_thumbnail_url(info))
    raw_entries = list(info.get("entries") or [])
    first = next((entry for entry in raw_entries if entry), None)
    return MediaInfo(title=info.get("title") or "Playlist",
                     uploader=info.get("uploader") or info.get("channel") or "",
                     thumbnail_url=_thumbnail_url(info) or (_thumbnail_url(first) if first else None),
                     playlist_count=info.get("playlist_count") or len(raw_entries),
                     entries=playlist_entries(raw_entries), videos=playlist_videos(info),
                     is_mix="youtube" in (info.get("extractor_key") or "").lower()
                     and str(info.get("id") or "").startswith("RD"))


def fetch_heights(info: MediaInfo, browser: str = "") -> list[int]:
    """A playlist's video heights, read from its first video (the others usually match). This takes a full look
    at that video, which is slow on some sites, hence apart from fetch_info(). Raises DownloadError."""
    if not info.videos:
        return info.heights
    entry = info.videos[0][0]
    with yt_dlp.YoutubeDL(_lookup_options(browser)) as ydl:
        return _heights(ydl.extract_info(entry.get("url") or entry.get("id"), download=False,
                                         ie_key=entry.get("ie_key")))


def playlist_videos(info: dict) -> list[tuple[dict, dict]]:
    """A listed playlist's videos, each with the playlist fields its file name uses (folder and number)."""
    entries = list(info.get("entries") or [])
    positions = info.get("requested_entries") or range(1, len(entries) + 1)  # original positions
    shared = {"playlist": info.get("title"), "playlist_title": info.get("title"), "playlist_id": info.get("id"),
              "playlist_count": info.get("playlist_count"), "n_entries": len(entries)}
    return [(entry, {**shared, "playlist_index": position, "playlist_autonumber": number})
            for number, (position, entry) in enumerate(zip(positions, entries, strict=False), start=1) if entry]


def choose_videos(videos: list[tuple[dict, dict]], positions: set[int]) -> list[tuple[dict, dict]]:
    """Only the videos at these 1-based positions, numbered again as yt-dlp numbers chosen playlist items."""
    chosen = [(entry, extra) for entry, extra in videos if extra["playlist_index"] in positions]
    return [(entry, {**extra, "n_entries": len(chosen), "playlist_autonumber": number})
            for number, (entry, extra) in enumerate(chosen, start=1)]


def _lookup_options(browser: str) -> dict:
    # Errors reach the caller as DownloadError.
    return {**BASE_OPTIONS, **sign_in_options(browser), "logger": ErrorLogger()}
