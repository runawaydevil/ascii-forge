"""
ASCIIForge - image to text-art renderer
Version 0.0.1
Pablo Murad - 2026
pablomurad@pm.me
"""

__version__ = "0.0.1"
__author__ = "Pablo Murad"
__email__ = "pablomurad@pm.me"
__year__ = "2026"

CREDIT = f"ASCIIForge {__version__} - {__author__} {__year__} <{__email__}>"

from .render import Canvas, Cell, RenderOptions, render, render_bytes
from .charsets import RAMPS, resolve_ramp
from .emitters import to_html, to_svg, to_ansi, to_text, EMITTERS

__all__ = [
    "Canvas",
    "Cell",
    "RenderOptions",
    "render",
    "render_bytes",
    "RAMPS",
    "resolve_ramp",
    "to_html",
    "to_svg",
    "to_ansi",
    "to_text",
    "EMITTERS",
    "CREDIT",
    "__version__",
]
