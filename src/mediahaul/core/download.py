"""Running one download, reporting its progress, and pausing or cancelling it.

A job downloads one video. Given a playlist link, it only lists the playlist's videos and hands them back
("expand"), so the queue can download, pause and cancel each video on its own, several at once.
"""

from __future__ import annotations

import glob
import os
import threading
import time
from collections.abc import Callable

import yt_dlp
from yt_dlp.postprocessor import PostProcessor
from yt_dlp.utils import DownloadCancelled, DownloadError, YoutubeDLError

from .formatting import error_message
from .media import playlist_videos
from .progress import ProgressTracker
from .ytdlp import ErrorLogger

# Postprocessor steps worth telling the user about, keyed by yt-dlp's pp_key().
STEP_MESSAGES = {"Merger": "Merging video and audio…", "ExtractAudio": "Converting to MP3…"}
PLAYLIST_TYPES = ("playlist", "multi_video")
REPORT_INTERVAL = 0.25  # seconds between progress reports: yt-dlp's hooks fire many times a second
UNRESUMABLE = "HTTP Error 416"  # Requested range not satisfiable

Report = Callable[..., None]


class Paused(DownloadCancelled):
    """Stops a running download. Partial files are kept, so running the same download again resumes it."""

    msg = "Download paused"


class _StreamPlan(PostProcessor):
    """Runs just before each video downloads, when yt-dlp still lists all the streams it will fetch."""

    def __init__(self, tracker: ProgressTracker):
        super().__init__()
        self._tracker = tracker

    def run(self, info):
        self._tracker.start_video(info)
        return [], info


class DownloadJob:
    """One video, or the listing of a playlist. Call run() on a worker thread; pause() and cancel() from any thread.

    `entry` and `extra` describe a video of a listed playlist (see "expand"): the entry as yt-dlp listed it, and
    the playlist fields its file name uses.

    Events are sent as report(kind, *values):
      "progress" Progress, "step" message, "error" message,
      "saved" (file path, False when the file was already there and nothing was downloaded),
      "expand" videos: the link is a playlist; `videos` are (entry, extra) pairs to download one by one.
    """

    def __init__(self, url: str, options: dict, report: Report, entry: dict | None = None,
                 extra: dict | None = None):
        self.url = url
        self.options = options
        self._entry = entry
        self._extra = extra or {}
        self._report = report
        self._pause = threading.Event()
        self._cancel = False
        self._tracker = ProgressTracker()
        self._downloaded = False  # whether the current file received any data
        self._partial: set[str] = set()  # files written for the video in progress
        self._errors = 0
        self._saved = 0
        self._unresumable = False  # a partial file could not be continued
        self._last_report = 0.0  # time.monotonic() of the last progress report

    def pause(self) -> None:
        self._pause.set()

    def cancel(self) -> None:
        """Stops like pause() and deletes the partial files."""
        self._cancel = True
        self._pause.set()

    def run(self) -> str:
        """Returns "done", "errors" (failed, but some files saved), "failed", "paused", "cancelled" or
        "expanded" (a playlist was listed). Failures are already reported as "error" events."""
        try:
            info = self._look_up()
        except DownloadError:
            return "failed"
        if self._pause.is_set():
            return self._stopped()
        if info is None:
            return "failed"
        if info.get("_type") in PLAYLIST_TYPES:
            videos = playlist_videos(info)
            if not videos:
                self._on_error("This playlist has no videos that can be downloaded.")
                return "failed"
            self._report("expand", videos)
            return "expanded"

        try:
            self._download(info, resume=True)
            if self._unresumable:  # the partial file can't be continued: start this video over
                self._download(info, resume=False)
        except Paused:
            return self._stopped()
        if not self._errors:
            return "done"
        return "errors" if self._saved else "failed"

    def _download(self, info: dict, resume: bool) -> None:
        self._unresumable = False
        options = {
            **self.options,
            "continuedl": resume,
            "progress_hooks": [self._on_progress],
            "postprocessor_hooks": [self._on_step],
            "post_hooks": [self._on_saved],
            "logger": ErrorLogger(self._on_download_error if resume else self._on_error),
        }
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                ydl.add_post_processor(_StreamPlan(self._tracker), when="before_dl")
                ydl.process_ie_result(info, download=True)
        except Paused:
            raise  # not an error: run() handles it
        except DownloadError:
            pass  # already reported through the logger
        except YoutubeDLError as e:
            self._on_error(error_message(e))

    def _look_up(self) -> dict | None:
        """The video, or a playlist with its videos listed but not looked up."""
        logger = ErrorLogger(self._on_error)
        if self._entry is not None:
            # Not flat: with the playlist fields in `extra`, yt-dlp would only list the entry again.
            with yt_dlp.YoutubeDL({**self.options, "logger": logger}) as ydl:
                return ydl.process_ie_result(dict(self._entry), download=False, extra_info=self._extra)
        with yt_dlp.YoutubeDL({**self.options, "extract_flat": "in_playlist", "logger": logger}) as ydl:
            return ydl.extract_info(self.url, download=False)

    def _stopped(self) -> str:
        if not self._cancel:
            return "paused"
        for path in self._partial:
            for leftover in glob.glob(glob.escape(path) + "*"):  # .part, .ytdl, -Frag pieces
                try:
                    os.remove(leftover)
                except OSError:
                    pass
        return "cancelled"

    # ---- yt-dlp hooks, on the download thread ----

    def _on_error(self, message: str) -> None:
        self._errors += 1
        self._report("error", message)

    def _on_download_error(self, message: str) -> None:
        # The server refuses to continue a partial file, e.g. one paused just as it finished, or one the site now
        # serves at another size. yt-dlp's own recovery doesn't work on every site (YouTube), so start over.
        if UNRESUMABLE in message:
            self._unresumable = True
        else:
            self._on_error(message)

    def _on_progress(self, status: dict) -> None:
        if self._pause.is_set():
            raise Paused()
        if status["status"] in ("downloading", "finished"):
            if status["status"] == "downloading":
                self._downloaded = True
                self._partial.update(p for p in (status.get("tmpfilename"), status.get("filename")) if p)
            progress = self._tracker.update(status)  # every status counts towards the figure
            now = time.monotonic()
            if status["status"] == "finished" or now - self._last_report >= REPORT_INTERVAL:
                self._last_report = now
                self._report("progress", progress)

    def _on_step(self, status: dict) -> None:
        step = status.get("postprocessor")
        if status["status"] == "started" and step in STEP_MESSAGES:
            self._report("step", STEP_MESSAGES[step])

    def _on_saved(self, path: str) -> None:
        self._saved += 1
        self._partial.clear()  # complete: nothing to clean up on cancel
        self._report("saved", path, self._downloaded)
        self._downloaded = False

