"""One steady progress figure per video, from yt-dlp's per-stream progress reports.

yt-dlp reports each stream on its own: a merged video downloads its picture and its sound one after
the other, each going from 0 to 100%. Fragmented streams only know an estimated total, which moves
as fragments arrive. Shown directly, the bar jumps back and forth. The tracker weighs the streams by
size into one figure for the whole video, never lets it go backwards, and smooths the speed.
"""

from __future__ import annotations

from dataclasses import dataclass

from .formatting import format_duration, human_size

SPEED_SMOOTHING = 0.3  # weight of the newest speed sample


@dataclass
class Progress:
    percent: float | None  # None while nothing is known about the size
    text: str  # e.g. "3.1 MB/s · 0:42 left · 12.3 MB of 27.0 MB"
    title: str
    playlist_index: int | None = None  # position among the videos being downloaded
    playlist_count: int | None = None  # number of videos being downloaded
    speed: float | None = None  # smoothed, in bytes per second


class ProgressTracker:
    def __init__(self) -> None:
        self._streams: list[tuple[str, float | None]] = []  # (format id, expected size) in download order
        self._finished: dict[str, float | None] = {}  # format id -> actual size
        self._percent = 0.0
        self._speed: float | None = None

    def start_video(self, info: dict) -> None:
        """Called before each video downloads, with yt-dlp's full info (which lists the streams)."""
        formats = info.get("requested_formats") or [info]
        self._streams = [(str(f.get("format_id")), f.get("filesize") or f.get("filesize_approx")) for f in formats]
        self._finished = {}
        self._percent = 0.0
        self._speed = None

    def update(self, status: dict) -> Progress:
        """Takes a progress-hook status ("downloading" or "finished") and returns the figure for the whole video."""
        info = status.get("info_dict") or {}
        stream = str(info.get("format_id"))
        if stream not in (s for s, _ in self._streams):
            self.start_video(info)  # no plan for this stream: track it on its own

        done = status.get("downloaded_bytes") or 0
        total = status.get("total_bytes") or status.get("total_bytes_estimate")
        if status.get("status") == "finished":
            self._finished[stream] = done or total
        fraction = 1.0 if stream in self._finished else self._stream_fraction(status, done, total)

        sizes = [self._finished.get(s) or (total if s == stream else None) or planned for s, planned in self._streams]
        index = next(i for i, (s, _) in enumerate(self._streams) if s == stream)
        overall_done = overall_total = None
        if fraction is None:
            overall = None
        elif all(sizes):
            overall_total = sum(sizes)
            overall_done = sum(sizes[:index]) + fraction * sizes[index]
            overall = overall_done / overall_total
        else:  # sizes unknown: count streams equally
            overall = (index + fraction) / len(self._streams)

        if overall is not None:
            self._percent = max(self._percent, min(overall * 100, 100.0))
        if status.get("speed"):
            sample = status["speed"]
            if self._speed is None:
                self._speed = sample
            else:
                self._speed = SPEED_SMOOTHING * sample + (1 - SPEED_SMOOTHING) * self._speed

        parts = []
        if self._speed:
            parts.append(f"{human_size(self._speed)}/s")
            if overall_total is not None and overall_done is not None and fraction < 1:
                parts.append(f"{format_duration((overall_total - overall_done) / self._speed)} left")
        if overall_total is not None and overall_done is not None:
            parts.append(f"{human_size(overall_done)} of {human_size(overall_total)}")
        elif done:
            parts.append(human_size(done))

        return Progress(
            percent=self._percent if overall is not None or self._percent else None,
            text=" · ".join(parts),
            title=info.get("title") or "",
            playlist_index=info.get("playlist_autonumber") or info.get("playlist_index"),
            playlist_count=info.get("n_entries") or info.get("playlist_count"),
            speed=self._speed,
        )

    @staticmethod
    def _stream_fraction(status: dict, done: float, total: float | None) -> float | None:
        if status.get("total_bytes"):
            return min(done / status["total_bytes"], 1.0)
        index, count = status.get("fragment_index"), status.get("fragment_count")
        if index and count:
            # Fragment counts are exact while byte totals are estimates: keep the estimate within the fragment.
            low, high = (index - 1) / count, index / count
            estimate = done / total if total else low
            return min(max(estimate, low), high)
        return min(done / total, 1.0) if total else None
