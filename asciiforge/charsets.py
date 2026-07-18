"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

from __future__ import annotations

RAMPS: dict[str, str] = {
    "classic": " .:-=+*#%@",
    "standard": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    "compact": " .:oO@",
    "soft": " .,:;ox%#@",
    "blocks": " ░▒▓█",
    "bars": " ▁▂▃▄▅▆▇█",
    "dots": " ·∘○◉●",
    "binary": "01",
    "hex": "0123456789ABCDEF",
    "solid": "█",
    "space": " ",
}

DEFAULT_RAMP = "classic"


def resolve_ramp(value: str | None, fallback: str = DEFAULT_RAMP) -> str:
    if value is None:
        return RAMPS[fallback]
    key = value.strip()
    if not key:
        return RAMPS[fallback]
    lowered = key.lower()
    if lowered in RAMPS:
        return RAMPS[lowered]
    return key


def ramp_names() -> list[str]:
    return sorted(RAMPS)
