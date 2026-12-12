import json
import tempfile
import unittest
from pathlib import Path

from mediahaul import settings


class SettingsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sub" / "settings.json"

    def test_missing_file_gives_defaults(self):
        self.assertEqual(settings.load(self.path), settings.defaults())

    def test_round_trip(self):
        saved = {**settings.defaults(), "folder": "/music", "mode": "audio", "whole_playlist": False}
        settings.save(saved, self.path)
        self.assertEqual(settings.load(self.path), saved)

    def test_corrupt_file_gives_defaults(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json")
        self.assertEqual(settings.load(self.path), settings.defaults())

    def test_wrong_types_are_ignored(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"folder": 5, "mode": "audio", "unknown": 1}))
        loaded = settings.load(self.path)
        self.assertEqual(loaded["folder"], settings.defaults()["folder"])
        self.assertEqual(loaded["mode"], "audio")
        self.assertNotIn("unknown", loaded)

    def test_default_path_is_in_config_folder(self):
        self.assertEqual(settings.default_path().name, "settings.json")


class HistoryTest(unittest.TestCase):
    def test_round_trip_and_bad_files(self):
        from mediahaul import history
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "downloads.json"
            self.assertEqual(history.load(path), [])
            history.save([{"url": "u", "options": {"x": object()}}], path)
            self.assertEqual(history.load(path), [{"url": "u", "options": {"x": None}}])
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(history.load(path), [])


