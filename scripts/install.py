#!/usr/bin/env python3
"""Installs MediaHaul from this folder, on Windows, macOS and Linux.

    python3 scripts/install.py          (Windows: py scripts\\install.py)

Creates a virtual environment in .venv, installs MediaHaul and its Python packages into it, checks the
system for what else is needed, and adds MediaHaul to the applications menu. Run it again to repair.
Only the Python standard library is used, so it works before anything else is installed.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
WINDOWS = os.name == "nt"
BIN = VENV / ("Scripts" if WINDOWS else "bin")
PYTHON = BIN / ("python.exe" if WINDOWS else "python")
COMMAND = BIN / ("mediahaul.exe" if WINDOWS else "mediahaul")

sys.path.insert(0, str(ROOT / "src"))  # for the install hints below, which use only the standard library
from mediahaul.system.dependencies import tk_install_command  # noqa: E402


def step(text: str) -> None:
    print(f"\n==> {text}", flush=True)


def run(*args: str | Path) -> int:
    return subprocess.run([str(a) for a in args]).returncode


def fail(text: str) -> int:
    print(f"\nError: {text}", file=sys.stderr)
    return 1


def create_venv() -> bool:
    if PYTHON.exists():
        return True
    step("Creating a virtual environment in .venv")
    try:
        venv.create(VENV, with_pip=True)
    except (subprocess.CalledProcessError, OSError):
        shutil.rmtree(VENV, ignore_errors=True)
        return False
    return True


def install(dev: bool, upgrade: bool, shortcut: bool) -> int:
    if sys.version_info < (3, 11):  # noqa: UP036 (this script must explain old versions, not crash)
        return fail(f"MediaHaul needs Python 3.11 or newer, and this is {sys.version.split()[0]}.\n"
                    "Install a newer one from https://www.python.org/downloads/ and run this again with it.")
    try:
        import tkinter  # noqa: F401
    except ImportError:
        return fail(f"Python's Tkinter is missing. To install it: {tk_install_command()}")

    if not create_venv():
        hint = " (on Debian/Ubuntu: sudo apt install python3-venv)" if sys.platform.startswith("linux") else ""
        return fail(f"Could not create the virtual environment{hint}.")

    step("Installing MediaHaul and its Python packages")
    if run(PYTHON, "-m", "pip", "install", "--quiet", "--upgrade", "pip") != 0:
        return fail("Could not update pip. Check your internet connection and run this again.")
    target = f"{ROOT}[dev]" if dev else str(ROOT)
    if run(PYTHON, "-m", "pip", "install", "--quiet", *(["--upgrade"] if upgrade else []), "-e", target) != 0:
        return fail("Installing the Python packages failed; see the messages above.")

    step("Checking the system")
    if run(PYTHON, "-m", "mediahaul", "--check") != 0:
        return 1

    if shortcut:
        step("Adding MediaHaul to your applications")
        if run(PYTHON, "-m", "mediahaul", "--install-shortcut") != 0:
            print("The shortcut could not be created; you can still start MediaHaul from the terminal.")

    where = "from your applications menu, or " if shortcut else ""
    print(f"\nDone. Start MediaHaul {where}with:\n  {COMMAND}")
    return 0


def uninstall() -> int:
    if PYTHON.exists():
        step("Removing the shortcut")
        run(PYTHON, "-m", "mediahaul", "--uninstall-shortcut")
    step("Removing .venv")
    shutil.rmtree(VENV, ignore_errors=True)
    print("\nDone. Your settings and downloaded files were kept.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Install MediaHaul from this folder.")
    parser.add_argument("--upgrade", action="store_true", help="also update yt-dlp and the other packages")
    parser.add_argument("--no-shortcut", action="store_true", help="don't add MediaHaul to the applications menu")
    parser.add_argument("--dev", action="store_true", help="also install the development tools (ruff)")
    parser.add_argument("--uninstall", action="store_true", help="remove the shortcut and .venv")
    args = parser.parse_args()
    if args.uninstall:
        return uninstall()
    return install(dev=args.dev, upgrade=args.upgrade, shortcut=not args.no_shortcut)


if __name__ == "__main__":
    sys.exit(main())
