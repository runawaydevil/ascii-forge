"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

from asciiforge import RenderOptions, render, render_bytes, to_ansi, to_html, to_svg, to_text
from asciiforge.charsets import resolve_ramp
from asciiforge.color import lightness_of, safe_css_color
from asciiforge.multipart import MultipartError, parse_content_type, parse_multipart
from asciiforge.render import RenderError
from asciiforge.web import application, options_from_fields


def gradient(width=64, height=64):
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            pixels[x, y] = (x * 255 // max(width - 1, 1), y * 255 // max(height - 1, 1), 128)
    return image


def encode(image, fmt="PNG"):
    buffer = io.BytesIO()
    image.save(buffer, fmt)
    return buffer.getvalue()


class ColorTests(unittest.TestCase):
    def test_lightness_endpoints(self):
        self.assertAlmostEqual(lightness_of(0, 0, 0), 0.0, places=3)
        self.assertAlmostEqual(lightness_of(255, 255, 255), 1.0, places=2)

    def test_lightness_is_monotonic(self):
        values = [lightness_of(v, v, v) for v in range(0, 256, 8)]
        self.assertEqual(values, sorted(values))

    def test_safe_css_color(self):
        self.assertEqual(safe_css_color("#ABC", "#000"), "#abc")
        self.assertEqual(safe_css_color("rebeccapurple", "#000"), "rebeccapurple")
        self.assertEqual(safe_css_color("red; }body{display:none", "#000"), "#000")
        self.assertEqual(safe_css_color(None, "#123456"), "#123456")


class RampTests(unittest.TestCase):
    def test_preset_lookup(self):
        self.assertEqual(resolve_ramp("binary"), "01")
        self.assertEqual(resolve_ramp("BINARY"), "01")

    def test_literal_set_is_preserved(self):
        self.assertEqual(resolve_ramp("@@##"), "@@##")

    def test_blank_falls_back(self):
        self.assertEqual(resolve_ramp(""), resolve_ramp("classic"))


class RenderTests(unittest.TestCase):
    def test_grid_dimensions(self):
        canvas = render(gradient(100, 50), RenderOptions(columns=50, cell_aspect=0.5))
        self.assertEqual(canvas.columns, 50)
        self.assertEqual(canvas.rows, 13)
        self.assertEqual(len(canvas.cells), 13)
        self.assertTrue(all(len(row) == 50 for row in canvas.cells))

    def test_luminance_mapping_orientation(self):
        white = render(Image.new("RGB", (16, 16), (255, 255, 255)),
                       RenderOptions(columns=8, ramp="classic"))
        black = render(Image.new("RGB", (16, 16), (0, 0, 0)),
                       RenderOptions(columns=8, ramp="classic"))
        self.assertEqual(white.cells[0][0].char, " ")
        self.assertEqual(black.cells[0][0].char, "@")

    def test_invert_swaps_extremes(self):
        canvas = render(Image.new("RGB", (16, 16), (255, 255, 255)),
                        RenderOptions(columns=8, ramp="classic", invert=True))
        self.assertEqual(canvas.cells[0][0].char, "@")

    def test_mono_mode_uses_single_colour(self):
        canvas = render(gradient(), RenderOptions(columns=20, color_mode="mono",
                                                  mono_color="#ff0000"))
        self.assertTrue(canvas.monochrome)
        colours = {cell.rgb for row in canvas.cells for cell in row}
        self.assertEqual(colours, {(255, 0, 0)})

    def test_grayscale_mode(self):
        canvas = render(gradient(), RenderOptions(columns=20, color_mode="grayscale"))
        for row in canvas.cells:
            for cell in row:
                self.assertEqual(cell.rgb[0], cell.rgb[1])
                self.assertEqual(cell.rgb[1], cell.rgb[2])

    def test_random_mode_is_seed_stable(self):
        first = render(gradient(), RenderOptions(columns=20, char_mode="random",
                                                 ramp="binary", seed=7)).plain()
        second = render(gradient(), RenderOptions(columns=20, char_mode="random",
                                                  ramp="binary", seed=7)).plain()
        self.assertEqual(first, second)
        self.assertTrue(set(first.replace("\n", "")) <= {"0", "1"})

    def test_sequence_mode_cycles(self):
        canvas = render(gradient(), RenderOptions(columns=6, char_mode="sequence", ramp="binary"))
        self.assertEqual(canvas.line(0), "010101")

    def test_single_character_ramp(self):
        canvas = render(gradient(), RenderOptions(columns=10, ramp="solid"))
        self.assertEqual(set(canvas.plain().replace("\n", "")), {"█"})

    def test_dither_produces_valid_characters(self):
        ramp = resolve_ramp("classic")
        canvas = render(gradient(), RenderOptions(columns=32, dither=True))
        self.assertTrue(set(canvas.plain().replace("\n", "")) <= set(ramp))

    def test_transparency_is_flattened(self):
        image = Image.new("RGBA", (16, 16), (255, 255, 255, 0))
        canvas = render(image, RenderOptions(columns=8, background="#000000"))
        self.assertEqual(canvas.cells[0][0].char, "@")

    def test_columns_are_clamped(self):
        canvas = render(gradient(), RenderOptions(columns=0))
        self.assertEqual(canvas.columns, 1)

    def test_tiny_image_still_renders(self):
        canvas = render(Image.new("RGB", (1, 1), (10, 10, 10)), RenderOptions(columns=4))
        self.assertEqual(canvas.rows, 2)

    def test_extreme_aspect_ratio(self):
        canvas = render(Image.new("RGB", (2000, 1), (10, 10, 10)), RenderOptions(columns=80))
        self.assertGreaterEqual(canvas.rows, 1)

    def test_palette_reduction(self):
        canvas = render(gradient(), RenderOptions(columns=40, colors=4))
        colours = {cell.rgb for row in canvas.cells for cell in row}
        self.assertLessEqual(len(colours), 4)

    def test_bad_bytes_raise_render_error(self):
        with self.assertRaises(RenderError):
            render_bytes(b"this is not an image")

    def test_render_bytes_roundtrip(self):
        canvas = render_bytes(encode(gradient()), RenderOptions(columns=24))
        self.assertEqual(canvas.columns, 24)


class EmitterTests(unittest.TestCase):
    def setUp(self):
        self.canvas = render(gradient(32, 32), RenderOptions(columns=16))

    def test_text_line_count(self):
        lines = to_text(self.canvas).rstrip("\n").split("\n")
        self.assertEqual(len(lines), self.canvas.rows)
        self.assertTrue(all(len(line) == 16 for line in lines))

    def test_html_is_escaped(self):
        canvas = render(gradient(16, 16), RenderOptions(columns=8, ramp="<>&"))
        markup = to_html(canvas)
        art = markup.split('<pre class="asciiforge">')[1].split("</pre>")[0]
        self.assertNotIn("<>", art)
        self.assertIn("&lt;", art)
        self.assertIn("&amp;", art)

    def test_html_structure(self):
        markup = to_html(self.canvas)
        self.assertTrue(markup.startswith("<!DOCTYPE html>"))
        self.assertEqual(markup.count("<pre"), 1)
        self.assertIn("Pablo Murad", markup)

    def test_html_line_height_preserves_aspect(self):
        from asciiforge.emitters import FONT_ADVANCE

        for aspect in (0.5, 0.6, 1.0):
            canvas = render(gradient(64, 64), RenderOptions(columns=16, cell_aspect=aspect))
            markup = to_html(canvas, font_size=10)
            expected = round(FONT_ADVANCE / aspect, 4)
            self.assertIn(f"font:10px/{expected}", markup)

    def test_svg_geometry_matches_source_aspect(self):
        from xml.etree import ElementTree

        source = gradient(200, 100)
        canvas = render(source, RenderOptions(columns=100, cell_aspect=0.5))
        root = ElementTree.fromstring(to_svg(canvas, font_size=10))
        width = float(root.get("width"))
        height = float(root.get("height"))
        self.assertAlmostEqual(width / height, 200 / 100, delta=0.05)

    def test_html_fragment_mode(self):
        fragment = to_html(self.canvas, standalone=False)
        self.assertTrue(fragment.startswith("<pre"))
        self.assertNotIn("<html", fragment)

    def test_html_row_count(self):
        art = to_html(self.canvas).split('<pre class="asciiforge">')[1].split("</pre>")[0]
        self.assertEqual(art.count("\n") + 1, self.canvas.rows)

    def test_svg_is_well_formed(self):
        from xml.etree import ElementTree

        root = ElementTree.fromstring(to_svg(self.canvas))
        self.assertTrue(root.tag.endswith("svg"))

    def test_svg_escapes_markup_characters(self):
        canvas = render(gradient(16, 16), RenderOptions(columns=8, ramp="<&>"))
        from xml.etree import ElementTree

        ElementTree.fromstring(to_svg(canvas))

    def test_ansi_resets_every_line(self):
        output = to_ansi(self.canvas)
        self.assertEqual(output.count("\x1b[0m"), self.canvas.rows)

    def test_ansi_merges_identical_colours(self):
        flat = render(Image.new("RGB", (16, 16), (12, 34, 56)), RenderOptions(columns=10))
        output = to_ansi(flat)
        self.assertEqual(output.count("\x1b[38;2;"), flat.rows)


class MultipartTests(unittest.TestCase):
    def build(self, boundary=b"XbndY"):
        return (
            b"--" + boundary + b"\r\n"
            b'Content-Disposition: form-data; name="columns"\r\n\r\n'
            b"64\r\n"
            b"--" + boundary + b"\r\n"
            b'Content-Disposition: form-data; name="image"; filename="a.png"\r\n'
            b"Content-Type: image/png\r\n\r\n"
            b"\x89PNG\r\n\x1a\n\x00binary\x00data\r\n"
            b"--" + boundary + b"--\r\n"
        )

    def test_parses_fields_and_files(self):
        fields, files = parse_multipart(self.build(), "XbndY")
        self.assertEqual(fields["columns"], "64")
        self.assertEqual(files["image"][0], "a.png")
        self.assertEqual(files["image"][1], b"\x89PNG\r\n\x1a\n\x00binary\x00data")

    def test_binary_payload_is_byte_exact(self):
        payload = bytes(range(256))
        body = (
            b"--B\r\n"
            b'Content-Disposition: form-data; name="f"; filename="x.bin"\r\n\r\n'
            + payload + b"\r\n--B--\r\n"
        )
        _, files = parse_multipart(body, "B")
        self.assertEqual(files["f"][1], payload)

    def test_missing_boundary_raises(self):
        with self.assertRaises(MultipartError):
            parse_multipart(self.build(), "")

    def test_garbage_raises(self):
        with self.assertRaises(MultipartError):
            parse_multipart(b"not multipart at all", "XbndY")

    def test_content_type_params(self):
        mime, params = parse_content_type('multipart/form-data; boundary="a-b-c"')
        self.assertEqual(mime, "multipart/form-data")
        self.assertEqual(params["boundary"], "a-b-c")


class WebTests(unittest.TestCase):
    def call(self, environ):
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)

        body = b"".join(application(environ, start_response))
        return captured["status"], captured["headers"], body

    def get(self, path="/"):
        return self.call({"REQUEST_METHOD": "GET", "PATH_INFO": path})

    def post(self, body, content_type):
        return self.call({
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/render",
            "CONTENT_TYPE": content_type,
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body),
        })

    def test_index_renders(self):
        status, headers, body = self.get()
        self.assertEqual(status, "200 OK")
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"ASCII", body)

    def test_unknown_path_is_404(self):
        status, _, _ = self.get("/nope")
        self.assertEqual(status, "404 Not Found")

    def test_method_not_allowed(self):
        status, _, _ = self.call({"REQUEST_METHOD": "DELETE", "PATH_INFO": "/"})
        self.assertEqual(status, "405 Method Not Allowed")

    def test_post_without_image_is_400(self):
        body = b'--B\r\nContent-Disposition: form-data; name="columns"\r\n\r\n40\r\n--B--\r\n'
        status, _, _ = self.post(body, "multipart/form-data; boundary=B")
        self.assertEqual(status, "400 Bad Request")

    def test_post_with_wrong_content_type_is_400(self):
        status, _, _ = self.post(b"columns=40", "application/x-www-form-urlencoded")
        self.assertEqual(status, "400 Bad Request")

    def test_corrupt_image_is_400(self):
        body = (
            b"--B\r\n"
            b'Content-Disposition: form-data; name="image"; filename="x.png"\r\n\r\n'
            b"garbage\r\n--B--\r\n"
        )
        status, _, page = self.post(body, "multipart/form-data; boundary=B")
        self.assertEqual(status, "400 Bad Request")
        self.assertIn(b"corrupt image format", page)

    def test_full_render_roundtrip(self):
        png = encode(gradient(48, 48))
        body = (
            b"--B\r\n"
            b'Content-Disposition: form-data; name="columns"\r\n\r\n40\r\n'
            b"--B\r\n"
            b'Content-Disposition: form-data; name="format"\r\n\r\nhtml\r\n'
            b"--B\r\n"
            b'Content-Disposition: form-data; name="image"; filename="g.png"\r\n'
            b"Content-Type: image/png\r\n\r\n" + png + b"\r\n--B--\r\n"
        )
        status, headers, page = self.post(body, "multipart/form-data; boundary=B")
        self.assertEqual(status, "200 OK")
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"<pre", page)
        self.assertIn(b"Pablo Murad", page)

    def test_oversized_upload_rejected(self):
        status, _, _ = self.call({
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/render",
            "CONTENT_TYPE": "multipart/form-data; boundary=B",
            "CONTENT_LENGTH": str(64 * 1024 * 1024),
            "wsgi.input": io.BytesIO(b""),
        })
        self.assertEqual(status, "400 Bad Request")

    def test_field_options_are_sanitised(self):
        options = options_from_fields({
            "columns": "999999",
            "background": "red;}body{display:none",
            "gamma": "not-a-number",
            "char_mode": "bogus",
            "color_mode": "bogus",
        })
        self.assertEqual(options.columns, 1000)
        self.assertEqual(options.background, "#000000")
        self.assertEqual(options.gamma, 1.0)
        self.assertEqual(options.char_mode, "luminance")
        self.assertEqual(options.color_mode, "truecolor")

    def test_custom_charset_overrides_preset(self):
        options = options_from_fields({"ramp": "classic", "custom": "AB"})
        self.assertEqual(options.ramp, "AB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
