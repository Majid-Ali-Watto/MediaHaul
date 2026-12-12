"""Remembers the user's choices between runs, in settings.json inside the platform's config folder."""

from __future__ import annotations

import json
from pathlib import Path

from .system.paths import config_dir, default_download_dir


def defaults() -> dict:
    return {
        "folder": str(default_download_dir()),
        "mode": "video",
        "video_quality": "Best",
        "audio_quality": "192 kbps",
        "whole_playlist": True,
        "parallel": 3,  # downloads at once
        "browser": "",  # sign in with this browser's cookies (a key of core.BROWSERS); "" for none
        "appearance": "System",  # System, Light or Dark
    }


def default_path() -> Path:
    return config_dir() / "settings.json"


def load(path: Path | None = None) -> dict:
    """Saved settings over the defaults; a missing, unreadable or malformed file gives the defaults."""
    result = defaults()
    try:
        saved = json.loads((path or default_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return result
    if isinstance(saved, dict):
        for key, default in result.items():
            if isinstance(saved.get(key), type(default)):
                result[key] = saved[key]
    return result


def save(settings: dict, path: Path | None = None) -> None:
    """Raises OSError."""
    write_json(path or default_path(), settings)


def write_json(target: Path, data) -> None:
    """Writes atomically, so a crash mid-write can't leave a half-written file. Values JSON can't hold (a
    yt-dlp object, say) are written as null. Raises OSError."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, default=lambda value: None), encoding="utf-8")
    temp.replace(target)
