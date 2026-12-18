# MediaHaul

A desktop app for downloading videos, playlists and audio from YouTube, Instagram, Facebook, TikTok and the 1000+ other sites supported by [yt-dlp](https://github.com/yt-dlp/yt-dlp). Runs on Windows, macOS and Linux.

![MediaHaul downloading a playlist, three videos at once](docs/screenshots/main-dark.png)

| Light theme | Choosing a playlist's videos |
|-------------|------------------------------|
| ![Light theme](docs/screenshots/main-light.png) | ![Choose videos](docs/screenshots/choose-videos.png) |

## Features

- Any site yt-dlp supports: YouTube, Instagram, Facebook, TikTok, X, Reddit, Vimeo, SoundCloud, Dailymotion, Twitch, direct links to video files and [1000+ more](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)
- Sites that need an account (Facebook, Reddit, private Instagram posts, members-only videos) work through **Sign in with**: MediaHaul uses the sign-in of a browser you choose
- Paste a link to preview it: thumbnail, title, channel, length and available qualities
- Video as MP4 (Best or a maximum resolution) or audio only as MP3 (Best, 320, 192 or 128 kbps)
- Parallel downloads: up to 3 at once by default (choose 1–6 with **At once** above the list). A playlist's videos download in parallel too, within the same limit; more links wait their turn
- Each video of a playlist is its own download, listed under the playlist (fold it away with the arrow): pause, resume, retry or cancel any one of them, or the whole playlist at once
- A downloads list with thumbnails, steady progress (one figure per video, never jumping back), speed and time left, and buttons to pause, resume, retry, remove or open the folder
- Whole playlists, saved to a `Playlist - <name>/` folder with numbered files, or just the one video when a link is part of a playlist
- Choose which videos of a playlist to download: tick or untick them, filter by title, select all or none
- Pause and resume, even after closing the app: the downloads list is kept between runs, and unfinished downloads come back paused, ready to resume from their partial files
- One unavailable video in a playlist is skipped instead of stopping the rest
- Light and dark themes (follows your system, or pick one)
- Remembers your folder, format and quality; several windows at once (`Ctrl+N`, `⌘N` on macOS)

## Install

Download the installer for your system from the [latest release](https://github.com/Majid-Ali-Watto/MediaHaul/releases/latest). It includes everything MediaHaul needs; nothing else to install.

- **Windows:** run `MediaHaul-<version>-setup.exe`. It installs for your account without administrator rights (FFmpeg included) and adds MediaHaul to the Start menu. Uninstall it from Settings → Apps.
- **Debian, Ubuntu, Mint:** `sudo apt install ./mediahaul_<version>_amd64.deb` (installs FFmpeg too). Uninstall with `sudo apt remove mediahaul`.

The installers carry a fixed version of yt-dlp. When a site stops working, install the newest release. For macOS and other Linux systems, install from source as below.

To publish a release: set `__version__` in `src/mediahaul/__init__.py`, commit, then tag and push (`git tag v1.2.0 && git push origin v1.2.0`). The Release workflow builds both installers and attaches them to a GitHub release. `make package` builds the .deb locally into `dist/`.

## Install from source

You need **Python 3.11+** with Tkinter, and **FFmpeg** (for HD video and MP3). Install them for your system, then run the installer. That's it.

### Windows (PowerShell)

```powershell
winget install Python.Python.3.13 Gyan.FFmpeg Git.Git
# open a new PowerShell window so the new programs are found, then:
git clone https://github.com/Majid-Ali-Watto/MediaHaul.git mediahaul
cd mediahaul
py scripts\install.py
```

### macOS (with [Homebrew](https://brew.sh))

```bash
brew install python python-tk ffmpeg git
git clone https://github.com/Majid-Ali-Watto/MediaHaul.git mediahaul
cd mediahaul
python3 scripts/install.py
```

### Linux

```bash
# Debian / Ubuntu / Mint
sudo apt install python3 python3-venv python3-tk ffmpeg git
# Fedora
sudo dnf install python3 python3-tkinter ffmpeg-free git
# Arch / Manjaro
sudo pacman -S python tk ffmpeg git
# openSUSE
sudo zypper install python3 python3-tk ffmpeg git

git clone https://github.com/Majid-Ali-Watto/MediaHaul.git mediahaul
cd mediahaul
python3 scripts/install.py
```

The installer creates a private environment in `.venv`, installs MediaHaul with everything it needs from Python's package index (yt-dlp, the Deno JavaScript runtime YouTube requires, CustomTkinter, Pillow), checks your system and tells you the exact command for anything missing, and adds **MediaHaul** to your Start menu, Applications folder or applications menu.

### Alternative: pipx

With [pipx](https://pipx.pypa.io), MediaHaul gets its own environment and a `mediahaul` command on your PATH:

```bash
pipx install .
mediahaul --install-shortcut
```

## Using it

1. Paste a link (**Paste** pastes and previews it in one go; or type it and press **Enter**).
2. Choose **Video** or **Audio**, a quality, and where to save. For a playlist, **Choose videos** lists its videos so you can untick the ones to skip (all are ticked at first; a YouTube Mix, which runs to hundreds of videos, starts with its first 25). Downloading more than 50 videos at once asks first.
3. Click **Download** (or press `Ctrl+Enter`, `⌘Enter` on macOS). The link field clears so you can add the next one; downloads start in order, several at once.
4. If a site says it needs an account, sign in to it in your browser and choose that browser under **Sign in with**; the link is checked again straight away.
5. In **Downloads**, use a row's buttons to pause, resume, retry, cancel or open its folder. A playlist's row controls all its videos; each video's row controls just that one. Cancelling a running download deletes its partial files; removing a finished one keeps its files. A paused download resumes from its partial file. The list is kept when you close the app; downloads that were running come back paused. **Clear finished** takes completed and failed downloads off the list (their files stay).

Files are saved as `<folder>/<title>.mp4` (or `.mp3`); playlists as `<folder>/Playlist - <name>/001 - <title>.mp4`.

## Commands

On Linux and macOS, `make` wraps the common tasks (`make help` lists them). The right-hand column works everywhere; on Windows write `py` for `python3` and `.venv\Scripts\mediahaul` for `.venv/bin/mediahaul`.

| Task | Linux / macOS | Any system |
|------|---------------|------------|
| Install, or repair an install | `make install` | `python3 scripts/install.py` |
| Start the app | `make run` | `.venv/bin/mediahaul` (or the menu shortcut) |
| Check what's installed and what's missing | `make check` | `.venv/bin/mediahaul --check` |
| Update yt-dlp and other packages | `make update` | `python3 scripts/install.py --upgrade` |
| Add the menu shortcut | `make shortcut` | `.venv/bin/mediahaul --install-shortcut` |
| Remove the menu shortcut | `make uninstall-shortcut` | `.venv/bin/mediahaul --uninstall-shortcut` |
| Uninstall (keeps settings and downloads) | `make uninstall` | `python3 scripts/install.py --uninstall` |
| Show the version | | `.venv/bin/mediahaul --version` |
| Build the .deb installer (Linux) | `make package` | `.venv/bin/python scripts/build_package.py` |

Installer options: `--upgrade` (update packages), `--no-shortcut`, `--dev` (development tools), `--uninstall`.

## Where things are kept

| | Windows | macOS | Linux |
|-|---------|-------|-------|
| Settings | `%APPDATA%\MediaHaul\settings.json` | `~/Library/Application Support/MediaHaul/settings.json` | `~/.config/mediahaul/settings.json` |
| Downloads list | `%LOCALAPPDATA%\MediaHaul\downloads.json` | `~/Library/Application Support/MediaHaul/downloads.json` | `~/.local/share/mediahaul/downloads.json` |
| Shortcut | Start menu → MediaHaul | `~/Applications/MediaHaul.app` | `~/.local/share/applications/mediahaul.desktop` |
| Downloads (default) | `Downloads` | `Downloads` | your Downloads folder |

## Troubleshooting

Start with `mediahaul --check` (or `make check`): it lists what's missing and how to install it.

- **"If the site needs an account…" / "login required":** sign in to the site in a browser, then pick that browser under **Sign in with** (below the Download button). MediaHaul reads that browser's cookies on this computer and sends them only to the site you download from.
- **"Couldn't read the sign-in from your browser":** close the browser and try again (Chrome and Edge on Windows lock their cookies while open), or sign in with Firefox instead. On Linux, Chrome-family browsers need your keyring unlocked.
- **"copy-protected (DRM)":** the site encrypts this video (some Vimeo videos and paid streaming services); no downloader can save it.
- **Downloads fail or a link can't be read:** sites change often. Update yt-dlp with `make update` (or `python3 scripts/install.py --upgrade`).
- **Only low quality, or audio saved as M4A:** FFmpeg is missing. Install it (see Install from source) and restart MediaHaul.
- **`No module named 'tkinter'`:** install Tkinter: `python3-tk` (Debian/Ubuntu), `python3-tkinter` (Fedora), `tk` (Arch), `python-tk` (Homebrew). On Windows, rerun the python.org installer with "tcl/tk and IDLE" ticked.
- **"needs Python 3.11 or newer":** your system Python is older (e.g. Ubuntu 22.04 has 3.10). Install a newer one (`sudo apt install python3.11 python3.11-venv python3.11-tk`) and run the installer with it: `python3.11 scripts/install.py`.
- **The menu shortcut stopped working after moving the folder:** run the installer again; shortcuts point at this folder's `.venv`.
- **Windows: `ffmpeg` still not found after installing it:** open a new terminal or sign out and back in, so the updated PATH is picked up.

## Development

```bash
make dev      # install with development tools (python3 scripts/install.py --dev --no-shortcut)
make test     # run the tests (.venv/bin/python -m unittest discover -s tests -v)
make lint     # check style (.venv/bin/ruff check src tests scripts)
make format   # fix style
make clean    # remove .venv and build files
```

The UI test builds the real window and is skipped on machines without a display. CI (`.github/workflows/ci.yml`) runs the tests, lint and a shortcut install/uninstall on Windows, macOS and Linux with Python 3.11 and 3.13.

### Project layout

```
src/mediahaul/
  __init__.py, __main__.py   Version, app name; `python -m mediahaul`
  cli.py                     Command line: starts the app, --check, --install-shortcut, --uninstall-shortcut
  settings.py                Saved choices (JSON in the platform's config folder)
  history.py                 The downloads list, kept between runs (JSON in the platform's data folder)
  icon.py                    App icon, drawn in code; written as .png/.ico/.icns for shortcuts
  core/                      Download logic on yt-dlp; no UI code
    options.py               User choices → yt-dlp options (formats, output names)
    media.py                 Looking up a link (title, qualities, the playlist's videos)
    download.py              One video (or listing a playlist's videos); pause, and cancel with clean-up
    progress.py              One steady progress figure per video across its streams
    queue.py                 Runs several downloads at once; playlists as groups of videos; pause, resume, retry, cancel
    formatting.py            Sizes, durations, readable error messages
    ytdlp.py                 Options and logging shared by the above
  system/                    Operating-system integration
    paths.py                 Config, data and Downloads folders per platform
    dependencies.py          Checks for Tkinter, FFmpeg, Deno, with install commands per platform
    launch.py                Opening folders, starting new windows, the desktop's folder chooser on Linux
    shortcuts.py             Start menu (.lnk), Applications (.app), applications menu (.desktop)
  ui/                        The window (CustomTkinter)
    app.py                   Controller: settings, link preview, download queue, worker events
    theme.py                 Colours (light/dark) and fonts
    widgets.py               Styled cards, buttons, fields, chips; text elision
    icons.py                 Line icons drawn in code, in light and dark variants
    thumbnails.py            Fetching and rounding thumbnails
    components/              Header, composer (link bar, preview, choices), playlist picker, downloads panel and rows
scripts/install.py           Standard-library installer for every platform
tests/                       Unit tests per module, plus a UI smoke test
```

Downloads run on worker threads, one per video downloading, that never touch widgets: they post events to a queue that the UI thread drains every 100 ms.

## Responsible use

Only download content you have the right to download, and respect the terms of the sites you use.

## License

MIT. See [LICENSE](LICENSE).
