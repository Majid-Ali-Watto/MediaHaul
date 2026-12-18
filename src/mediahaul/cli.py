"""Command line: starts the app, or checks the setup and manages the launcher shortcut."""

from __future__ import annotations

import argparse
import os
import platform
import sys

from . import APP_ID, APP_NAME, __version__


def _check() -> int:
    from . import settings
    from .system import dependencies
    from .system.paths import default_download_dir

    print(f"{APP_NAME} {__version__} on {platform.system()} {platform.machine()}\n")
    results = dependencies.checks()
    for check in results:
        status = "ok" if check.ok else ("missing" if check.required else "optional")
        print(f"  [{status:^8}] {check.name}: {check.detail}")
        if not check.ok and check.fix:
            print(f"             To fix: {check.fix}")
    print(f"\n  Settings:  {settings.default_path()}")
    print(f"  Downloads: {settings.load().get('folder') or default_download_dir()}")
    missing = [c.name for c in results if c.required and not c.ok]
    if missing:
        print(f"\n{APP_NAME} can't start until this is fixed: {', '.join(missing)}.")
        return 1
    print("\nEverything needed is installed.")
    return 0


def _shortcut(install: bool) -> int:
    from .system import shortcuts

    try:
        if install:
            print(f"Added {APP_NAME} to your applications: {shortcuts.install()}")
        else:
            removed = shortcuts.uninstall()
            print(f"Removed {removed}" if removed else "There was no shortcut to remove.")
    except (OSError, RuntimeError) as e:
        print(f"Error: {e}")
        return 1
    return 0


def _prepare_bundle() -> None:
    """In the installed app (a PyInstaller bundle), the programs shipped beside it, FFmpeg on Windows and Deno,
    are found through PATH like installed ones. A windowed bundle has no console: output goes nowhere instead
    of failing."""
    os.environ["PATH"] = os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")  # noqa: SIM115 (open for the life of the app)
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")  # noqa: SIM115


def main(argv: list[str] | None = None) -> int:
    if getattr(sys, "frozen", False):
        _prepare_bundle()
    parser = argparse.ArgumentParser(prog=APP_ID, description=f"{APP_NAME}: download videos, playlists and audio.")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="check that everything it needs is installed")
    actions.add_argument("--install-shortcut", action="store_true",
                         help="add it to the applications menu (Linux), Start menu (Windows) or Applications (macOS)")
    actions.add_argument("--uninstall-shortcut", action="store_true", help="remove that shortcut")
    args = parser.parse_args(argv)

    if args.check:
        return _check()
    if args.install_shortcut or args.uninstall_shortcut:
        return _shortcut(args.install_shortcut)

    from .ui.app import run  # imported here so the commands above work even without a display
    run()
    return 0
