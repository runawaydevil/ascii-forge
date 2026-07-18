"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

from __future__ import annotations

import re

from PIL import ImageColor

R_WEIGHT = 0.2126
G_WEIGHT = 0.7152
B_WEIGHT = 0.0722

_HEX3 = re.compile(r"#[0-9a-f]{3}\Z")
_HEX6 = re.compile(r"#[0-9a-f]{6}\Z")


def _srgb_to_linear(value: float) -> float:
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(value: float) -> float:
    if value <= 0.0031308:
        return value * 12.92
    return 1.055 * (value ** (1 / 2.4)) - 0.055


def _build_luts() -> tuple[list[int], list[int], list[float]]:
    to_linear: list[int] = []
    to_srgb: list[int] = []
    lightness: list[float] = []
    for i in range(256):
        unit = i / 255.0
        to_linear.append(round(_srgb_to_linear(unit) * 255.0))
        to_srgb.append(round(_linear_to_srgb(unit) * 255.0))
        if unit > 0.008856451679035631:
            f = unit ** (1 / 3)
        else:
            f = 7.787037037037035 * unit + 16 / 116
        lightness.append((116 * f - 16) / 100.0)
    return to_linear, to_srgb, lightness


_TO_LINEAR, _TO_SRGB, LIGHTNESS = _build_luts()

SRGB_TO_LINEAR_LUT = _TO_LINEAR * 3
LINEAR_TO_SRGB_LUT = _TO_SRGB * 3


def lightness_of(r: int, g: int, b: int) -> float:
    y = R_WEIGHT * r + G_WEIGHT * g + B_WEIGHT * b
    index = int(y)
    if index > 255:
        index = 255
    elif index < 0:
        index = 0
    return LIGHTNESS[index]


def to_hex(rgb: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % rgb


def to_short_hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    if r >> 4 == r & 15 and g >> 4 == g & 15 and b >> 4 == b & 15:
        return "#%x%x%x" % (r >> 4, g >> 4, b >> 4)
    return "#%02x%02x%02x" % rgb


def grayscale_of(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    value = round(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
    if value > 255:
        value = 255
    elif value < 0:
        value = 0
    return (value, value, value)


def parse_color(value: str, fallback: tuple[int, int, int] = (0, 0, 0)) -> tuple[int, int, int]:
    try:
        parsed = ImageColor.getrgb(value.strip())
    except (ValueError, AttributeError):
        return fallback
    return (parsed[0], parsed[1], parsed[2])


def safe_css_color(value: str | None, fallback: str) -> str:
    if not value:
        return fallback
    candidate = value.strip().lower()
    if _HEX3.match(candidate) or _HEX6.match(candidate):
        return candidate
    if candidate in ImageColor.colormap:
        return candidate
    return fallback
