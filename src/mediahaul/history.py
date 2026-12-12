"""Remembers the download list between runs, in downloads.json inside the platform's data folder.

Records come from the window (see MediaHaulApp._history): each holds the queue's side of a download
(DownloadQueue.snapshot) and what its row shows (DownloadRow.snapshot).
"""

from __future__ import annotations

import json
from pathlib import Path

from .settings import write_json
from .system.paths import data_dir

VERSION = 1


def default_path() -> Path:
    return data_dir() / "downloads.json"


def load(path: Path | None = None) -> list[dict]:
    """Saved downloads, oldest first; a missing, unreadable or malformed file gives none."""
    try:
        saved = json.loads((path or default_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(saved, dict) or saved.get("version") != VERSION or not isinstance(saved.get("downloads"), list):
        return []
    return [record for record in saved["downloads"] if isinstance(record, dict)]


def save(records: list[dict], path: Path | None = None) -> None:
    """Raises OSError."""
    write_json(path or default_path(), {"version": VERSION, "downloads": records})
