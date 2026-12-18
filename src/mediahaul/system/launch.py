"""Starting programs: opening a folder in the file manager and starting MediaHaul itself."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .. import APP_ID
from . import IS_MACOS, IS_WINDOWS


def open_folder(path: str | Path) -> None:
    """Shows a folder in Explorer, Finder or the Linux file manager. Raises OSError on failure."""
    if IS_WINDOWS:
        os.startfile(path)  # noqa: S606 (Windows only)
    else:
        subprocess.Popen(["open" if IS_MACOS else "xdg-open", str(path)])


def gui_python() -> Path:
    """The Python that runs MediaHaul. On Windows, pythonw.exe, which opens no console window."""
    exe = Path(sys.executable)
    if IS_WINDOWS and exe.name.lower() == "python.exe" and exe.with_name("pythonw.exe").exists():
        return exe.with_name("pythonw.exe")
    return exe


def app_command() -> list[str]:
    """Command line that starts MediaHaul with the current Python environment. Outside Windows, the installed
    `mediahaul` script when there is one: launchers and task managers such as GNOME's Resources match running
    programs to a shortcut by its command's name, and a bare `python` would match every Python process.
    Windows keeps pythonw.exe, as the script there would open a console window."""
    if getattr(sys, "frozen", False):  # the installed app: its executable is MediaHaul itself
        return [sys.executable]
    script = gui_python().with_name(APP_ID)
    if not IS_WINDOWS and script.is_file():
        return [str(script)]
    return [str(gui_python()), "-m", APP_ID]


def start_new_instance() -> None:
    subprocess.Popen(app_command())


def folder_chooser_command(initial: str, title: str) -> list[str] | None:
    """On Linux, a command that shows the desktop's own folder chooser and prints the chosen folder: Tk's
    built-in one looks dated there. kdialog on KDE, zenity elsewhere. None when neither is installed, and on
    Windows and macOS, where Tk already uses the system dialog."""
    if IS_WINDOWS or IS_MACOS:
        return None
    zenity, kdialog = shutil.which("zenity"), shutil.which("kdialog")
    if kdialog and ("KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "") or not zenity):
        return [kdialog, "--title", title, "--getexistingdirectory", initial]
    if zenity:
        return [zenity, "--file-selection", "--directory", f"--title={title}",
                f"--filename={os.path.join(initial, '')}"]  # the trailing separator opens the folder itself
    return None


def run_folder_chooser(command: list[str]) -> str | None:
    """Runs a folder_chooser_command and waits. Returns the folder, or None if cancelled. Raises OSError."""
    result = subprocess.run(command, capture_output=True, text=True)
    folder = result.stdout.strip()
    return folder if result.returncode == 0 and folder else None
