"""Turning sizes, durations and yt-dlp errors into text for people."""

from __future__ import annotations

import re


def human_size(n: float) -> str:
    units = ("B", "KB", "MB", "GB", "TB")
    i = 0
    while n >= 1024 and i < len(units) - 1:
        n /= 1024
        i += 1
    return f"{n:.0f} {units[i]}" if i == 0 else f"{n:.1f} {units[i]}"


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return ""
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


SIGN_IN_HINT = ("If the site needs an account, sign in to it in your browser, "
                "then choose that browser under \u201cSign in with\u201d and try again.")
# yt-dlp errors whose own text is no help in the app, by a phrase they contain.
PLAIN_MESSAGES = {
    "failed to load cookies": ("Couldn't read the sign-in from your browser. Close the browser and try again, "
                               "or choose another browser under \u201cSign in with\u201d."),
    "DRM protected": "This video is copy-protected (DRM), so it can't be downloaded.",
    "unable to obtain file audio codec": "This video has no sound, so there is no audio to save.",
    # YouTube's bot check, after many requests from one place in a short time (several downloads at once).
    "not a bot": ("YouTube wants to check you aren't a bot, which happens after many downloads in a short time. "
                  "Choose a browser you're signed in to YouTube with under “Sign in with”, or download "
                  "fewer at once, wait a few minutes and press Retry."),
}


def error_message(exc: BaseException | str) -> str:
    """yt-dlp error text without its "ERROR:" prefix and command-line hints that mean nothing in the app.
    Its advice to pass cookies becomes advice on signing in through the app."""
    text = re.sub(r"^ERROR:\s*", "", str(exc)).strip()
    text = re.sub(r"^\[[\w:]+\]\s*[\w-]+:\s*", "", text)  # "[youtube] 6tVcbbMcVuw: …"
    for phrase, message in PLAIN_MESSAGES.items():
        if phrase in text:
            return message
    text = re.sub(r"\s*\(caused by .*\)$", "", text)
    text = re.sub(r"\. Use --list-formats .*$", ".", text)
    # From the sentence that mentions --cookies onwards: "Use --cookies-from-browser or --cookies … See <url> …"
    without_cookie_advice = re.sub(r"\s*[^.]*--cookies.*$", "", text, flags=re.S)
    if without_cookie_advice != text:
        return f"{without_cookie_advice} {SIGN_IN_HINT}".strip()
    return text
