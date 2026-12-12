import os
import unittest

import yt_dlp

from mediahaul.core.media import playlist_entries
from mediahaul.core.options import AUDIO, BEST, VIDEO, build_options, playlist_items_spec


class BuildOptionsTest(unittest.TestCase):
    def test_best_video_merges_to_mp4(self):
        opts = build_options("/dl", VIDEO)
        self.assertEqual(opts["format"], "bv*+ba/b")
        self.assertEqual(opts["format_sort"], ["res", "ext:mp4:m4a"])
        self.assertEqual(opts["merge_output_format"], "mp4")
        self.assertEqual(opts["paths"], {"home": "/dl"})
        self.assertFalse(opts["noplaylist"])

    def test_video_resolution_caps_height(self):
        self.assertEqual(build_options("/dl", VIDEO, "720p")["format_sort"][0], "res:720")

    def test_video_without_ffmpeg_uses_single_file(self):
        opts = build_options("/dl", VIDEO, "1080p", ffmpeg=False)
        self.assertEqual(opts["format"], "b")
        self.assertNotIn("merge_output_format", opts)

    def test_audio_converts_to_mp3_at_bitrate(self):
        pp = build_options("/dl", AUDIO, "192 kbps")["postprocessors"][0]
        self.assertEqual((pp["key"], pp["preferredcodec"], pp["preferredquality"]),
                         ("FFmpegExtractAudio", "mp3", "192"))
        self.assertEqual(build_options("/dl", AUDIO, BEST)["postprocessors"][0]["preferredquality"], "0")

    def test_audio_without_ffmpeg_keeps_original_file(self):
        opts = build_options("/dl", AUDIO, ffmpeg=False)
        self.assertNotIn("postprocessors", opts)
        self.assertTrue(opts["format"].startswith("ba[ext=m4a]"))

    def test_single_video_option(self):
        self.assertTrue(build_options("/dl", VIDEO, whole_playlist=False)["noplaylist"])

    def test_sign_in_with_browser(self):
        self.assertEqual(build_options("/dl", VIDEO, browser="firefox")["cookiesfrombrowser"], ("firefox",))
        self.assertNotIn("cookiesfrombrowser", build_options("/dl", VIDEO))
        self.assertNotIn("cookiesfrombrowser", build_options("/dl", VIDEO, browser="netscape"))  # unknown name

    def test_browsers_are_ones_yt_dlp_reads(self):
        from yt_dlp.cookies import SUPPORTED_BROWSERS

        from mediahaul.core import BROWSERS
        self.assertTrue(BROWSERS and set(BROWSERS) <= SUPPORTED_BROWSERS)

    def test_whole_playlist_has_no_item_limit(self):
        self.assertNotIn("playlist_items", build_options("/dl", VIDEO))

    def test_chosen_playlist_videos(self):
        self.assertEqual(build_options("/dl", VIDEO, playlist_items=[7, 1, 2, 3])["playlist_items"], "1-3,7")


class PlaylistTest(unittest.TestCase):
    def test_items_spec_joins_runs(self):
        self.assertEqual(playlist_items_spec([5]), "5")
        self.assertEqual(playlist_items_spec([3, 1, 2, 2, 9, 10, 12]), "1-3,9-10,12")

    def test_items_spec_is_understood_by_yt_dlp(self):
        from yt_dlp.utils import PlaylistEntries
        self.assertEqual(list(PlaylistEntries.parse_playlist_items("1-3,9-10,12")), [
            slice(1, 3, None), slice(9, 10, None), 12])

    def test_entries_keep_positions_of_unavailable_videos(self):
        entries = playlist_entries([{"title": "A", "duration": 60}, None, {"id": "c1"}, {}])
        self.assertEqual([(e.index, e.title) for e in entries], [(1, "A"), (3, "c1")])
        self.assertEqual(entries[0].duration, 60)


class OutputTemplateTest(unittest.TestCase):
    folder = os.path.abspath("dl")

    def filename(self, **info):
        with yt_dlp.YoutubeDL(build_options(self.folder, VIDEO)) as ydl:
            return os.path.normpath(ydl.prepare_filename({"id": "x", "ext": "mp4", **info}))

    def test_single_video_goes_in_folder(self):
        self.assertEqual(self.filename(title="Clip"), os.path.join(self.folder, "Clip.mp4"))

    def test_playlist_gets_numbered_subfolder(self):
        self.assertEqual(self.filename(title="Clip", playlist_title="Mix", playlist_index=7),
                         os.path.join(self.folder, "Playlist - Mix", "007 - Clip.mp4"))

    def test_playlist_title_cannot_escape_folder(self):
        path = self.filename(title="a", playlist_title="..", playlist_index=1)
        self.assertTrue(path.startswith(self.folder + os.sep))
