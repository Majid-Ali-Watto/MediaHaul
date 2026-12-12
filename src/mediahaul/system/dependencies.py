"""Checks for the programs MediaHaul relies on, with the command that installs each one on this system."""

from __future__ import annotations

import platform
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from . import IS_MACOS, IS_WINDOWS

# Linux package managers and the package names they use: (manager, install command, tkinter, ffmpeg).
_LINUX_PACKAGES = [
    ("apt-get", "sudo apt install", "python3-tk", "ffmpeg"),
    ("dnf", "sudo dnf install", "python3-tkinter", "ffmpeg-free"),
    ("pacman", "sudo pacman -S", "tk", "ffmpeg"),
    ("zypper", "sudo zypper install", "python3-tk", "ffmpeg"),
]


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    fix: str = ""  # how to install it when missing
    required: bool = True  # False: MediaHaul still works without it, with less


def _linux_install(kind: str) -> str:
    for manager, command, tk_package, ffmpeg_package in _LINUX_PACKAGES:
        if shutil.which(manager):
            return f"{command} {tk_package if kind == 'tk' else ffmpeg_package}"
    return f"install {'Tkinter for Python 3' if kind == 'tk' else 'ffmpeg'} with your package manager"


def ffmpeg_install_command() -> str:
    if IS_WINDOWS:
        return "winget install Gyan.FFmpeg   (then open a new terminal)"
    if IS_MACOS:
        return "brew install ffmpeg"
    return _linux_install("ffmpeg")


def tk_install_command() -> str:
    if IS_WINDOWS:
        return "reinstall Python from python.org with \"tcl/tk and IDLE\" ticked"
    if IS_MACOS:
        return "brew install python-tk"
    return _linux_install("tk")


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def _find_program(name: str) -> str | None:
    # Programs installed by pip sit next to the Python executable, which may not be on PATH.
    return shutil.which(name) or shutil.which(name, path=str(Path(sys.executable).parent))


def checks() -> list[Check]:
    results = [Check("Python", sys.version_info >= (3, 11), platform.python_version(),
                     fix="install Python 3.11 or newer from python.org")]
    try:
        import tkinter
        results.append(Check("Tkinter", True, str(tkinter.TkVersion)))
    except ImportError:
        results.append(Check("Tkinter", False, "not installed", fix=tk_install_command()))
    try:
        import yt_dlp
        results.append(Check("yt-dlp", True, yt_dlp.version.__version__))
    except ImportError:
        results.append(Check("yt-dlp", False, "not installed", fix="run the setup script again"))

    deno = _find_program("deno")
    results.append(Check("JavaScript runtime", deno is not None,
                         f"deno, at {deno}" if deno else "deno not found; YouTube may offer fewer formats",
                         fix="run the setup script again", required=False))
    ffmpeg = shutil.which("ffmpeg")
    results.append(Check("FFmpeg", ffmpeg is not None,
                         f"at {ffmpeg}" if ffmpeg else "not found; needed for HD video and MP3",
                         fix=ffmpeg_install_command(), required=False))
    return results
