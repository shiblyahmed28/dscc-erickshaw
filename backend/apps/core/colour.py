"""Colour helpers: WCAG contrast (white text on a zone colour must stay legible, UI_GUIDE §1)."""

import re

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
MIN_TEXT_CONTRAST = 4.5  # WCAG AA for normal text
# Status colours (UI_GUIDE §1): a zone colour must never be mistaken for a status
STATUS_COLOURS = frozenset({"#1A8F5A", "#C98A00", "#D62839"})


def is_valid_hex(value: str) -> bool:
    return bool(HEX_RE.match(value))


def normalise_hex(value: str) -> str:
    return value.strip().upper()


def _channel(c: int) -> float:
    s = c / 255
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def relative_luminance(value: str) -> float:
    r, g, b = (int(value[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(hex1: str, hex2: str) -> float:
    """WCAG contrast ratio between two ``#RRGGBB`` colours (1.0 to 21.0)."""
    a, b = relative_luminance(hex1), relative_luminance(hex2)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)
