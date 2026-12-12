"""Where MediaHaul keeps its files, following each platform's conventions."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .. import APP_ID, APP_NAME
from . import IS_MACOS, IS_WINDOWS


def config_dir() -> Path:
    """Settings: %APPDATA%\\MediaHaul, ~/Library/Application Support/MediaHaul or ~/.config/mediahaul."""
    if IS_WINDOWS:
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / APP_NAME
    if IS_MACOS:
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_ID


def data_dir() -> Path:
    """Generated files such as icons: %LOCALAPPDATA%\\MediaHaul, Application Support or ~/.local/share/mediahaul."""
    if IS_WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / APP_NAME
    if IS_MACOS:
        return config_dir()
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP_ID


def default_download_dir() -> Path:
    """The user's Downloads folder (localised on Linux), or the home folder if there is none."""
    home = Path.home()
    if not (IS_WINDOWS or IS_MACOS) and shutil.which("xdg-user-dir"):
        try:
            result = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=2)
            folder = Path(result.stdout.strip())
            if result.returncode == 0 and folder.is_dir() and folder != home:
                return folder
        except (OSError, subprocess.SubprocessError):
            pass
    downloads = home / "Downloads"
    return downloads if downloads.is_dir() else home
