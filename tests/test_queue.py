import json
import os
import tempfile
import unittest
from unittest import mock

from mediahaul.core.download import DownloadJob, Paused
from mediahaul.core.media import choose_videos, playlist_videos
from mediahaul.core.queue import DownloadQueue


def videos(*numbers):
    return [({"url": f"https://example.com/v{n}", "title": f"Video {n}"}, {"playlist_index": n}) for n in numbers]


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.started = []
        self.queue = DownloadQueue(report=lambda *e: None, start=lambda item: self.started.append(item.id), limit=1)

    def test_runs_one_at_a_time_in_order(self):
        a = self.queue.add("a", {})
        b = self.queue.add("b", {})
        self.assertEqual(self.started, [a.id])
        self.assertEqual((a.state, b.state), ("downloading", "queued"))
        self.queue.finished(a.id, "done")
        self.assertEqual(self.started, [a.id, b.id])
        self.assertEqual((a.state, b.state), ("done", "downloading"))

    def test_runs_several_at_once_in_order(self):
        self.queue.set_limit(2)
        a, b, c = (self.queue.add(url, {}) for url in "abc")
        self.assertEqual(self.started, [a.id, b.id])
        self.assertEqual(c.state, "queued")
        self.queue.handle(b.id, "finished", "done")
        self.assertEqual((self.started, c.state), ([a.id, b.id, c.id], "downloading"))
        self.queue.set_limit(4)
        self.assertEqual(self.queue.add("d", {}).state, "downloading")

    def test_pause_running_waits_for_job_to_stop(self):
        a = self.queue.add("a", {})
        self.queue.pause(a.id)
        self.assertEqual(a.state, "pausing")
        self.queue.finished(a.id, "paused")
        self.assertEqual(a.state, "paused")
        self.assertFalse(self.queue.has_work())

    def test_resume_goes_first_in_line(self):
        a, b, c = (self.queue.add(url, {}) for url in "abc")
        self.queue.pause(c.id)  # waiting: paused without running
        self.assertEqual(c.state, "paused")
        self.queue.resume(c.id)
        self.queue.finished(a.id, "done")
        self.assertEqual(self.started, [a.id, c.id])
        self.assertEqual(b.state, "queued")

    def test_failed_can_be_retried(self):
        a = self.queue.add("a", {})
        self.queue.finished(a.id, "failed")
        self.queue.resume(a.id)
        self.assertEqual((a.state, self.started), ("downloading", [a.id, a.id]))

    def test_cancel_waiting_forgets_it_and_running_stops_first(self):
        a, b = self.queue.add("a", {}), self.queue.add("b", {})
        self.queue.cancel(b.id)
        self.assertNotIn(b.id, self.queue.items)
        self.queue.cancel(a.id)
        self.assertEqual(a.state, "cancelling")
        self.queue.finished(a.id, "cancelled")
        self.assertEqual(self.queue.items, {})

    def test_find_pending_ignores_finished(self):
        a = self.queue.add("a", {})
        self.assertIs(self.queue.find_pending("a"), a)
        self.queue.finished(a.id, "done")
        self.assertIsNone(self.queue.find_pending("a"))

    def test_events_carry_the_item_id(self):
        events = []
        queue = DownloadQueue(report=lambda *e: events.append(e), start=lambda item: None)
        item = queue.add("a", {})
        item.job._report("step", "Merging")
        self.assertEqual(events, [(item.id, "step", "Merging")])


class PlaylistGroupTest(unittest.TestCase):
    def setUp(self):
        self.started = []
        self.queue = DownloadQueue(report=lambda *e: None, start=lambda item: self.started.append(item.id), limit=2)
        self.group = self.queue.add("list", {"playlist_items": "1-3", "noplaylist": False})
        self.later = self.queue.add("later", {})
        self.queue.handle(self.group.id, "expand", videos(1, 2, 3))
        self.queue.handle(self.group.id, "finished", "expanded")
        self.v1, self.v2, self.v3 = (self.queue.items[c] for c in self.group.children)

    def test_videos_become_items_that_run_in_order_before_later_links(self):
        self.assertEqual([self.v1.state, self.v2.state, self.v3.state], ["downloading", "queued", "queued"])
        self.assertEqual(self.later.state, "downloading")  # it had started while the playlist was listed
        self.assertEqual((self.v1.url, self.v1.position, self.v1.title), ("https://example.com/v1", 1, "Video 1"))
        self.assertTrue(self.v1.options["noplaylist"])
        self.assertNotIn("playlist_items", self.v1.options)
        self.assertEqual(self.group.state, "downloading")

    def test_each_video_can_be_paused_cancelled_and_retried(self):
        self.queue.pause(self.v1.id)
        self.queue.finished(self.v1.id, "paused")
        self.queue.cancel(self.v3.id)
        self.assertNotIn(self.v3.id, self.queue.items)
        self.assertEqual(self.v2.state, "downloading")
        self.queue.finished(self.v2.id, "failed")
        self.queue.resume(self.v2.id)
        self.assertEqual(self.v2.state, "downloading")
        self.queue.finished(self.v2.id, "done")
        self.assertEqual(self.group.state, "paused")  # v1 still paused

    def test_group_pause_resume_and_finish(self):
        self.queue.pause(self.group.id)
        self.assertEqual((self.v1.state, self.v2.state, self.v3.state), ("pausing", "paused", "paused"))
        self.queue.finished(self.v1.id, "paused")
        self.assertEqual(self.group.state, "paused")
        self.queue.finished(self.later.id, "done")
        self.queue.resume(self.group.id)
        self.assertEqual([self.v1.state, self.v2.state], ["downloading", "downloading"])  # in playlist order
        for video in (self.v1, self.v2):
            self.queue.finished(video.id, "done")
        self.assertEqual(self.group.state, "downloading")
        self.queue.finished(self.v3.id, "failed")
        self.assertEqual(self.group.state, "errors")

    def test_cancelling_the_group_forgets_it_once_its_videos_stop(self):
        self.queue.cancel(self.group.id)
        self.assertEqual(self.v1.state, "cancelling")
        self.assertIn(self.group.id, self.queue.items)
        self.queue.finished(self.v1.id, "cancelled")
        self.assertNotIn(self.group.id, self.queue.items)
        self.assertEqual(set(self.queue.items), {self.later.id})

    def test_pausing_while_listing_pauses_the_videos(self):
        self.queue.set_limit(5)  # room for the new link after the playlist's videos
        group = self.queue.add("other", {})
        self.assertEqual(group.state, "downloading")
        self.queue.pause(group.id)
        self.queue.handle(group.id, "expand", videos(1, 2))
        self.queue.handle(group.id, "finished", "expanded")
        self.assertEqual({self.queue.items[c].state for c in group.children}, {"paused"})
        self.assertEqual(group.state, "paused")


class RestoreTest(unittest.TestCase):
    def setUp(self):
        self.queue = DownloadQueue(lambda *e: None, start=lambda item: None, limit=1)

    def restored(self, item_id):
        record = json.loads(json.dumps(self.queue.snapshot(item_id)))  # as saved to disk
        queue = DownloadQueue(lambda *e: None, start=lambda item: None)
        return queue, queue.restore(record)

    def test_unfinished_downloads_come_back_paused(self):
        running = self.queue.add("https://example.com/a", {"paths": {"home": "/dl"}})
        waiting = self.queue.add("https://example.com/b", {})
        running.details = {"title": "A"}
        for item in (running, waiting):
            queue, restored = self.restored(item.id)
            self.assertEqual(restored.state, "paused")
            self.assertFalse(queue.has_work())  # nothing starts until resumed
        _, restored = self.restored(running.id)
        self.assertEqual((restored.url, restored.options, restored.details),
                         ("https://example.com/a", {"paths": {"home": "/dl"}}, {"title": "A"}))

    def test_playlist_keeps_its_videos_and_their_states(self):
        group = self.queue.add("https://example.com/list", {})
        self.queue.handle(group.id, "expand", [({"url": "u1", "title": "One"}, {"playlist_index": 1}),
                                               ({"url": "u2"}, {"playlist_index": 2})])
        self.queue.finished(group.id, "expanded")
        first, second = group.children
        self.queue.finished(first, "done")
        queue, restored = self.restored(group.id)
        states = [(queue.items[c].title, queue.items[c].position, queue.items[c].state) for c in restored.children]
        self.assertEqual(states, [("One", 1, "done"), ("u2", 2, "paused")])
        self.assertEqual(restored.state, "paused")
        queue.resume(restored.id)
        self.assertTrue(queue.has_work())

    def test_cancelling_and_unreadable_records_are_dropped(self):
        item = self.queue.add("https://example.com/a", {})
        self.queue.cancel(item.id)
        self.assertIsNone(self.queue.snapshot(item.id))
        self.assertIsNone(self.queue.restore({"url": "x"}))
        self.assertIsNone(self.queue.restore({"url": "x", "options": {}, "state": "exploded"}))

    def test_clear_finished_keeps_unfinished(self):
        done = self.queue.add("https://example.com/a", {})
        waiting = self.queue.add("https://example.com/b", {})
        self.queue.finished(done.id, "done")
        self.queue.clear_finished()
        self.assertEqual(list(self.queue.items), [waiting.id])


class DownloadJobTest(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.job = DownloadJob("https://example.com", {}, lambda *e: self.events.append(e))

    def test_pause_stops_at_next_progress_update(self):
        self.job.pause()
        with self.assertRaises(Paused):
            self.job._on_progress({"status": "downloading"})

    def test_saved_reports_whether_anything_was_downloaded(self):
        self.job._on_saved("/dl/existing.mp4")
        self.job._on_progress({"status": "downloading", "downloaded_bytes": 1, "info_dict": {"format_id": "1"}})
        self.job._on_saved("/dl/new.mp4")
        saved = [e for e in self.events if e[0] == "saved"]
        self.assertEqual(saved, [("saved", "/dl/existing.mp4", False), ("saved", "/dl/new.mp4", True)])

    def test_postprocessing_steps_are_reported(self):
        self.job._on_step({"status": "started", "postprocessor": "Merger"})
        self.job._on_step({"status": "started", "postprocessor": "MoveFilesAfterDownload"})
        self.assertEqual(self.events, [("step", "Merging video and audio…")])

    def test_cancel_deletes_partial_files_only(self):
        with tempfile.TemporaryDirectory() as folder:
            def path(name):
                return os.path.join(folder, name)

            for name in ("A [1].f398.mp4.part", "A [1].f398.mp4.ytdl", "A [1].f398.mp4.part-Frag3", "B.mp4"):
                open(path(name), "w").close()
            self.job._on_progress({"status": "downloading", "downloaded_bytes": 1, "info_dict": {"format_id": "1"},
                                   "tmpfilename": path("A [1].f398.mp4.part"), "filename": path("A [1].f398.mp4")})
            self.job.cancel()
            self.assertEqual(self.job._stopped(), "cancelled")
            self.assertEqual(os.listdir(folder), ["B.mp4"])

    def test_unresumable_partial_file_starts_over_instead_of_failing(self):
        runs = []

        def download(info, resume):
            runs.append(resume)
            if resume:
                self.job._unresumable = True  # as _on_download_error sets it for HTTP 416

        self.job._look_up = lambda: {"id": "v"}
        self.job._download = download
        self.assertEqual(self.job.run(), "done")
        self.assertEqual(runs, [True, False])

    def test_http_416_is_not_reported_as_an_error(self):
        self.job._on_download_error("unable to download video data: HTTP Error 416: Requested range not satisfiable")
        self.assertTrue(self.job._unresumable)
        self.assertEqual(self.events, [])

    def test_pausing_mid_download_is_not_an_error(self):
        with mock.patch("mediahaul.core.download.yt_dlp.YoutubeDL") as youtube_dl:
            youtube_dl.return_value.__enter__.return_value.process_ie_result.side_effect = Paused()
            self.job._look_up = lambda: {"id": "v"}  # paused after the look-up, while downloading
            self.assertEqual(self.job.run(), "paused")
        self.assertEqual(self.events, [])

    def test_saved_video_has_nothing_to_clean_up(self):
        self.job._on_progress({"status": "downloading", "downloaded_bytes": 1, "info_dict": {"format_id": "1"},
                               "tmpfilename": "/dl/A.mp4.part"})
        self.job._on_saved("/dl/A.mp4")
        self.assertEqual(self.job._partial, set())


class PlaylistVideosTest(unittest.TestCase):
    def test_chosen_videos_are_numbered_again(self):
        listed = playlist_videos({"title": "Mix", "entries": [{"url": f"u{n}"} for n in range(1, 6)]})
        chosen = choose_videos(listed, {2, 5})
        self.assertEqual([(e["url"], x["playlist_index"], x["playlist_autonumber"], x["n_entries"]) for e, x in chosen],
                         [("u2", 2, 1, 2), ("u5", 5, 2, 2)])

    def test_listed_playlist_is_queued_without_listing_it_again(self):
        started = []
        queue = DownloadQueue(lambda *e: None, start=started.append, limit=2)
        single = queue.add("https://example.com/a", {})
        group = queue.add("https://example.com/list", {"playlist_items": "1,3"}, videos(1, 3))
        self.assertEqual([i.id for i in started], [single.id, group.children[0]])  # the playlist itself never runs
        self.assertEqual(group.state, "downloading")
        self.assertNotIn("playlist_items", queue.items[group.children[1]].options)

    def test_videos_keep_playlist_fields_and_original_positions(self):
        info = {"title": "Mix", "id": "PL1", "playlist_count": 9, "requested_entries": [2, 5, 7],
                "entries": [{"url": "u2"}, None, {"url": "u7"}]}
        found = playlist_videos(info)
        self.assertEqual([(e["url"], x["playlist_index"], x["playlist_autonumber"]) for e, x in found],
                         [("u2", 2, 1), ("u7", 7, 3)])
        self.assertEqual((found[0][1]["playlist_title"], found[0][1]["n_entries"]), ("Mix", 3))


if __name__ == "__main__":
    unittest.main()
