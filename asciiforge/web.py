"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

from __future__ import annotations

import time
from html import escape

from . import CREDIT, __author__, __email__, __version__
from .charsets import DEFAULT_RAMP, RAMPS, ramp_names
from .color import safe_css_color
from .emitters import to_ansi, to_html, to_svg, to_text
from .multipart import MultipartError, parse_content_type, parse_multipart
from .render import CHAR_MODES, COLOR_MODES, MAX_COLUMNS, RenderError, RenderOptions, render_bytes

MAX_UPLOAD = 16 * 1024 * 1024

FORMATS = {
    "html": ("text/html; charset=utf-8", to_html),
    "svg": ("image/svg+xml; charset=utf-8", to_svg),
    "text": ("text/plain; charset=utf-8", to_text),
    "ansi": ("text/plain; charset=utf-8", to_ansi),
}

BANNER = r"""    _    ____   ____ ___ ___ _____ ___  ____   ____ _____
   / \  / ___| / ___|_ _|_ _|  ___/ _ \|  _ \ / ___| ____|
  / _ \ \___ \| |    | | | || |_ | | | | |_) | |  _|  _|
 / ___ \ ___) | |___ | | | ||  _|| |_| |  _ <| |_| | |___
/_/   \_\____/ \____|___|___|_|   \___/|_| \_\\____|_____|"""

HEAD_BG = "#000080"
ALT_BG = "#EEEEEE"


def _options_html(values, selected):
    out = []
    for value in values:
        mark = " selected" if value == selected else ""
        out.append(f'<option value="{escape(value, quote=True)}"{mark}>{escape(value)}</option>')
    return "".join(out)


def _section(title):
    return (
        f'<tr><td colspan="2" bgcolor="{HEAD_BG}">'
        f'<font face="Arial,Helvetica" size="2" color="#FFFFFF"><b>&nbsp;{title}</b></font>'
        "</td></tr>"
    )


def _field(label, control, note=""):
    tail = f'<br><font size="1" color="#666666">{note}</font>' if note else ""
    return (
        f'<tr><td width="170" valign="top"><font face="Arial,Helvetica" size="2">{label}</font></td>'
        f'<td><font face="Arial,Helvetica" size="2">{control}{tail}</font></td></tr>'
    )


def _num(name, value, step=None, low=None, high=None):
    extra = ""
    if step is not None:
        extra += f' step="{step}"'
    if low is not None:
        extra += f' min="{low}"'
    if high is not None:
        extra += f' max="{high}"'
    return f'<input type="number" name="{name}" value="{value}" size="8"{extra}>'


def index_page(error: str = "") -> str:
    d = RenderOptions()
    warn = ""
    if error:
        warn = (
            '<table border="2" cellpadding="8" cellspacing="0" width="100%" bgcolor="#FFFFCC">'
            '<tr><td><font face="Arial,Helvetica" size="2" color="#CC0000">'
            f"<b>Sorry!</b> {escape(error)}</font></td></tr></table><br>"
        )

    return f"""<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN">
<!-- {CREDIT} -->
<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<title>ASCIIForge - turn pictures into text</title>
<meta name="author" content="{escape(__author__, quote=True)}">
<meta name="generator" content="{escape(CREDIT, quote=True)}">
</head>

<body bgcolor="#FFFFFF" text="#000000" link="#0000FF" vlink="#800080" alink="#FF0000">

<center>
<table border="0" cellpadding="0" cellspacing="0" width="620">
<tr><td>

<pre><font size="2" color="#000080">{escape(BANNER)}</font></pre>

<font face="Arial,Helvetica" size="2">
Feed it a picture, get back the same picture built out of letters.
Version {__version__}. Written by <a href="mailto:{__email__}">{escape(__author__)}</a>.
</font>

<hr size="1" noshade>

{warn}

<form action="render" method="post" enctype="multipart/form-data">
<table border="0" cellpadding="4" cellspacing="0" width="100%">

{_section("1. THE PICTURE")}
{_field("Image file:", '<input type="file" name="image" size="28" accept="image/*">',
        "JPEG, PNG, GIF, BMP, TIFF, WEBP. 16 MB top.")}
{_field("Give me:", f'<select name="format">{_options_html(list(FORMATS), "html")}</select>',
        "html = colour web page. text = plain letters. ansi = for terminals.")}

<tr><td colspan="2">&nbsp;</td></tr>
{_section("2. SIZE")}
{_field("How wide (in letters):", _num("columns", d.columns, low=1, high=MAX_COLUMNS),
        f"1 to {MAX_COLUMNS}. Around 100 is good for a screen.")}
{_field("Letter shape:", _num("cell_aspect", d.cell_aspect, "0.05", "0.05", "4"),
        "Width divided by height. Leave it at 0.5 unless things look squashed.")}
{_field("Type size:", _num("font_size", d.font_size, low=1, high=96), "Pixels. Only used by html and svg.")}

<tr><td colspan="2">&nbsp;</td></tr>
{_section("3. WHICH LETTERS")}
{_field("Pick a set:", f'<select name="ramp">{_options_html(ramp_names(), d.ramp)}</select>',
        "They run from light to dark.")}
{_field("Or type your own:", '<input type="text" name="custom" size="30" value="">',
        "Lightest first, darkest last. Try:  .oO@")}
{_field("How to choose:", f'<select name="char_mode">{_options_html(list(CHAR_MODES), d.char_mode)}</select>',
        "luminance picks by brightness. sequence and random ignore it and let the colour do the work.")}
{_field("Random seed:", '<input type="text" name="seed" size="10" value="">',
        "Only matters for random. Same seed, same picture, every time.")}

<tr><td colspan="2">&nbsp;</td></tr>
{_section("4. COLOUR")}
{_field("Colour:", f'<select name="color_mode">{_options_html(list(COLOR_MODES), d.color_mode)}</select>')}
{_field("Page background:", f'<input type="text" name="background" size="12" value="{d.background}">',
        "Hex like #000000, or a name like black.")}
{_field("Ink (mono only):", f'<input type="text" name="mono_color" size="12" value="{d.mono_color}">')}
{_field("Cut down to N colours:", _num("colors", d.colors, low=0, high=256),
        "0 keeps every colour. Small numbers make a much smaller file.")}

<tr><td colspan="2">&nbsp;</td></tr>
{_section("5. KNOBS")}
{_field("Contrast:", _num("contrast", d.contrast, "0.05", "0", "5"), "1 is off.")}
{_field("Brightness:", _num("brightness", d.brightness, "0.05", "-1", "1"), "0 is off.")}
{_field("Gamma:", _num("gamma", d.gamma, "0.05", "0.1", "5"), "1 is off.")}
{_field("Saturation:", _num("saturation", d.saturation, "0.05", "0", "3"), "1 is off. 0 kills the colour.")}
{_field("Switches:",
        '<input type="checkbox" name="invert" value="1"> Invert &nbsp;&nbsp;'
        '<input type="checkbox" name="dither" value="1"> Dither &nbsp;&nbsp;'
        '<input type="checkbox" name="autocontrast" value="1"> Auto contrast',
        "Invert if you are putting light text on a dark page. Dither helps when you only have a few letters.")}

</table>

<br>
<center>
<input type="submit" value="  Make it  ">
&nbsp;&nbsp;
<input type="reset" value="  Start over  ">
</center>
</form>

<hr size="1" noshade>

<font face="Arial,Helvetica" size="1">
There is a command line version too, and it does the same job without a browser.<br>
<br>
{escape(CREDIT)}<br>
Mail: <a href="mailto:{__email__}">{__email__}</a>
</font>

<br><br>

</td></tr>
</table>
</center>

</body>
</html>
"""


def _checkbox(fields, name: str) -> bool:
    return fields.get(name, "").strip().lower() in ("1", "on", "true", "yes")


def options_from_fields(fields: dict[str, str]) -> RenderOptions:
    custom = fields.get("custom", "").strip()
    if custom:
        ramp = custom
    else:
        preset = fields.get("ramp", "").strip().lower()
        ramp = preset if preset in RAMPS else DEFAULT_RAMP

    seed_raw = fields.get("seed", "").strip()
    try:
        seed = int(seed_raw) if seed_raw else None
    except ValueError:
        seed = None

    return RenderOptions(
        columns=fields.get("columns", 120),
        ramp=ramp,
        char_mode=fields.get("char_mode", "luminance").strip().lower(),
        color_mode=fields.get("color_mode", "truecolor").strip().lower(),
        mono_color=safe_css_color(fields.get("mono_color"), "#e6e6e6"),
        background=safe_css_color(fields.get("background"), "#000000"),
        cell_aspect=fields.get("cell_aspect", 0.5),
        invert=_checkbox(fields, "invert"),
        dither=_checkbox(fields, "dither"),
        gamma=fields.get("gamma", 1.0),
        contrast=fields.get("contrast", 1.0),
        brightness=fields.get("brightness", 0.0),
        saturation=fields.get("saturation", 1.0),
        colors=fields.get("colors", 0),
        autocontrast=_checkbox(fields, "autocontrast"),
        seed=seed,
        font_size=fields.get("font_size", 10),
    ).normalized()


def _read_body(environ, limit: int = MAX_UPLOAD) -> bytes:
    try:
        declared = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise MultipartError("Invalid Content-Length header.") from None
    if declared <= 0:
        raise MultipartError("No data received.")
    if declared > limit:
        raise MultipartError(f"Upload exceeds the {limit // (1024 * 1024)} MB limit.")

    stream = environ["wsgi.input"]
    chunks = []
    remaining = declared
    while remaining > 0:
        chunk = stream.read(min(65536, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)

    body = b"".join(chunks)
    if len(body) < declared:
        raise MultipartError("Incomplete upload.")
    return body


def handle_render(environ) -> tuple[str, str, bytes]:
    mime, params = parse_content_type(environ.get("CONTENT_TYPE"))
    if mime != "multipart/form-data":
        raise MultipartError("Expected a multipart/form-data submission.")

    body = _read_body(environ)
    fields, files = parse_multipart(body, params.get("boundary", ""))

    upload = files.get("image")
    if not upload or not upload[1]:
        raise MultipartError("No image was uploaded.")

    options = options_from_fields(fields)
    fmt = fields.get("format", "html").strip().lower()
    if fmt not in FORMATS:
        fmt = "html"

    started = time.perf_counter()
    canvas = render_bytes(upload[1], options)
    elapsed = time.perf_counter() - started

    content_type, emitter = FORMATS[fmt]
    if fmt == "html":
        payload = emitter(canvas, font_size=options.font_size, title=f"ASCIIForge - {upload[0]}")
    elif fmt == "svg":
        payload = emitter(canvas, font_size=options.font_size)
    else:
        payload = emitter(canvas)

    if fmt in ("text", "ansi"):
        payload = f"{payload}\n{CREDIT}\nRendered {canvas.columns}x{canvas.rows} in {elapsed:.3f}s\n"

    return "200 OK", content_type, payload.encode("utf-8")


def application(environ, start_response):
    path = environ.get("PATH_INFO", "/") or "/"
    method = environ.get("REQUEST_METHOD", "GET").upper()

    if method == "GET" and path in ("/", "/index.html"):
        body = index_page().encode("utf-8")
        status, content_type = "200 OK", "text/html; charset=utf-8"
    elif method == "POST" and path in ("/render", "/"):
        try:
            status, content_type, body = handle_render(environ)
        except (MultipartError, RenderError) as exc:
            status = "400 Bad Request"
            content_type = "text/html; charset=utf-8"
            body = index_page(str(exc)).encode("utf-8")
        except Exception:
            status = "500 Internal Server Error"
            content_type = "text/html; charset=utf-8"
            body = index_page("Unexpected failure while rendering.").encode("utf-8")
    elif method in ("GET", "POST"):
        status = "404 Not Found"
        content_type = "text/html; charset=utf-8"
        body = index_page("Page not found.").encode("utf-8")
    else:
        status = "405 Method Not Allowed"
        content_type = "text/plain; charset=utf-8"
        body = b"Method not allowed.\n"

    headers = [
        ("Content-Type", content_type),
        ("Content-Length", str(len(body))),
        ("X-Generator", CREDIT),
        ("X-Content-Type-Options", "nosniff"),
        ("Referrer-Policy", "no-referrer"),
    ]
    start_response(status, headers)
    return [body]


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    from wsgiref.simple_server import make_server

    with make_server(host, port, application) as httpd:
        print(f"{CREDIT}\nListening on http://{host}:{port}/")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


def run_cgi() -> None:
    from wsgiref.handlers import CGIHandler

    CGIHandler().run(application)
