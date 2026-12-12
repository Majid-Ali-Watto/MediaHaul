"""A download queue: runs several downloads at once, starting them in the order they were added.

A playlist link becomes a group: its job lists the videos, and each video becomes an item of its own,
so it can be paused, resumed or cancelled on its own. The group's state follows its videos'.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from .download import DownloadJob
from .formatting import error_message

# States: queued, downloading, pausing, paused, cancelling, done, errors (some files saved), failed.
PENDING = ("queued", "downloading", "pausing", "paused", "cancelling")
RETRYABLE = ("paused", "failed", "errors")
FINISHED = ("done", "errors", "failed")
RESTORABLE = ("paused", *FINISHED)
# What an unfinished download becomes when the app closes; None: it is dropped.
AT_REST = {"queued": "paused", "downloading": "paused", "pausing": "paused", "cancelling": None}
DEFAULT_LIMIT = 3
LIMITS = range(1, 7)  # choices offered for the number of downloads at once


@dataclass
class QueueItem:
    id: int
    url: str
    options: dict
    state: str = "queued"
    job: DownloadJob | None = field(default=None, repr=False)
    parent: int | None = None  # the playlist group this video belongs to
    entry: dict | None = field(default=None, repr=False)  # a playlist video as listed (see DownloadJob)
    extra: dict | None = field(default=None, repr=False)
    children: list[int] = field(default_factory=list)  # a playlist group's videos
    details: dict = field(default_factory=dict, repr=False)  # what the app shows for it, kept with it between runs

    @property
    def title(self) -> str:
        return (self.entry or {}).get("title") or self.url

    @property
    def position(self) -> int | None:
        return (self.extra or {}).get("playlist_index")


class DownloadQueue:
    """Call every method from one thread (the UI's).

    At most `limit` downloads run at the same time. Jobs run on worker threads and send events as
    report(item_id, kind, *values) (see DownloadJob), ending with "finished" and a result. `report` must hand
    events back to the calling thread, which passes every event to handle(). Items can disappear (cancelled,
    or a group whose videos are all gone): check `items` after each call.
    """

    def __init__(self, report: Callable[..., None], start: Callable[[QueueItem], None] | None = None,
                 limit: int = DEFAULT_LIMIT):
        self.items: dict[int, QueueItem] = {}
        self.limit = limit
        self._waiting: list[int] = []
        self._running: list[int] = []
        self._next_id = 1
        self._report = report
        self._start = start or self._start_thread

    def has_work(self) -> bool:
        return bool(self._running or self._waiting)

    def find_pending(self, url: str) -> QueueItem | None:
        """The unfinished download of this link, if there is one."""
        return next((i for i in self.items.values() if i.parent is None and i.url == url and i.state in PENDING),
                    None)

    def set_limit(self, limit: int) -> None:
        """A lower limit applies as downloads finish; nothing running is stopped."""
        self.limit = limit
        self._start_next()

    def add(self, url: str, options: dict, videos: list[tuple[dict, dict]] | None = None) -> QueueItem:
        """`videos`: a playlist's videos, when the link was already listed (see DownloadJob's "expand"), so it
        isn't listed again: its videos are queued right away."""
        item = self._new_item(url, options)
        if videos:
            self._expand(item.id, videos, first=False)
            self._update_group(item.id)
        else:
            self._waiting.append(item.id)
        self._start_next()
        return item

    def pause(self, item_id: int) -> None:
        item = self.items[item_id]
        if item.children:
            for child in list(item.children):
                self.pause(child)
        elif item_id in self._running and item.state == "downloading":
            item.state = "pausing"  # becomes "paused" when the job reports it stopped
            item.job.pause()
        elif item.state == "queued":
            self._waiting.remove(item_id)
            item.state = "paused"
        self._update_group(item.parent)

    def resume(self, item_id: int) -> None:
        """Puts paused or failed downloads first in line; they continue from their partial files."""
        item = self.items[item_id]
        retry = [self.items[c] for c in item.children] if item.children else [item]
        retry = [i for i in retry if i.state in RETRYABLE]
        self._waiting[0:0] = [i.id for i in retry]
        for i in retry:
            i.state = "queued"
        self._update_group(item.id if item.children else item.parent)
        self._start_next()

    def cancel(self, item_id: int) -> None:
        """Stops a download and forgets it; a running one deletes its partial files first. Finished downloads are
        only taken off the list: their files stay."""
        item = self.items.get(item_id)
        if item is None:
            return
        if item.children:
            for child in list(item.children):
                self.cancel(child)
            if item_id in self._running:  # still listing the playlist
                item.state = "cancelling"
                item.job.cancel()
        elif item_id in self._running:
            item.state = "cancelling"  # forgotten when the job reports it stopped
            item.job.cancel()
        else:
            self._forget(item)
        self._start_next()

    def clear_finished(self) -> None:
        """Takes finished downloads off the list; their files stay."""
        for item in [i for i in self.items.values() if i.parent is None and i.state in FINISHED]:
            self.cancel(item.id)

    # ---- keeping the list between runs ----

    def snapshot(self, item_id: int) -> dict | None:
        """A download as plain data (see restore), or None when it is being cancelled."""
        item = self.items[item_id]
        state = AT_REST.get(item.state, item.state)
        if state is None:
            return None
        children = [record for record in map(self.snapshot, item.children) if record is not None]
        if item.children and not children:
            return None
        return {"url": item.url, "options": item.options, "state": state, "entry": item.entry, "extra": item.extra,
                "details": item.details, "children": children}

    def restore(self, record: dict, parent: int | None = None) -> QueueItem | None:
        """Lists a download from snapshot() again, without starting it. Unfinished downloads come back paused:
        resuming continues from their partial files. Returns None for a record it can't read."""
        try:
            state = AT_REST.get(record["state"], record["state"])
            if state not in RESTORABLE:
                return None
            item = self._new_item(str(record["url"]), dict(record["options"]), state=state, parent=parent,
                                  entry=record.get("entry"), extra=record.get("extra"),
                                  details=record.get("details") if isinstance(record.get("details"), dict) else {})
        except (KeyError, TypeError, ValueError):
            return None
        for child in record.get("children") or []:
            restored = self.restore(child, item.id) if isinstance(child, dict) else None
            if restored is not None:
                item.children.append(restored.id)
        if record.get("children"):
            self._update_group(item.id)  # forgets a playlist none of whose videos could be read
        return self.items.get(item.id)

    def handle(self, item_id: int, kind: str, *values) -> None:
        """Takes note of a job's event."""
        if kind == "expand":
            self._expand(item_id, values[0])
        elif kind == "finished":
            self.finished(item_id, values[0])

    def finished(self, item_id: int, result: str) -> None:
        if item_id in self._running:
            self._running.remove(item_id)
        item = self.items.get(item_id)
        if item is not None:
            item.job = None
            if result == "cancelled" or item.state == "cancelling":
                self._forget(item)
            elif result == "expanded":
                self._update_group(item.id)
            else:
                item.state = result
                self._update_group(item.parent)
        self._start_next()

    # ---- groups ----

    def _expand(self, item_id: int, videos: list[tuple[dict, dict]], first: bool = True) -> None:
        """Makes the playlist's videos items of their own, waiting first in line (listed by the playlist's own job,
        whose turn it was) or last (listed beforehand)."""
        group = self.items.get(item_id)
        if group is None:
            return
        options = {**group.options, "noplaylist": True}
        options.pop("playlist_items", None)
        children = [self._new_item(_entry_url(entry), options, parent=group.id, entry=entry, extra=extra)
                    for entry, extra in videos]
        group.children = [child.id for child in children]
        at = 0 if first else len(self._waiting)
        self._waiting[at:at] = group.children  # in playlist order
        if group.state == "pausing":  # paused while it was being listed
            self.pause(group.id)
        elif group.state == "cancelling":
            for child in children:
                self.cancel(child.id)

    def _update_group(self, group_id: int | None) -> None:
        group = self.items.get(group_id) if group_id is not None else None
        if group is None or group.id in self._running:
            return
        states = [self.items[child].state for child in group.children]
        if not states:
            self._forget(group)  # every video cancelled, or the playlist was empty
        elif any(s in ("downloading", "pausing", "cancelling") for s in states):
            group.state = "downloading"
        elif "queued" in states:
            group.state = "queued"
        elif "paused" in states:
            group.state = "paused"
        elif all(s == "done" for s in states):
            group.state = "done"
        elif any(s in ("done", "errors") for s in states):
            group.state = "errors"
        else:
            group.state = "failed"

    # ---- helpers ----

    def _new_item(self, url: str, options: dict, **kwargs) -> QueueItem:
        item = QueueItem(self._next_id, url, options, **kwargs)
        self._next_id += 1
        self.items[item.id] = item
        return item

    def _forget(self, item: QueueItem) -> None:
        if item.id in self._waiting:
            self._waiting.remove(item.id)
        self.items.pop(item.id, None)
        parent = self.items.get(item.parent) if item.parent is not None else None
        if parent is not None:
            parent.children.remove(item.id)
            self._update_group(parent.id)

    def _start_next(self) -> None:
        while self._waiting and len(self._running) < self.limit:
            item = self.items[self._waiting.pop(0)]
            item.state = "downloading"
            item.job = DownloadJob(item.url, item.options, lambda *event, i=item.id: self._report(i, *event),
                                   entry=item.entry, extra=item.extra)
            self._running.append(item.id)
            self._start(item)
            self._update_group(item.parent)

    def _start_thread(self, item: QueueItem) -> None:
        job = item.job

        def work():
            try:
                result = job.run()
            except Exception as e:  # e.g. disk full: the queue must still move on
                self._report(item.id, "error", error_message(e))
                result = "failed"
            self._report(item.id, "finished", result)

        threading.Thread(target=work, daemon=True).start()


def _entry_url(entry: dict) -> str:
    return entry.get("webpage_url") or entry.get("url") or entry.get("id") or ""
