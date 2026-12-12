import unittest

from mediahaul.core.formatting import error_message, format_duration, human_size


class FormattingTest(unittest.TestCase):
    def test_human_size(self):
        self.assertEqual(human_size(512), "512 B")
        self.assertEqual(human_size(1536), "1.5 KB")
        self.assertEqual(human_size(3 * 1024 ** 3), "3.0 GB")

    def test_format_duration(self):
        self.assertEqual(format_duration(None), "")
        self.assertEqual(format_duration(0), "0:00")
        self.assertEqual(format_duration(225), "3:45")
        self.assertEqual(format_duration(3725.9), "1:02:05")

    def test_error_message_drops_prefix_and_cli_hints(self):
        self.assertEqual(error_message("ERROR: [youtube] x: Video unavailable"), "Video unavailable")
        self.assertEqual(error_message("[generic] Unable to download webpage: HTTP Error 404"),
                         "[generic] Unable to download webpage: HTTP Error 404")
        self.assertEqual(error_message("ERROR: a: HTTP Error 400 (caused by <HTTPError 400>)"), "a: HTTP Error 400")
        self.assertEqual(error_message("x: Requested format is not available. Use --list-formats for a list"),
                         "x: Requested format is not available.")

    def test_cookie_advice_becomes_sign_in_advice(self):
        text = error_message(
            "ERROR: [Reddit] 6rrwyj: Account authentication is required. Use --cookies-from-browser or --cookies "
            "for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ  for how to manually pass cookies")
        self.assertTrue(text.startswith("Account authentication is required. If the site needs"))
        self.assertIn("Sign in with", text)
        self.assertNotIn("--", text)
        facebook = error_message("[facebook] 1: No video found. Check if this post is accessible in your browser "
                                 "without being logged-in. If it is not, then use --cookies-from-browser or --cookies "
                                 "for the authentication. See  https://x  for how to manually pass cookies")
        self.assertTrue(facebook.startswith("No video found. Check if this post is accessible in your "
                                            "browser without being logged-in. If the site needs an account"))

    def test_unhelpful_errors_get_plain_messages(self):
        self.assertIn("copy-protected", error_message(
            "ERROR: This format is DRM protected; Try selecting another format with --format"))
        self.assertIn("no sound", error_message(
            "Postprocessing: WARNING: unable to obtain file audio codec with ffprobe"))
        self.assertIn("Close the browser", error_message("failed to load cookies"))
        self.assertIn("aren't a bot", error_message(
            "ERROR: [youtube] 6tVcbbMcVuw: Sign in to confirm you\u2019re not a bot. Use --cookies-from-browser"))
