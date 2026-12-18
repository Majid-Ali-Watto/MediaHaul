# MediaHaul

Desktop downloader (CustomTkinter + yt-dlp) for videos, playlists and audio. Python ≥ 3.11, src layout, package `mediahaul`. Windows, macOS and Linux.

## Commands

- `make dev`: create `.venv` with the dev tools (run once)
- `make run`: start the app (`.venv/bin/mediahaul`)
- `make lint`: ruff (line length 120)
- `make test`: unittest
- `make check`: `mediahaul --check`, which checks dependencies and ffmpeg
- `make update`: upgrade yt-dlp and the other dependencies
- `make package`: build the .deb into `dist/` with PyInstaller (`scripts/build_package.py`). Tags `v*` run `.github/workflows/release.yml`, which builds the .deb (Ubuntu 22.04, for an old glibc) and the Windows setup .exe (Inno Setup, `packaging/windows/`, ships FFmpeg) and publishes a release

Quick checks, ruff plus `python -m compileall -q src`, are cheap. The UI tests in `tests/test_ui.py` need a display and can be slow on a loaded desktop. Run them only when asked; CI runs everything on all three OSes.

## Layout

- `core/` holds no UI code and is testable on its own:
  - `media.py`: link lookups. `fetch_info` only lists a playlist (flat); `fetch_heights` reads qualities from its first video afterwards. `playlist_videos` and `choose_videos` give the `(entry, extra)` pairs that downloads take.
  - `download.py`: `DownloadJob` downloads one video. Given a playlist link, it only lists it and reports `"expand"`.
  - `queue.py`: `DownloadQueue`. A playlist is a group item, and each video is a child item with its own state; children count towards the "At once" limit. It also does `snapshot`/`restore` for history.
  - `progress.py`: one steady figure per video across its streams; never goes backwards.
  - `options.py`: user choices become yt-dlp options.
  - `formatting.py`: sizes and durations; `error_message` turns yt-dlp errors into plain text.
- `ui/app.py`: `MediaHaulApp`, the controller.
- `ui/components/`: the window's sections. They hold no app state.
- `ui/check_list.py`: the canvas-drawn list used by the playlist picker.
- `settings.py`: `settings.json` in the config folder.
- `history.py`: `downloads.json` in the data folder.
- `system/`: platform paths, launching, shortcuts, the native folder chooser.

## Rules that bite

- **Threads:** workers never touch widgets. They put events on `app.events`, and the Tk thread drains it every 100 ms, calling `_on_<kind>`. Queue methods run on the UI thread only.
- **Downloads always follow a preview.** `download()` waits for the lookup (`download_when_ready`), so a playlist is listed once: its videos go straight to `queue.add(url, options, videos)`.
- **Pause and cancel** raise `Paused` (a `DownloadCancelled`) from the progress hook. Re-raise it before any `except YoutubeDLError`, or a pause shows up as a failure. Cancel deletes the job's partial files; pause keeps them for resuming.
- **HTTP 416 on resume** (an unresumable partial file) restarts that video with `continuedl=False`.
- **Progress reports** are throttled (`REPORT_INTERVAL`). Never send a UI event per yt-dlp hook call.
- **CustomTkinter subclasses:** don't reuse its internal names. `CTkFrame` owns `_draw` and `_canvas`, among others; grep `site-packages/customtkinter` before naming a private member.
- **Long lists:** don't create one CTk widget per row, which costs tens of ms each. Draw on a canvas (`CheckList`), or build rows in steps scheduled with `after_idle(lambda: after(1, step))` so Tk gets to redraw in between.
- **Empty `CTkFrame`** falls back to 200 px height: `grid_remove()` it when it has nothing to show.
- **Dialogs:** use `ui/components/dialog.py` (`ask`, `choose`, `show_error`), not `tkinter.messagebox`.
- **History:** `QueueItem.details` holds the row's display state (`DownloadRow.snapshot`/`restore`). Unfinished items are restored as paused; restoring never starts anything.
- **Installed app (PyInstaller bundle):** `sys.frozen` is set; `cli._prepare_bundle` puts the bundle folder on PATH (bundled deno and Windows ffmpeg) and gives a windowed bundle's missing stdout/stderr a sink. Modules imported only at run time need `--hidden-import` in `build_package.py`; after packaging changes, start the built window, as `--check` doesn't load the UI.
- **UI tests:** `WindowTest` patches the settings and history paths and replaces `check_link` with a fake lookup. Tests never touch the network.

## Screenshots

`docs/screenshots/` holds the README's images, made with sample data by `scripts/screenshots.py` (see its docstring; Linux only, it shows the window briefly). Regenerate them after visible UI changes. No Docker is needed.

## Style

Short docstrings that say why, plain wording in user-facing text, no speculative options. Keep `README.md` in step with user-visible changes.
