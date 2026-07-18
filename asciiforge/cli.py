"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import CREDIT, __version__
from .charsets import RAMPS, ramp_names
from .emitters import to_ansi, to_html, to_svg, to_text
from .render import CHAR_MODES, COLOR_MODES, MAX_COLUMNS, RenderError, RenderOptions, render_bytes

FORMAT_CHOICES = ("html", "svg", "ansi", "text")
FORMAT_EXTENSIONS = {"html": ".html", "svg": ".svg", "ansi": ".txt", "text": ".txt"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="asciiforge",
        description="Render images as coloured text art.",
        epilog=CREDIT,
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"ASCIIForge {__version__}")

    sub = parser.add_subparsers(dest="command")

    convert = sub.add_parser("convert", help="convert an image file", epilog=CREDIT)
    convert.add_argument("input", help="image path, or - for stdin")
    convert.add_argument("-o", "--output", help="output path, defaults to stdout")
    convert.add_argument("-f", "--format", choices=FORMAT_CHOICES, default="ansi")
    convert.add_argument("-w", "--columns", type=int, default=120,
                         help=f"width in characters (1-{MAX_COLUMNS})")
    convert.add_argument("-r", "--ramp", default="classic",
                         help=f"preset ({', '.join(ramp_names())}) or a literal character set")
    convert.add_argument("-m", "--char-mode", choices=CHAR_MODES, default="luminance")
    convert.add_argument("-c", "--color-mode", choices=COLOR_MODES, default="truecolor")
    convert.add_argument("--mono-color", default="#e6e6e6")
    convert.add_argument("--background", default="#000000")
    convert.add_argument("--cell-aspect", type=float, default=0.5)
    convert.add_argument("--font-size", type=int, default=10)
    convert.add_argument("--colors", type=int, default=0, help="palette size, 0 keeps every colour")
    convert.add_argument("--contrast", type=float, default=1.0)
    convert.add_argument("--brightness", type=float, default=0.0)
    convert.add_argument("--gamma", type=float, default=1.0)
    convert.add_argument("--saturation", type=float, default=1.0)
    convert.add_argument("--seed", type=int, default=None)
    convert.add_argument("--invert", action="store_true")
    convert.add_argument("--dither", action="store_true")
    convert.add_argument("--autocontrast", action="store_true")

    serve_cmd = sub.add_parser("serve", help="start the local web interface", epilog=CREDIT)
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)

    sub.add_parser("ramps", help="list the built-in character ramps", epilog=CREDIT)

    return parser


def options_from_args(args: argparse.Namespace) -> RenderOptions:
    return RenderOptions(
        columns=args.columns,
        ramp=args.ramp,
        char_mode=args.char_mode,
        color_mode=args.color_mode,
        mono_color=args.mono_color,
        background=args.background,
        cell_aspect=args.cell_aspect,
        invert=args.invert,
        dither=args.dither,
        gamma=args.gamma,
        contrast=args.contrast,
        brightness=args.brightness,
        saturation=args.saturation,
        colors=args.colors,
        autocontrast=args.autocontrast,
        seed=args.seed,
        font_size=args.font_size,
    ).normalized()


def read_input(target: str) -> bytes:
    if target == "-":
        return sys.stdin.buffer.read()
    path = Path(target)
    if not path.is_file():
        raise RenderError(f"No such file: {target}")
    return path.read_bytes()


def emit(canvas, fmt: str, options: RenderOptions, title: str) -> str:
    if fmt == "html":
        return to_html(canvas, font_size=options.font_size, title=title)
    if fmt == "svg":
        return to_svg(canvas, font_size=options.font_size)
    if fmt == "ansi":
        return to_ansi(canvas)
    return to_text(canvas)


def run_convert(args: argparse.Namespace) -> int:
    options = options_from_args(args)
    data = read_input(args.input)
    canvas = render_bytes(data, options)
    title = "stdin" if args.input == "-" else Path(args.input).name
    payload = emit(canvas, args.format, options, f"ASCIIForge - {title}")

    if args.output:
        destination = Path(args.output)
        if destination.is_dir():
            destination = destination / (Path(title).stem + FORMAT_EXTENSIONS[args.format])
        destination.write_text(payload, encoding="utf-8")
        print(
            f"{canvas.columns}x{canvas.rows} cells written to {destination}",
            file=sys.stderr,
        )
    else:
        sys.stdout.write(payload)
    return 0


def _force_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        if (getattr(stream, "encoding", "") or "").lower().replace("-", "") == "utf8":
            continue
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve":
        from .web import serve

        serve(args.host, args.port)
        return 0

    if args.command == "ramps":
        width = max(len(name) for name in RAMPS)
        for name in ramp_names():
            print(f"{name.ljust(width)}  {RAMPS[name]}")
        return 0

    if args.command == "convert":
        try:
            return run_convert(args)
        except RenderError as exc:
            print(f"asciiforge: {exc}", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"asciiforge: {exc}", file=sys.stderr)
            return 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
