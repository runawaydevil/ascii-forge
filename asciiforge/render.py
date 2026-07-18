"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

from __future__ import annotations

import io
import random
from dataclasses import dataclass, replace

from PIL import Image, ImageOps, UnidentifiedImageError

from . import color as colormod
from .charsets import DEFAULT_RAMP, RAMPS, resolve_ramp

MAX_COLUMNS = 1000
MAX_CELLS = 2_000_000
MAX_SOURCE_PIXELS = 80_000_000

CHAR_MODES = ("luminance", "sequence", "random")
COLOR_MODES = ("truecolor", "grayscale", "mono")


class RenderError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Cell:
    char: str
    rgb: tuple[int, int, int]


@dataclass(slots=True)
class Canvas:
    columns: int
    rows: int
    cells: list[list[Cell]]
    background: str
    monochrome: bool
    source_size: tuple[int, int]
    cell_aspect: float = 0.5

    def line(self, index: int) -> str:
        return "".join(cell.char for cell in self.cells[index])

    def plain(self) -> str:
        return "\n".join(self.line(i) for i in range(self.rows))


@dataclass(slots=True)
class RenderOptions:
    columns: int = 120
    ramp: str = DEFAULT_RAMP
    char_mode: str = "luminance"
    color_mode: str = "truecolor"
    mono_color: str = "#e6e6e6"
    background: str = "#000000"
    cell_aspect: float = 0.5
    invert: bool = False
    dither: bool = False
    gamma: float = 1.0
    contrast: float = 1.0
    brightness: float = 0.0
    saturation: float = 1.0
    colors: int = 0
    autocontrast: bool = False
    seed: int | None = None
    font_size: int = 10
    title: str = "ASCIIForge"

    def normalized(self) -> RenderOptions:
        opts = replace(self)
        opts.columns = _clamp_int(opts.columns, 1, MAX_COLUMNS, 120)
        opts.cell_aspect = _clamp_float(opts.cell_aspect, 0.05, 4.0, 0.5)
        opts.gamma = _clamp_float(opts.gamma, 0.1, 5.0, 1.0)
        opts.contrast = _clamp_float(opts.contrast, 0.0, 5.0, 1.0)
        opts.brightness = _clamp_float(opts.brightness, -1.0, 1.0, 0.0)
        opts.saturation = _clamp_float(opts.saturation, 0.0, 3.0, 1.0)
        opts.colors = _clamp_int(opts.colors, 0, 256, 0)
        opts.font_size = _clamp_int(opts.font_size, 1, 96, 10)
        if opts.char_mode not in CHAR_MODES:
            opts.char_mode = "luminance"
        if opts.color_mode not in COLOR_MODES:
            opts.color_mode = "truecolor"
        opts.background = colormod.safe_css_color(opts.background, "#000000")
        opts.mono_color = colormod.safe_css_color(opts.mono_color, "#e6e6e6")
        opts.ramp = opts.ramp if opts.ramp else DEFAULT_RAMP
        return opts


def _clamp_int(value, low: int, high: int, fallback: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    if number < low:
        return low
    if number > high:
        return high
    return number


def _clamp_float(value, low: float, high: float, fallback: float) -> float:
    if isinstance(value, str):
        value = value.strip().replace(",", ".")
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    if number != number:
        return fallback
    if number < low:
        return low
    if number > high:
        return high
    return number


def _flatten(image: Image.Image, background: tuple[int, int, int]) -> Image.Image:
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, background)
        canvas.paste(rgba, mask=rgba.split()[3])
        return canvas
    return image.convert("RGB")


def _pixels(image: Image.Image) -> list[tuple[int, int, int]]:
    reader = getattr(image, "get_flattened_data", None) or image.getdata
    return list(reader())


def _grid_size(width: int, height: int, columns: int, cell_aspect: float) -> tuple[int, int]:
    rows = int(columns * (height / width) * cell_aspect + 0.5)
    if rows < 1:
        rows = 1
    if columns * rows > MAX_CELLS:
        raise RenderError("Requested grid is too large.")
    return columns, rows


def _apply_tone(value: float, opts: RenderOptions) -> float:
    if opts.gamma != 1.0:
        value = value ** (1.0 / opts.gamma) if value > 0.0 else 0.0
    if opts.contrast != 1.0:
        value = (value - 0.5) * opts.contrast + 0.5
    if opts.brightness:
        value += opts.brightness
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def _dither_grid(grid: list[list[float]], columns: int, rows: int, levels: int) -> list[list[int]]:
    if levels < 2:
        return [[0] * columns for _ in range(rows)]
    top = levels - 1
    buffer = [row[:] for row in grid]
    result: list[list[int]] = []
    for y in range(rows):
        current = buffer[y]
        below = buffer[y + 1] if y + 1 < rows else None
        line = [0] * columns
        for x in range(columns):
            old = current[x]
            index = int(round(old * top))
            if index < 0:
                index = 0
            elif index > top:
                index = top
            line[x] = index
            error = old - index / top
            if not error:
                continue
            if x + 1 < columns:
                current[x + 1] += error * 0.4375
            if below is not None:
                if x > 0:
                    below[x - 1] += error * 0.1875
                below[x] += error * 0.3125
                if x + 1 < columns:
                    below[x + 1] += error * 0.0625
        result.append(line)
    return result


def _quantize_indices(grid: list[list[float]], columns: int, rows: int, levels: int) -> list[list[int]]:
    if levels < 2:
        return [[0] * columns for _ in range(rows)]
    top = levels - 1
    result: list[list[int]] = []
    for y in range(rows):
        source = grid[y]
        line = [0] * columns
        for x in range(columns):
            index = int(round(source[x] * top))
            if index < 0:
                index = 0
            elif index > top:
                index = top
            line[x] = index
        result.append(line)
    return result


def _saturate(rgb: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    gray = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    out = []
    for channel in rgb:
        value = round(gray + (channel - gray) * amount)
        if value < 0:
            value = 0
        elif value > 255:
            value = 255
        out.append(value)
    return (out[0], out[1], out[2])


def render(image: Image.Image, options: RenderOptions | None = None) -> Canvas:
    opts = (options or RenderOptions()).normalized()
    ramp = resolve_ramp(opts.ramp)
    if not ramp:
        ramp = RAMPS[DEFAULT_RAMP]

    source = ImageOps.exif_transpose(image) or image
    if source.width < 1 or source.height < 1:
        raise RenderError("Image has no pixels.")
    if source.width * source.height > MAX_SOURCE_PIXELS:
        raise RenderError("Image resolution exceeds the safety limit.")

    background_rgb = colormod.parse_color(opts.background, (0, 0, 0))
    flat = _flatten(source, background_rgb)
    if opts.autocontrast:
        flat = ImageOps.autocontrast(flat, cutoff=1)

    columns, rows = _grid_size(flat.width, flat.height, opts.columns, opts.cell_aspect)

    linear = flat.point(colormod.SRGB_TO_LINEAR_LUT)
    small_linear = linear.resize((columns, rows), Image.LANCZOS)
    small_srgb = small_linear.point(colormod.LINEAR_TO_SRGB_LUT)

    if 2 <= opts.colors < 256:
        small_srgb = small_srgb.quantize(colors=opts.colors, dither=Image.Dither.NONE).convert("RGB")

    linear_pixels = _pixels(small_linear)
    srgb_pixels = _pixels(small_srgb)

    darkness: list[list[float]] = []
    offset = 0
    for _ in range(rows):
        line = [0.0] * columns
        for x in range(columns):
            r, g, b = linear_pixels[offset + x]
            value = _apply_tone(colormod.lightness_of(r, g, b), opts)
            line[x] = value if opts.invert else 1.0 - value
        darkness.append(line)
        offset += columns

    levels = len(ramp)
    if opts.char_mode == "luminance":
        if opts.dither:
            indices = _dither_grid(darkness, columns, rows, levels)
        else:
            indices = _quantize_indices(darkness, columns, rows, levels)
    else:
        indices = None

    rng = random.Random(opts.seed)
    sequence_pos = 0
    monochrome = opts.color_mode == "mono"
    mono_rgb = colormod.parse_color(opts.mono_color, (230, 230, 230))

    cells: list[list[Cell]] = []
    offset = 0
    for y in range(rows):
        line: list[Cell] = []
        row_indices = indices[y] if indices is not None else None
        for x in range(columns):
            if row_indices is not None:
                char = ramp[row_indices[x]]
            elif opts.char_mode == "random":
                char = ramp[rng.randrange(levels)]
            else:
                char = ramp[sequence_pos % levels]
                sequence_pos += 1

            if monochrome:
                rgb = mono_rgb
            else:
                rgb = srgb_pixels[offset + x]
                if opts.saturation != 1.0:
                    rgb = _saturate(rgb, opts.saturation)
                if opts.color_mode == "grayscale":
                    rgb = colormod.grayscale_of(rgb)
            line.append(Cell(char, rgb))
        cells.append(line)
        offset += columns

    return Canvas(
        columns=columns,
        rows=rows,
        cells=cells,
        background=opts.background,
        monochrome=monochrome,
        source_size=(flat.width, flat.height),
        cell_aspect=opts.cell_aspect,
    )


def render_bytes(data: bytes, options: RenderOptions | None = None) -> Canvas:
    try:
        with Image.open(io.BytesIO(data)) as handle:
            handle.load()
            return render(handle, options)
    except UnidentifiedImageError:
        raise RenderError("Unsupported or corrupt image format.") from None
    except (OSError, ValueError) as exc:
        raise RenderError(f"Could not decode image: {exc}") from None
