"""Colours and fonts. Colours are (light mode, dark mode) pairs, as CustomTkinter expects."""

from __future__ import annotations

from dataclasses import dataclass
from tkinter import font as tkfont

import customtkinter as ctk

BG = ("#f2f3f5", "#0d0f12")
CARD = ("#ffffff", "#16191e")
CARD_BORDER = ("#e3e6ea", "#242830")
FIELD = ("#f6f7f9", "#0f1216")
FIELD_BORDER = ("#dadde3", "#2a2f37")
DIVIDER = ("#eceef1", "#22262d")
TEXT = ("#0f172a", "#e9ebee")
MUTED = ("#667085", "#98a0ab")
FAINT = ("#98a2b3", "#5d6570")
ACCENT = ("#e5484d", "#e5484d")
ACCENT_HOVER = ("#d03b40", "#ef5f64")
ACCENT_SOFT = ("#fdecec", "#341b1e")
SECONDARY = ("#eff1f4", "#22262d")
SECONDARY_HOVER = ("#e3e6eb", "#2c313a")
SELECTED = ("#ffffff", "#353b45")
SUCCESS = ("#16a34a", "#3fb950")
SUCCESS_SOFT = ("#e8f7ee", "#15291c")
ERROR = ("#d92d3a", "#ff6b78")
WARNING_BG = ("#fff6e0", "#2a2414")
WARNING_TEXT = ("#8a5a00", "#f2c46b")
BADGE_BG = "#111318"
WHITE = "#ffffff"

# First installed family wins: Windows, macOS, then common Linux fonts.
FONT_FAMILIES = ("Inter", "Segoe UI", "SF Pro Text", "SF Pro", "Helvetica Neue", "Ubuntu", "Cantarell",
                 "Noto Sans", "DejaVu Sans")


@dataclass(frozen=True)
class Fonts:
    title: ctk.CTkFont
    heading: ctk.CTkFont
    media: ctk.CTkFont
    body: ctk.CTkFont
    strong: ctk.CTkFont
    button: ctk.CTkFont
    big_button: ctk.CTkFont
    small: ctk.CTkFont
    tiny: ctk.CTkFont
    section: ctk.CTkFont

    @classmethod
    def create(cls, root) -> Fonts:
        """Must be called after the root window exists."""
        available = set(tkfont.families(root))
        family = next((f for f in FONT_FAMILIES if f in available), None)

        def make(size: int, weight: str = "normal") -> ctk.CTkFont:
            if family:
                return ctk.CTkFont(family=family, size=size, weight=weight)
            return ctk.CTkFont(size=size, weight=weight)  # CustomTkinter's platform default

        return cls(title=make(20, "bold"), heading=make(15, "bold"), media=make(16, "bold"), body=make(13),
                   strong=make(13, "bold"), button=make(13, "bold"), big_button=make(14, "bold"),
                   small=make(12), tiny=make(11), section=make(11, "bold"))
