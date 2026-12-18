#!/usr/bin/env python3
"""Builds an installer that needs nothing else installed: a .deb on Linux, a setup .exe on Windows.

    .venv/bin/python scripts/build_package.py                     (Linux; or: make package)
    .venv\\Scripts\\python scripts\\build_package.py --ffmpeg DIR    (Windows; needs Inno Setup's iscc)

Run it with a Python that has MediaHaul installed with the "package" extra (PyInstaller). PyInstaller bundles
Python, MediaHaul and its packages into dist/mediahaul/, with Deno beside the executable. The .deb depends on the
system's ffmpeg package; the Windows installer ships ffmpeg.exe and ffprobe.exe from DIR (a static FFmpeg
build's bin folder, with its licence one level up). Results go to dist/.

The bundle holds a fixed yt-dlp: when sites change, publish a new release with an updated yt-dlp.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "package"
DIST = ROOT / "dist"
BUNDLE = DIST / "mediahaul"  # PyInstaller's onedir output; the executable inside is named the same
WINDOWS = os.name == "nt"

sys.path.insert(0, str(ROOT / "src"))
from mediahaul import APP_ID, APP_NAME, __version__  # noqa: E402
from mediahaul.icon import ensure_icon_files  # noqa: E402
from mediahaul.system.shortcuts import DESCRIPTION, desktop_entry  # noqa: E402

MAINTAINER = "Majid Ali <124262390+Majid-Ali-Watto@users.noreply.github.com>"  # as in the commits
HOMEPAGE = "https://github.com/Majid-Ali-Watto/MediaHaul"


def run(*args: str | Path, cwd: Path | None = None) -> None:
    print("+", " ".join(str(a) for a in args), flush=True)
    subprocess.run([str(a) for a in args], check=True, cwd=cwd)


def build_bundle() -> Path:
    """Runs PyInstaller and adds Deno. Returns the bundle's executable."""
    icons = ensure_icon_files(BUILD / "icons")
    launcher = BUILD / "launcher.py"  # PyInstaller needs a script, not `-m mediahaul`
    launcher.write_text("import sys\n\nfrom mediahaul.cli import main\n\nsys.exit(main())\n", encoding="utf-8")
    shutil.rmtree(BUNDLE, ignore_errors=True)
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
        "--name", APP_ID, "--windowed",
        *(["--icon", icons.ico] if WINDOWS else []),  # Linux takes its icon from the .desktop file
        "--paths", ROOT / "src", "--collect-data", "customtkinter",
        "--hidden-import", "PIL._tkinter_finder",  # ImageTk loads it at run time; without it the window fails
        "--distpath", DIST, "--workpath", BUILD / "work", "--specpath", BUILD, launcher)

    from deno import find_deno_bin  # installed with yt-dlp[deno]; YouTube needs a JavaScript runtime

    shutil.copy2(find_deno_bin(), BUNDLE)  # yt-dlp looks beside the executable first
    return BUNDLE / (f"{APP_ID}.exe" if WINDOWS else APP_ID)


def check_bundle(executable: Path) -> None:
    """The bundle starts and finds what it needs (`--check` fails when something required is missing)."""
    run(executable, "--check")


# ---------------- Linux: .deb ----------------

def deb_architecture() -> str:
    return subprocess.run(["dpkg", "--print-architecture"], capture_output=True, text=True,
                          check=True).stdout.strip()


def build_deb() -> Path:
    arch = deb_architecture()
    root = BUILD / "deb"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(BUNDLE, root / "opt" / APP_ID, symlinks=True)
    (root / "usr" / "bin").mkdir(parents=True)
    (root / "usr" / "bin" / APP_ID).symlink_to(f"/opt/{APP_ID}/{APP_ID}")

    applications = root / "usr" / "share" / "applications"
    applications.mkdir(parents=True)
    # The command is named mediahaul, not python: task managers match the running app to this entry by it.
    (applications / f"{APP_ID}.desktop").write_text(desktop_entry([APP_ID], APP_ID), encoding="utf-8")
    icon_dir = root / "usr" / "share" / "icons" / "hicolor" / "512x512" / "apps"
    icon_dir.mkdir(parents=True)
    shutil.copy2(ensure_icon_files(BUILD / "icons").png, icon_dir / f"{APP_ID}.png")

    root.chmod(0o755)
    for path in root.rglob("*"):  # dpkg keeps the build's modes, which follow the umask
        if not path.is_symlink():
            path.chmod(0o755 if path.is_dir() or os.access(path, os.X_OK) else 0o644)
    size_kb = sum(f.stat().st_size for f in root.rglob("*") if f.is_file() and not f.is_symlink()) // 1024
    control = root / "DEBIAN" / "control"
    control.parent.mkdir()
    control.write_text("\n".join([
        f"Package: {APP_ID}",
        f"Version: {__version__}",
        f"Architecture: {arch}",
        f"Maintainer: {MAINTAINER}",
        f"Installed-Size: {size_kb}",
        "Depends: ffmpeg",
        "Section: video",
        "Priority: optional",
        f"Homepage: {HOMEPAGE}",
        f"Description: {DESCRIPTION.lower()}",
        f" {APP_NAME} downloads videos, playlists and audio from YouTube and 1000+ other sites, built on yt-dlp.",
        "",
    ]), encoding="utf-8")
    output = DIST / f"{APP_ID}_{__version__}_{arch}.deb"
    run("dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, output)
    return output


# ---------------- Windows: setup .exe ----------------

def add_ffmpeg(ffmpeg_bin: Path) -> None:
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        shutil.copy2(ffmpeg_bin / name, BUNDLE)
    licence = next((p for p in (ffmpeg_bin.parent / "LICENSE.txt", ffmpeg_bin.parent / "LICENSE") if p.exists()),
                   None)
    if licence is None:
        raise SystemExit(f"No FFmpeg licence file beside {ffmpeg_bin}; it must ship with ffmpeg.exe.")
    shutil.copy2(licence, BUNDLE / "FFmpeg-LICENSE.txt")


def build_windows_installer() -> Path:
    iscc = shutil.which("iscc") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    run(iscc, f"/DAppVersion={__version__}", f"/DSourceDir={BUNDLE}", f"/DOutputDir={DIST}",
        f"/DIconFile={ensure_icon_files(BUILD / 'icons').ico}", ROOT / "packaging" / "windows" / "mediahaul.iss")
    return DIST / f"{APP_NAME}-{__version__}-setup.exe"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--ffmpeg", type=Path, help="Windows: folder holding ffmpeg.exe and ffprobe.exe to ship")
    args = parser.parse_args()
    if sys.platform == "darwin":
        print("Packages are built for Linux (.deb) and Windows (.exe) only.", file=sys.stderr)
        return 1
    if WINDOWS and not args.ffmpeg:
        parser.error("on Windows, --ffmpeg is required: the installer ships FFmpeg")

    executable = build_bundle()
    if WINDOWS:
        add_ffmpeg(args.ffmpeg)
    check_bundle(executable)
    output = build_windows_installer() if WINDOWS else build_deb()
    print(f"\nBuilt {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
