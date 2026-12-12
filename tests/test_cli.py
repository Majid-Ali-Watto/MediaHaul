import contextlib
import io
import unittest

from mediahaul import __version__, cli


class CliTest(unittest.TestCase):
    def test_version(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            cli.main(["--version"])
        self.assertIn(__version__, out.getvalue())

    def test_check_reports_each_dependency(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--check"])
        self.assertIn(code, (0, 1))
        for name in ("Python", "Tkinter", "yt-dlp", "FFmpeg", "Settings:"):
            self.assertIn(name, out.getvalue())
