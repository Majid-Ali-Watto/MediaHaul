"""Adding MediaHaul to the system launcher: the Linux applications menu, the Windows Start menu,
or the Applications folder on macOS. Each shortcut starts the Python environment it was installed from."""

from __future__ import annotations

import os
import plistlib
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from .. import APP_ID, APP_NAME, __version__
from ..icon import ensure_icon_files
from . import IS_MACOS, IS_WINDOWS
from .launch import app_command
from .paths import data_dir

DESCRIPTION = "Download videos, playlists and audio"
MAC_BUNDLE_ID = f"local.{APP_ID}"
WM_CLASS = APP_ID.capitalize()  # Tk's window class for className=APP_ID; lets docks match the window


def shortcut_path() -> Path:
    if IS_WINDOWS:
        start_menu = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return start_menu / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_NAME}.lnk"
    if IS_MACOS:
        return Path.home() / "Applications" / f"{APP_NAME}.app"
    applications = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "applications"
    return applications / f"{APP_ID}.desktop"


def install() -> Path:
    """Creates or replaces the shortcut and returns where it is. Raises OSError or RuntimeError."""
    icons = ensure_icon_files(data_dir())
    path = shortcut_path()
    command = app_command()
    if IS_WINDOWS:
        path.parent.mkdir(parents=True, exist_ok=True)
        _run_powershell(windows_shortcut_script(path, command, icons.ico))
    elif IS_MACOS:
        _install_mac_app(path, command, icons.icns)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(desktop_entry(command, icons.png), encoding="utf-8")
        _refresh_linux_menu(path.parent)
    return path


def uninstall() -> Path | None:
    """Removes the shortcut. Returns its path, or None when there was none."""
    path = shortcut_path()
    if not path.exists():
        return None
    if IS_MACOS:
        if not _is_our_mac_app(path):
            raise RuntimeError(f"{path} was not created by {APP_NAME}; leaving it alone.")
        shutil.rmtree(path)
    else:
        path.unlink()
        if not IS_WINDOWS:
            _refresh_linux_menu(path.parent)
    return path


# ---------------- Linux ----------------

def _desktop_quote(arg: str) -> str:
    """Quotes one Exec argument as the Desktop Entry specification requires."""
    if re.search(r"[\s\"'\\<>~|&;$*?#()`]", arg):
        arg = '"' + re.sub(r'(["`$\\])', r"\\\1", arg) + '"'
    # The whole value is also unescaped as a string, so backslashes are doubled again; % is reserved.
    return arg.replace("\\", "\\\\").replace("%", "%%")


def desktop_entry(command: list[str], icon: Path | str) -> str:
    """`icon` is a file, or an icon theme name for installed packages."""
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.0",
        f"Name={APP_NAME}",
        "GenericName=Media Downloader",
        f"Comment={DESCRIPTION}",
        "Exec=" + " ".join(_desktop_quote(arg) for arg in command),
        f"Icon={icon}",
        "Terminal=false",
        "Categories=AudioVideo;Network;",
        "Keywords=video;audio;download;playlist;mp3;youtube;",
        "StartupNotify=true",
        f"StartupWMClass={WM_CLASS}",
        "",
    ])


def _refresh_linux_menu(folder: Path) -> None:
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(folder)], capture_output=True)  # optional, best effort


# ---------------- Windows ----------------

def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def windows_shortcut_script(path: Path, command: list[str], icon: Path) -> str:
    """PowerShell that writes a .lnk shortcut through the WScript.Shell COM object."""
    return "; ".join([
        f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut({_ps_quote(str(path))})",
        f"$s.TargetPath = {_ps_quote(command[0])}",
        f"$s.Arguments = {_ps_quote(subprocess.list2cmdline(command[1:]))}",
        f"$s.IconLocation = {_ps_quote(str(icon))}",
        f"$s.WorkingDirectory = {_ps_quote(str(Path.home()))}",
        f"$s.Description = {_ps_quote(DESCRIPTION)}",
        "$s.Save()",
    ])


def _run_powershell(script: str) -> None:
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Could not create the Start menu shortcut: {result.stderr.strip()}")


# ---------------- macOS ----------------

def mac_info_plist() -> dict:
    return {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": MAC_BUNDLE_ID,
        "CFBundleExecutable": APP_NAME,
        "CFBundleIconFile": "icon.icns",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "NSHighResolutionCapable": True,
    }


def _is_our_mac_app(path: Path) -> bool:
    try:
        with open(path / "Contents" / "Info.plist", "rb") as f:
            return plistlib.load(f).get("CFBundleIdentifier") == MAC_BUNDLE_ID
    except (OSError, plistlib.InvalidFileException):
        return False


def _install_mac_app(path: Path, command: list[str], icon: Path) -> None:
    """A minimal .app bundle whose executable is a shell script that starts MediaHaul."""
    if path.exists():
        if not _is_our_mac_app(path):
            raise RuntimeError(f"{path} already exists and was not created by {APP_NAME}.")
        shutil.rmtree(path)
    contents = path / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    (contents / "Resources").mkdir()
    launcher = contents / "MacOS" / APP_NAME
    launcher.write_text("#!/bin/sh\nexec " + " ".join(shlex.quote(arg) for arg in command) + ' "$@"\n',
                        encoding="utf-8")
    launcher.chmod(0o755)
    shutil.copyfile(icon, contents / "Resources" / "icon.icns")
    with open(contents / "Info.plist", "wb") as f:
        plistlib.dump(mac_info_plist(), f)
