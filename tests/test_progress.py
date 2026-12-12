import unittest

from mediahaul.core.progress import ProgressTracker

VIDEO = {"format_id": "137", "filesize": 800}
AUDIO = {"format_id": "140", "filesize": 200}


def status(fmt, done, total=None, estimate=None, state="downloading", **extra):
    return {"status": state, "downloaded_bytes": done, "total_bytes": total, "total_bytes_estimate": estimate,
            "info_dict": {"title": "Clip", **fmt}, **extra}


class ProgressTrackerTest(unittest.TestCase):
    def setUp(self):
        self.tracker = ProgressTracker()
        self.tracker.start_video({"requested_formats": [VIDEO, AUDIO]})

    def test_merged_streams_make_one_figure(self):
        self.assertEqual(self.tracker.update(status(VIDEO, 400, 800)).percent, 40)
        self.assertEqual(self.tracker.update(status(VIDEO, 800, 800, state="finished")).percent, 80)
        self.assertEqual(self.tracker.update(status(AUDIO, 100, 200)).percent, 90)  # doesn't restart at 0
        self.assertEqual(self.tracker.update(status(AUDIO, 200, 200, state="finished")).percent, 100)

    def test_never_goes_backwards_when_estimates_shrink(self):
        frag = {"fragment_count": 10}
        first = self.tracker.update(status(VIDEO, 200, estimate=800, fragment_index=3)).percent
        later = self.tracker.update(status(VIDEO, 210, estimate=1400, fragment_index=3)).percent
        self.assertGreaterEqual(later, first)
        for index, estimate in [(4, 600), (4, 1300), (5, 700)]:
            percent = self.tracker.update(status(VIDEO, 300, estimate=estimate, fragment_index=index, **frag)).percent
            self.assertGreaterEqual(percent, later)
            later = percent

    def test_fragment_estimate_is_kept_within_its_fragment(self):
        percent = self.tracker.update(status(VIDEO, 790, estimate=800, fragment_index=2, fragment_count=10)).percent
        self.assertAlmostEqual(percent, 16)  # fragment 2 of 10 is at most 20% of the 800-byte stream

    def test_text_shows_overall_size_and_time_left(self):
        p = self.tracker.update(status(VIDEO, 400, 800, speed=100, eta=4))
        self.assertEqual(p.text, "100 B/s · 0:06 left · 400 B of 1000 B")

    def test_unknown_sizes_count_streams_equally(self):
        tracker = ProgressTracker()
        tracker.start_video({"requested_formats": [{"format_id": "a"}, {"format_id": "b"}]})
        tracker.update(status({"format_id": "a"}, 10, state="finished"))
        self.assertEqual(tracker.update(status({"format_id": "b"}, 5, 10)).percent, 75)

    def test_unplanned_stream_is_tracked_alone(self):
        p = ProgressTracker().update(status({"format_id": "x"}, 50, 100))
        self.assertEqual(p.percent, 50)

    def test_nothing_known_means_no_percent(self):
        self.assertIsNone(ProgressTracker().update(status({"format_id": "x"}, 50)).percent)

    def test_new_video_starts_over(self):
        self.tracker.update(status(VIDEO, 800, 800))
        self.tracker.start_video({"requested_formats": [VIDEO, AUDIO]})
        self.assertEqual(self.tracker.update(status(VIDEO, 80, 800)).percent, 8)


if __name__ == "__main__":
    unittest.main()
