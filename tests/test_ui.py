"""Builds the real window when a display is available (skipped on headless machines)."""

import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

from mediahaul import history, settings
from mediahaul.core import AUDIO, MediaInfo, PlaylistEntry, Progress


class WindowTest(unittest.TestCase):
    def setUp(self):
        try:
            import customtkinter as ctk
            self.root = ctk.CTk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        from mediahaul.ui.icons import icon
        self.addCleanup(icon.cache_clear)  # cached images belong to this root
        self.addCleanup(self.root.destroy)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for module, name in ((settings, "settings.json"), (history, "downloads.json")):
            patcher = mock.patch.object(module, "default_path", return_value=Path(folder.name) / name)
            patcher.start()
            self.addCleanup(patcher.stop)

        from mediahaul.ui.app import MediaHaulApp
        self.app = MediaHaulApp(self.root)
        self.app.queue._start = lambda item: None  # no real downloads
        self.app.queue.limit = 1  # one at a time, so later links wait
        self.app.composer._folder = folder.name
        self.app.check_link = self.fake_check_link  # no network
        self.root.update()

    def fake_check_link(self):
        """A lookup that finds a video named after the link, at once."""
        url = self.app.composer.url
        self.app.checked_url = self.app.url_text = url
        self.app._on_preview(self.app.lookup_id, MediaInfo(title=url.rsplit("/", 1)[-1]))

    def start(self, url):
        """Pastes a link and presses Download: it is looked up, then downloaded."""
        self.app.composer.set_url(url)
        self.app.download()
        self.root.update_idletasks()  # the download waits for the lookup

    def show_playlist(self, url="https://example.com/list", count=5, is_mix=False):
        entries = [PlaylistEntry(i, f"Video {i}", 90) for i in range(1, count + 1)]
        videos = [({"url": f"https://example.com/v{i}", "title": f"Video {i}"}, {"playlist_index": i})
                  for i in range(1, count + 1)]
        self.app.composer.set_url(url)
        self.app.check_link = lambda: None
        self.app.checked_url = self.app.url_text = url
        self.app._on_preview(self.app.lookup_id, MediaInfo(title="Mix", playlist_count=count, entries=entries,
                                                           videos=videos, is_mix=is_mix))
        self.root.update()

    def open_picker(self):
        from mediahaul.ui.components import PlaylistPicker
        self.app.choose_videos()
        self.root.update()
        picker, = [w for w in self.root.winfo_children() if isinstance(w, PlaylistPicker)]
        return picker

    def test_chosen_playlist_videos_are_downloaded(self):
        self.show_playlist()
        picker = self.open_picker()
        picker._set_visible(False)
        self.assertEqual(picker._done.cget("state"), "disabled")  # can't choose nothing
        picker._list.set_checked({2, 4, 5}, True)
        picker._confirm()
        self.assertEqual(self.app.composer.preview._choice_text.cget("text"), "3 of 5 videos")
        self.app.download()
        (item,) = [i for i in self.app.queue.items.values() if i.parent is None]
        self.assertEqual(item.options["playlist_items"], "2,4-5")
        self.assertEqual([self.app.queue.items[c].position for c in item.children], [2, 4, 5])
        self.assertIn("Playlist, 3 of 5 videos", self.app.rows[item.id]._summary)

    def test_picker_filter_limits_select_all(self):
        self.show_playlist()
        picker = self.open_picker()
        picker._set_visible(False)
        picker._filter.insert(0, "video 3")
        picker._apply_filter()
        picker._set_visible(True)
        self.assertEqual(picker.selected, {3})

    def test_choosing_every_video_downloads_whole_playlist(self):
        self.show_playlist()
        picker = self.open_picker()
        picker._confirm()
        self.assertIsNone(self.app.chosen)
        self.app.download()
        self.assertNotIn("playlist_items", next(iter(self.app.queue.items.values())).options)

    def test_new_link_forgets_the_choice(self):
        self.show_playlist()
        self.app._on_videos_chosen(self.app.lookup_id, {1})
        self.app.composer.set_url("https://example.com/other")
        self.app.url_text = "https://example.com/other"
        self.app._on_url_edited()
        self.assertIsNone(self.app.chosen)

    def test_sign_in_browser_reaches_options_and_settings(self):
        self.app.composer._browser.set("Firefox")
        self.app.composer._browser_chosen("Firefox")
        self.assertEqual(self.app.settings["browser"], "firefox")
        self.start("https://example.com/a")
        self.assertEqual(next(iter(self.app.queue.items.values())).options["cookiesfrombrowser"], ("firefox",))

    def test_downloads_at_once_setting(self):
        self.app.downloads.limit_switch.set("2")
        self.app._on_limit_change(2)
        for url in ("https://example.com/a", "https://example.com/b"):
            self.start(url)
        self.assertEqual([row.state for row in self.app.rows.values()], ["downloading", "downloading"])
        self.assertEqual(self.app.settings["parallel"], 2)

    def test_switching_to_audio_offers_bitrates(self):
        self.app.composer._mode_selected(self.app.composer._mode_labels[AUDIO])
        self.assertIn(self.app.composer.quality, ["192 kbps", "Best"])

    def test_download_without_link_asks_for_one(self):
        self.app.download()
        self.assertFalse(self.app.rows)

    def test_download_adds_a_row_and_clears_the_link(self):
        self.start("https://example.com/a")
        self.start("https://example.com/b")
        self.assertEqual(len(self.app.rows), 2)
        self.assertEqual(self.app.composer.url, "")
        first, second = self.app.rows.values()
        self.assertEqual((first.state, second.state), ("downloading", "queued"))

    def test_row_follows_progress_and_finish(self):
        self.start("https://example.com/a")
        (item_id, row), = self.app.rows.items()
        self.app._on_item(item_id, "progress", Progress(percent=42, text="1 MB/s", title="A clip"))
        self.assertEqual(row._percent_label.cget("text"), "42%")
        self.app._on_item(item_id, "saved", "/dl/A clip.mp4", True)
        self.app._on_item(item_id, "finished", "done")
        self.assertEqual(row.state, "done")
        self.assertIn("Saved A clip.mp4", row._status_text)

    def test_same_link_is_not_queued_twice(self):
        for _ in range(2):
            self.start("https://example.com/a")
        self.assertEqual(len(self.app.rows), 1)

    def test_playlist_videos_get_their_own_rows_and_controls(self):
        self.app.queue.limit = 2
        self.start("https://example.com/list")  # listed by its download (the fake lookup finds no videos)
        group_id = max(self.app.rows)
        listed = [({"url": f"https://example.com/v{n}", "title": f"Video {n}"}, {"playlist_index": n})
                  for n in (1, 2, 3)]
        self.app._on_item(group_id, "expand", listed)
        self.app._on_item(group_id, "finished", "expanded")
        v1, v2, v3 = self.app.queue.items[group_id].children
        self.assertEqual([self.app.rows[v].state for v in (v1, v2, v3)], ["downloading", "downloading", "queued"])
        self.assertEqual(self.app.rows[v1]._title, "1.  Video 1")

        self.app._on_item(v1, "progress", Progress(percent=60, text="", title="Video 1", speed=2048))
        self.assertIn("0 of 3 done · 2 downloading", self.app.rows[group_id]._status_text)
        self.app.remove(v3)  # waiting: gone at once
        self.assertNotIn(v3, self.app.rows)
        self.app.pause(v2)
        self.assertEqual(self.app.rows[v2].state, "pausing")
        self.app._on_item(v2, "finished", "paused")
        self.app._on_item(v1, "finished", "done")
        self.assertEqual(self.app.rows[group_id].state, "paused")

        self.app.remove(group_id)  # nothing running: the playlist and its rows go
        self.assertEqual(self.app.rows, {})

    def test_download_list_comes_back_after_restart(self):
        self.start("https://example.com/a")
        (item,) = self.app.queue.items.values()
        self.app.rows[item.id].set_progress(Progress(percent=40.0, text="", title=""))
        self.app._save_history()

        from mediahaul.ui.app import MediaHaulApp
        self.app.downloads.destroy()
        again = MediaHaulApp(self.root)
        (restored,) = again.queue.items.values()
        self.assertEqual((restored.url, restored.state), ("https://example.com/a", "paused"))
        self.assertEqual(again.rows[restored.id].percent, 40.0)

    def test_big_playlist_asks_first(self):
        from mediahaul.ui.components import dialog
        self.show_playlist(count=60)
        with mock.patch.object(dialog, "choose", return_value=None) as asked:
            self.app.download()
        self.assertIn("60 videos", asked.call_args.args[2])
        self.assertFalse(self.app.queue.items)  # cancelled
        with mock.patch.object(dialog, "choose", return_value="all"):
            self.app.download()
        (group,) = [i for i in self.app.queue.items.values() if i.parent is None]
        self.assertEqual(len(group.children), 60)
        for _ in range(100):  # the rest of the videos' rows are made a few at a time
            if len(self.app.rows) == 61:
                break
            self.root.after(5)
            self.root.update()
        self.assertEqual(len(self.app.rows), 61)

    def test_mix_starts_with_its_first_videos(self):
        self.show_playlist(count=600, is_mix=True)
        self.assertEqual(self.app.chosen, set(range(1, 26)))
        self.assertEqual(self.app.composer.preview._choice_text.cget("text"), "25 of 600 videos")

    def test_removing_a_waiting_download(self):
        for url in ("https://example.com/a", "https://example.com/b"):
            self.start(url)
        waiting = max(self.app.rows)
        self.app.remove(waiting)
        self.assertNotIn(waiting, self.app.rows)


if __name__ == "__main__":
    unittest.main()
