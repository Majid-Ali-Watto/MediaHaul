"""The main window and its controller: settings, the link preview, and the download queue.

Lookups and downloads run on worker threads. They never touch widgets: they put events on a queue
that the Tk thread drains every POLL_MS, calling the matching _on_<event> method.
"""

from __future__ import annotations

import dataclasses
import os
import queue
import threading
import tkinter as tk

import customtkinter as ctk
import yt_dlp
from PIL import Image, ImageTk

from .. import APP_ID, APP_NAME, core, history, settings
from ..core import AUDIO, BEST, VIDEO, DownloadQueue, MediaInfo
from ..icon import ensure_icon_files, render_icon
from ..system import IS_MACOS, IS_WINDOWS
from ..system.dependencies import has_ffmpeg
from ..system.launch import open_folder, start_new_instance
from ..system.paths import data_dir
from . import theme, widgets
from .components import Composer, DownloadRow, DownloadsPanel, Header, PlaylistPicker, dialog
from .thumbnails import fetch_thumbnail

POLL_MS = 100
BIG_PLAYLIST = 50  # downloading more videos than this at once asks first
MIX_START = 25  # videos of a YouTube Mix chosen at first: a Mix goes on for hundreds
ROWS_PER_STEP = 20  # rows of a playlist's videos made at a time, so a long playlist doesn't freeze the window
HISTORY_SAVE_MS = 1000  # changes to the download list are saved together, this long after the first
MAX_CONTENT_WIDTH = 1120  # on wide or maximized windows the content stays this wide, centred
MIN_SIDE_PADDING = 26
KEY = "Command" if IS_MACOS else "Control"
KEY_LABEL = "⌘" if IS_MACOS else "Ctrl+"


def _in_background(work, *args) -> None:
    threading.Thread(target=work, args=args, daemon=True).start()


class MediaHaulApp:
    def __init__(self, root: ctk.CTk):
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.settings = settings.load()
        self.ffmpeg = has_ffmpeg()
        limit = self.settings["parallel"] if self.settings["parallel"] in core.LIMITS else core.DEFAULT_LIMIT
        self.queue = DownloadQueue(lambda item_id, *event: self.events.put(("item", item_id, *event)), limit=limit)
        self.rows: dict[int, DownloadRow] = {}
        self.parents: dict[int, int] = {}  # row of a playlist video -> row of its playlist
        self.history_due = False  # a save of the download list is scheduled

        # The link preview. Results of superseded lookups are ignored by comparing ids.
        self.lookup_id = 0
        self.checked_url = ""
        self.url_text = ""  # last seen text of the link field, to notice edits
        self.preview_info: MediaInfo | None = None
        self.preview_image: Image.Image | None = None
        self.chosen: set[int] | None = None  # playlist positions to download; None means all of them
        self.picker: PlaylistPicker | None = None  # open while choosing the previewed playlist's videos
        self.download_when_ready = False  # Download was pressed while the link was being looked up
        self.heights = list(core.DEFAULT_HEIGHTS)

        self._build()
        self._restore_history()
        self._refresh_qualities()
        self._bind_keys()
        root.after(POLL_MS, self._poll)
        root.after(50, self.composer.focus)

    # ---------------- layout ----------------

    def _build(self) -> None:
        root = self.root
        root.title(APP_NAME)
        root.configure(fg_color=theme.BG)
        root.geometry(f"860x{min(880, root.winfo_screenheight() - 80)}")
        root.minsize(760, 700)
        fonts = theme.Fonts.create(root)

        main = ctk.CTkFrame(root, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=MIN_SIDE_PADDING, pady=(20, 12))
        root.bind("<Configure>", lambda e: self._centre_content(main, e), add="+")
        main.grid_columnconfigure(0, weight=1)

        Header(main, fonts, self.settings["appearance"], self._on_appearance).grid(
            row=0, column=0, sticky="ew", pady=(0, 18))
        if not self.ffmpeg:
            widgets.notice(main, font=fonts.small, text=(
                "FFmpeg isn't installed, so videos are limited to files that already include sound "
                f"(often 360p) and audio is saved as M4A. Run \"{APP_ID} --check\" to see how to install it."),
            ).grid(row=1, column=0, sticky="ew", pady=(0, 14), ipadx=12, ipady=8)

        self.composer = Composer(
            main, fonts, self.ffmpeg, self.settings["mode"], self.settings["whole_playlist"], self.settings["folder"],
            self.settings["browser"],
            on_preview=self.check_link, on_paste=self.paste, on_download=self.download,
            on_mode_change=lambda mode: self._refresh_qualities(), on_quality_change=self._remember_quality,
            on_playlist_toggle=lambda whole: self._recheck(), on_choose_videos=self.choose_videos,
            on_browser_change=self._on_browser_change)
        self.fonts = fonts
        self.composer.grid(row=2, column=0, sticky="ew")

        self.downloads = DownloadsPanel(main, fonts, self.queue.limit, list(core.LIMITS),
                                        on_open_folder=lambda: self._open(self.composer.folder),
                                        on_limit_change=self._on_limit_change,
                                        on_clear_finished=self.clear_finished)
        self.downloads.grid(row=3, column=0, sticky="nsew", pady=(22, 0))
        main.grid_rowconfigure(3, weight=1)

        footer = ctk.CTkFrame(main, fg_color="transparent")
        footer.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        footer.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(footer, font=fonts.tiny, text_color=theme.FAINT, height=16, text=(
            f"Enter preview  ·  {KEY_LABEL}Enter download  ·  {KEY_LABEL}N new window"),
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(footer, font=fonts.tiny, text_color=theme.FAINT, height=16, text=(
            f"yt-dlp {yt_dlp.version.__version__}  ·  FFmpeg {'ready' if self.ffmpeg else 'missing'}")).grid(
            row=0, column=1, sticky="e")

    @staticmethod
    def _centre_content(main: ctk.CTkFrame, event) -> None:
        if event.widget is main.master:  # sizes in screen pixels: CTk's scaling applied by hand
            scale = ctk.ScalingTracker.get_widget_scaling(main)
            side = max(round(MIN_SIDE_PADDING * scale), (event.width - round(MAX_CONTENT_WIDTH * scale)) // 2)
            if main.pack_info().get("padx") != side:
                main.pack_configure(padx=side)

    def _bind_keys(self) -> None:
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.root.bind(f"<{KEY}-Return>", lambda e: self.download())
        self.root.bind(f"<{KEY}-n>", lambda e: start_new_instance())
        self.root.bind(f"<{KEY}-q>", lambda e: self.quit())
        if IS_MACOS:
            self.root.createcommand("tk::mac::Quit", self.quit)  # the app menu's Quit and Cmd+Q

    # ---------------- settings ----------------

    def _quality_key(self) -> str:
        return "audio_quality" if self.composer.mode == AUDIO else "video_quality"

    def _refresh_qualities(self) -> None:
        if self.composer.mode == AUDIO:
            choices = core.AUDIO_QUALITIES if self.ffmpeg else [BEST]
        else:
            choices = [BEST] + [f"{h}p" for h in self.heights]
        self.composer.set_qualities(choices, self.settings[self._quality_key()])

    def _remember_quality(self, quality: str) -> None:
        self.settings[self._quality_key()] = quality

    def _save_settings(self) -> None:
        self.settings.update(mode=self.composer.mode, whole_playlist=self.composer.whole_playlist,
                             folder=self.composer.folder, browser=self.composer.browser, parallel=self.queue.limit)
        try:
            settings.save(self.settings)
        except OSError as e:
            print(f"{APP_NAME}: could not save settings: {e}")  # not worth interrupting the user

    def _on_appearance(self, value: str) -> None:
        ctk.set_appearance_mode(value)
        self.settings["appearance"] = value

    # ---------------- link preview ----------------

    def paste(self) -> None:
        try:
            text = self.root.clipboard_get().strip()
        except tk.TclError:
            self.composer.preview.show_error("The clipboard is empty", "Copy a link first, then press Paste.")
            return
        self.composer.set_url(text)
        self.check_link()

    def check_link(self) -> None:
        url = self.composer.url
        self.url_text = url
        if not url:
            self.composer.preview.show_error("Paste a link first", "Copy a video or playlist link, then press Paste.")
            self.composer.focus()
            return
        if url == self.checked_url:
            return  # already shown or on its way
        self.lookup_id += 1
        lookup_id = self.lookup_id
        self.checked_url = url
        self.preview_info = self.preview_image = self.chosen = None
        self._close_picker()
        self.composer.preview.show_loading()
        whole_playlist, browser = self.composer.whole_playlist, self.composer.browser

        def work():
            try:
                self.events.put(("preview", lookup_id, core.fetch_info(url, whole_playlist, browser)))
            except Exception as e:  # any failure must reach the UI, or the preview stays in "Looking up"
                self.events.put(("preview_failed", lookup_id, core.error_message(e)))

        _in_background(work)

    def _on_limit_change(self, limit: int) -> None:
        self.queue.set_limit(limit)
        self._sync_rows()
        self._save_settings()

    def _on_browser_change(self, browser: str) -> None:
        self._save_settings()
        if self.composer.url:  # look again, signed in: often the fix for a link that just failed
            self.checked_url = ""
            self.check_link()

    def _recheck(self) -> None:
        if self.checked_url:  # the playlist setting can change what a link means
            self.checked_url = ""
            self.check_link()

    def _on_url_edited(self) -> None:
        if self.url_text != self.checked_url:
            self.lookup_id += 1
            self.checked_url = ""
            self.preview_info = self.preview_image = self.chosen = None
            self.download_when_ready = False
            self._close_picker()
            self.composer.preview.show_hint()

    def _on_preview(self, lookup_id: int, info: MediaInfo) -> None:
        if lookup_id != self.lookup_id:
            return
        self.preview_info = info
        self.heights = info.heights or list(core.DEFAULT_HEIGHTS)
        if self.composer.mode == VIDEO:
            self._refresh_qualities()
        self.composer.preview.show_media(info)
        if info.is_mix and len(info.entries) > MIX_START:
            self.chosen = {entry.index for entry in info.entries[:MIX_START]}
            self.composer.preview.set_selection(MIX_START, len(info.entries))
        if info.thumbnail_url:
            _in_background(self._load_thumbnail, info.thumbnail_url, ("preview_thumbnail", lookup_id))
        if self.download_when_ready:
            self.download_when_ready = False
            self.root.after_idle(self.download)
        if info.videos and not info.heights:  # a playlist: its qualities are looked up after it shows
            _in_background(self._load_heights, lookup_id, info, self.composer.browser)

    def _load_heights(self, lookup_id: int, info: MediaInfo, browser: str) -> None:
        try:
            self.events.put(("preview_heights", lookup_id, core.fetch_heights(info, browser)))
        except Exception:  # the usual qualities stay on offer
            pass

    def _on_preview_heights(self, lookup_id: int, heights: list[int]) -> None:
        if lookup_id != self.lookup_id or not heights:
            return
        self.preview_info = info = dataclasses.replace(self.preview_info, heights=heights)
        self.heights = heights
        if self.composer.mode == VIDEO:
            self._refresh_qualities()
        self.composer.preview.show_media(info)
        if self.chosen is not None:
            self.composer.preview.set_selection(len(self.chosen), len(info.entries))

    def _on_preview_thumbnail(self, lookup_id: int, image: Image.Image) -> None:
        if lookup_id == self.lookup_id:
            self.preview_image = image
            self.composer.preview.set_thumbnail(image)

    def _on_preview_failed(self, lookup_id: int, message: str) -> None:
        if lookup_id == self.lookup_id:
            self.checked_url = ""
            self.download_when_ready = False
            self.composer.preview.show_error("Couldn't read this link", message)

    def choose_videos(self) -> None:
        info = self.preview_info
        if not info or not info.entries:
            return
        chosen = self.chosen if self.chosen is not None else {entry.index for entry in info.entries}
        lookup_id = self.lookup_id
        self.picker = PlaylistPicker(self.root, self.fonts, info.title, info.entries, chosen,
                                     lambda chosen: self._on_videos_chosen(lookup_id, chosen))

    def _close_picker(self) -> None:
        """The previewed link changed: its list of videos no longer applies."""
        if self.picker is not None and self.picker.winfo_exists():
            self.picker.close()
        self.picker = None

    def _on_videos_chosen(self, lookup_id: int, chosen: set[int]) -> None:
        self.picker = None
        info = self.preview_info
        if lookup_id != self.lookup_id or info is None:
            return  # the link changed while the picker was open
        self.chosen = None if len(chosen) == len(info.entries) else chosen
        self.composer.preview.set_selection(len(chosen), len(info.entries))

    def _load_thumbnail(self, url: str, event: tuple) -> None:
        try:
            self.events.put((*event, fetch_thumbnail(url)))
        except Exception:  # a missing thumbnail only leaves the placeholder
            pass

    # ---------------- downloads ----------------

    def download(self) -> None:
        url = self.composer.url
        if not url:
            self.composer.preview.show_error("Paste a link first", "Copy a video or playlist link, then press Paste.")
            self.composer.focus()
            return
        existing = self.queue.find_pending(url)
        if existing is not None:
            if existing.state == "paused":
                self.resume(existing.id)
            else:
                self.composer.preview.show_error("Already in your downloads", "This link is downloading or waiting.")
            return

        if url != self.checked_url or self.preview_info is None:
            # Looked up first: a playlist's videos are then listed once, and its size is known.
            self.download_when_ready = True
            self.check_link()
            return
        previewed, chosen = self.preview_info, self.chosen
        count = len(chosen) if chosen else len(previewed.videos)
        if count > BIG_PLAYLIST:
            answer = dialog.choose(self.root, self.fonts, f"Download all {count} videos?", (
                f"That's a long playlist. {self.queue.limit} download at a time (see At once) and the rest wait "
                "their turn. You can also pick just the videos you want."),
                [("Cancel", None, False), ("Choose videos", "choose", False), (f"Download {count}", "all", True)])
            if answer == "choose":
                self.choose_videos()
            if answer != "all":
                return
        mode, quality = self.composer.mode, self.composer.quality
        options = core.build_options(self.composer.folder, mode, quality, self.composer.whole_playlist, self.ffmpeg,
                                     playlist_items=sorted(chosen) if chosen else None,
                                     browser=self.composer.browser)
        videos = previewed.videos  # already listed: no need to list them again
        item = self.queue.add(url, options, core.choose_videos(videos, chosen) if chosen else videos)
        kind = "Video" if mode == VIDEO else "Audio"
        detail = quality if mode == VIDEO else f"{'MP3' if self.ffmpeg else 'M4A'}, {quality}"
        row = self.downloads.add_row(url=url, summary=f"{kind} · {detail}  ·  {self.composer.folder}",
                                     **self._row_actions(item.id))
        self.rows[item.id] = row
        row.set_info(previewed, len(chosen) if chosen else None)
        if self.preview_image:
            row.set_thumbnail(self.preview_image)
        if item.children:
            self._on_expand(item.id)
        self._sync_rows()
        self._save_settings()
        self.composer.set_url("")  # ready for the next link
        self._on_url_edited()

    def _row_actions(self, item_id: int) -> dict:
        return {"on_pause": lambda: self.pause(item_id), "on_resume": lambda: self.resume(item_id),
                "on_remove": lambda: self.remove(item_id), "on_open": lambda: self._open_item(item_id)}

    def _open_item(self, item_id: int) -> None:
        """The folder of the download's files: a playlist's own folder once a video of it is saved."""
        row = self.rows.get(item_id)
        saved = row.saved_paths if row else []
        if not saved and row is not None:  # a playlist: its videos' files
            saved = [p for child in row._child_rows for p in child.saved_paths]
        item = self.queue.items.get(item_id)
        if saved:
            self._open(os.path.dirname(saved[-1]))
        elif item is not None:
            self._open(item.options["paths"]["home"])

    def pause(self, item_id: int) -> None:
        self.queue.pause(item_id)
        self._sync_rows()

    def resume(self, item_id: int) -> None:
        item = self.queue.items.get(item_id)
        for i in [item_id, *(item.children if item else [])]:
            if i in self.rows:
                self.rows[i].reset_for_retry()
        self.queue.resume(item_id)
        self._sync_rows()

    def remove(self, item_id: int) -> None:
        """Cancels a download (deleting its partial files), or takes a finished one off the list."""
        self.queue.cancel(item_id)
        self._sync_rows()

    def clear_finished(self) -> None:
        self.queue.clear_finished()
        self._sync_rows()

    def _sync_rows(self) -> None:
        """Brings the rows in line with the queue: states, playlist totals, and rows of forgotten downloads."""
        gone = [i for i in self.rows if i not in self.queue.items]
        for item_id in sorted(gone, key=lambda i: i not in self.parents):  # videos before their playlist's row
            row = self.rows.pop(item_id)
            if item_id in self.parents:
                parent = self.rows.get(self.parents.pop(item_id))
                if parent is not None:
                    parent.remove_child(row)
            else:
                self.downloads.remove_row(row)  # takes its videos' rows with it
        for item_id, row in self.rows.items():
            item = self.queue.items[item_id]
            if row.state != item.state:
                row.set_state(item.state)
            if item.children:
                self._show_group_progress(item_id)
        self._save_history_soon()

    def _show_group_progress(self, group_id: int) -> None:
        """A playlist's row: how far its videos are together, and how many are done."""
        group = self.queue.items[group_id]
        # A long playlist's rows are still being made: its videos without one count as not started.
        children = [(self.queue.items[c], self.rows.get(c)) for c in group.children]
        if not children:
            return
        done = sum(item.state == "done" for item, _ in children)
        failed = sum(item.state in ("failed", "errors") for item, _ in children)
        waiting = sum(item.state == "queued" for item, _ in children)
        running = [row for item, row in children if item.state == "downloading" and row is not None]
        percent = sum(100 if item.state == "done" else (row.percent or 0) if row else 0
                      for item, row in children) / len(children)
        total = len(children)
        if group.state == "done":
            text, color = f"✓  Saved {total} video{'s' if total != 1 else ''}", theme.SUCCESS
        elif group.state in ("errors", "failed"):
            text, color = f"{done} of {total} saved, {failed} failed", theme.ERROR
        else:
            parts = [f"{done} of {total} done"]
            if running:
                parts.append(f"{len(running)} downloading")
            if waiting:
                parts.append(f"{waiting} waiting")
                speed = sum(row.speed or 0 for row in running)
                if speed:
                    parts.insert(0, f"{core.human_size(speed)}/s")
            if failed:
                parts.append(f"{failed} failed")
            if group.state == "paused":
                parts.append("paused")
            text, color = " · ".join(parts), theme.MUTED
        self.rows[group_id].set_group_progress(percent, text, color)

    def _on_expand(self, group_id: int) -> None:
        """A playlist's videos are known: a row for each, inside the playlist's row. A long playlist starts folded
        away and gets its rows a few at a time, so the window keeps responding."""
        group, row = self.queue.items.get(group_id), self.rows.get(group_id)
        if group is None or row is None:
            return
        row.make_group(folded=len(group.children) > BIG_PLAYLIST)
        self._add_video_rows(group_id)

    def _add_video_rows(self, group_id: int) -> None:
        group, row = self.queue.items.get(group_id), self.rows.get(group_id)
        if group is None or row is None:
            return  # removed meanwhile
        missing = [c for c in group.children if c not in self.rows]
        for child_id in missing[:ROWS_PER_STEP]:
            child = self.queue.items[child_id]
            number = f"{child.position}.  " if child.position else ""
            child_row = row.add_child(url=number + child.title, **self._row_actions(child_id))
            child_row.restore(child.details)  # from history, if it comes from there
            child_row.set_state(child.state)
            self.rows[child_id] = child_row
            self.parents[child_id] = group_id
        self._show_group_progress(group_id)
        if len(missing) > ROWS_PER_STEP:  # the rest once the window has redrawn
            self.root.after_idle(lambda: self.root.after(1, self._add_video_rows, group_id))

    def _on_item(self, item_id: int, kind: str, *values) -> None:
        row = self.rows.get(item_id)
        top_id = self.parents.get(item_id, item_id)
        self.queue.handle(item_id, kind, *values)
        if kind == "expand":
            self._on_expand(item_id)
        if kind in ("finished", "expand"):  # others may have started, or this was forgotten
            was_done = self.rows[top_id].state == "done" if top_id in self.rows else True
            self._sync_rows()
            top = self.queue.items.get(top_id)
            if top is not None and top.state == "done" and not was_done:
                self.root.bell()
            return
        if row is None:
            return
        if kind == "progress":
            row.set_progress(values[0])
            if item_id in self.parents:
                self._show_group_progress(self.parents[item_id])
        elif kind == "step":
            row.set_step(values[0])
        elif kind == "saved":
            row.add_saved(*values)
        elif kind == "error":
            message = values[0]
            if not self.ffmpeg and "Requested format is not available" in message:
                message += " This video needs FFmpeg to join its picture and sound."
            row.add_error(message)
        elif kind == "thumbnail":
            row.set_thumbnail(values[0])
        if kind in ("saved", "error"):
            self._save_history_soon()

    # ---------------- history ----------------

    def _restore_history(self) -> None:
        """The download list of the last run. Unfinished downloads are paused, ready to resume."""
        thumbnails = []
        for record in history.load():
            item = self.queue.restore(record)
            if item is None:
                continue
            title, summary = item.details.get("title"), item.details.get("summary")
            row = self.downloads.add_row(url=title if isinstance(title, str) else item.url,
                                         summary=summary if isinstance(summary, str) else "",
                                         **self._row_actions(item.id))
            row.restore(item.details)
            self.rows[item.id] = row
            if item.children:
                self._on_expand(item.id)
            if row.thumbnail_url:
                thumbnails.append((item.id, row.thumbnail_url))
        self._sync_rows()
        if thumbnails:
            _in_background(lambda: [self._load_thumbnail(url, ("item", i, "thumbnail")) for i, url in thumbnails])

    def _save_history_soon(self) -> None:
        if not self.history_due:
            self.history_due = True
            self.root.after(HISTORY_SAVE_MS, self._save_history)

    def _save_history(self) -> None:
        self.history_due = False
        for item_id, row in self.rows.items():
            if item_id in self.queue.items:
                self.queue.items[item_id].details = row.snapshot()
        records = [self.queue.snapshot(i.id) for i in self.queue.items.values() if i.parent is None]
        try:
            history.save([record for record in records if record is not None])
        except OSError as e:
            print(f"{APP_NAME}: could not save the download list: {e}")

    def _open(self, folder: str) -> None:
        if not os.path.isdir(folder):
            dialog.show_error(self.root, self.fonts, "This folder doesn't exist yet",
                              f"{folder}\n\nIt is created when the first file is saved there.")
            return
        try:
            open_folder(folder)
        except OSError as e:
            dialog.show_error(self.root, self.fonts, "Couldn't open the folder", str(e))

    def quit(self) -> None:
        if self.queue.has_work() and not dialog.ask(
                self.root, self.fonts, "Quit while downloading?",
                f"Downloads still running or waiting are paused, ready to resume the next time you open {APP_NAME}.",
                yes="Quit", no="Keep going"):
            return
        self._save_settings()
        self._save_history()
        self.root.destroy()

    # ---------------- worker events ----------------

    def _poll(self) -> None:
        try:
            if self.composer.url != self.url_text:  # typed, pasted or cleared
                self.url_text = self.composer.url
                self._on_url_edited()
            while True:
                kind, *args = self.events.get_nowait()
                getattr(self, f"_on_{kind}")(*args)
        except queue.Empty:
            pass
        finally:
            self.root.after(POLL_MS, self._poll)


def _set_window_icon(root: ctk.CTk) -> None:
    if IS_WINDOWS:
        # Also stops CustomTkinter from replacing it with its own icon.
        root.iconbitmap(str(ensure_icon_files(data_dir()).ico))
    else:
        root._icon_photo = ImageTk.PhotoImage(render_icon(256))  # kept referenced so Tk doesn't drop it
        root.iconphoto(True, root._icon_photo)


def run() -> None:
    ctk.set_appearance_mode(settings.load()["appearance"])  # before the window opens, to avoid a flash
    root = ctk.CTk(className=APP_ID)
    try:
        _set_window_icon(root)
    except (OSError, tk.TclError):
        pass  # the window still works with the default icon
    MediaHaulApp(root)
    root.mainloop()
