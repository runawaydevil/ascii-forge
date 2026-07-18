```
    _    ____   ____ ___ ___ _____ ___  ____   ____ _____
   / \  / ___| / ___|_ _|_ _|  ___/ _ \|  _ \ / ___| ____|
  / _ \ \___ \| |    | | | || |_ | | | | |_) | |  _|  _|
 / ___ \ ___) | |___ | | | ||  _|| |_| |  _ <| |_| | |___
/_/   \_\____/ \____|___|___|_|   \___/|_| \_\\____|_____|
```

ASCIIForge 0.0.1

Turns pictures into text. Feed it a JPEG, get back the same picture
built out of letters. Output goes to a web page, an SVG, your terminal,
or a plain text file.

Pablo Murad, 2026. <pablomurad@pm.me>


REQUIREMENTS
------------

Python 3.11 or newer, and Pillow. That is the whole list.

    pip install Pillow


INSTALL
-------

You do not have to install anything. Clone it and run it:

    git clone https://github.com/runawaydevil/ascii-forge
    cd ascii-forge
    python -m asciiforge --help

If you want the `asciiforge` command on your PATH:

    pip install -e .


QUICK START
-----------

Print a picture in your terminal, in colour:

    asciiforge convert photo.jpg -w 100 -f ansi

Same thing without installing:

    python -m asciiforge convert photo.jpg -w 100 -f ansi

Make a web page out of it:

    asciiforge convert photo.jpg -w 200 -f html -o art.html

Plain letters, no colour, for pasting into a mail or a README:

    asciiforge convert photo.jpg -w 78 -f text


USAGE
-----

    asciiforge convert INPUT [options]
    asciiforge serve [--host HOST] [--port PORT]
    asciiforge ramps

INPUT is a file, or `-` to read from standard input:

    cat photo.jpg | asciiforge convert - -w 100 -f ansi


OPTIONS
-------

    -o, --output FILE     write here instead of the screen
    -f, --format FMT      html, svg, ansi, text        (default ansi)
    -w, --columns N       how many letters wide, 1-1000     (default 120)
    -r, --ramp NAME       which letters to use          (default classic)
    -m, --char-mode M     luminance, sequence, random (default luminance)
    -c, --color-mode M    truecolor, grayscale, mono  (default truecolor)

    --cell-aspect F       letter width divided by height    (default 0.5)
    --font-size N         pixels, for html and svg only      (default 10)
    --colors N            squash down to N colours, 0 = all   (default 0)
    --mono-color C        ink colour when --color-mode mono
    --background C        page background for html and svg

    --contrast F          1.0 is off
    --brightness F        0.0 is off
    --gamma F             1.0 is off
    --saturation F        1.0 is off, 0 kills the colour
    --invert              flip light and dark
    --dither              Floyd-Steinberg, helps with few letters
    --autocontrast        stretch the levels first
    --seed N              makes --char-mode random repeatable

Run `asciiforge convert --help` for the same list from the program.


PICKING LETTERS
---------------

`asciiforge ramps` prints the built in sets. They all run light to dark:

    bars       ▁▂▃▄▅▆▇█
    binary    01
    blocks     ░▒▓█
    classic    .:-=+*#%@
    compact    .:oO@
    dots       ·∘○◉●
    hex       0123456789ABCDEF
    soft       .,:;ox%#@
    solid     █
    space
    standard   .'`^",:;Il!i><~+_-?][}{1)(|\/tfjrxnuvczXYUJC...

Anything that is not one of those names is used as is, so both of these
work:

    asciiforge convert photo.jpg -r "01"
    asciiforge convert photo.jpg -r " .oO@"

Put the lightest character first and the darkest last. Repeat a
character if you want more of it.


THREE WAYS TO PICK A CHARACTER
------------------------------

`luminance` is the default. Bright part of the picture gets a light
character, dark part gets a heavy one. This is what most people want.

`sequence` and `random` ignore brightness completely and just cycle or
roll through your set. The colour alone carries the picture, and the
letters are only texture. Looks good with `-r binary` on a dark page.
Use `--seed` if you want the same result twice.


THE WEB PAGE
------------

    asciiforge serve

Then point a browser at http://127.0.0.1:8000/ and use the form.
`--host 0.0.0.0` if you want it reachable from another machine, but read
the NOTES section first.

It is a normal WSGI app, so gunicorn and friends work:

    gunicorn asciiforge.web:application

There is a CGI wrapper in `cgi-bin/asciiforge.cgi` if you are running
something older.


FROM PYTHON
-----------

    from PIL import Image
    from asciiforge import RenderOptions, render, to_ansi, to_html

    canvas = render(Image.open("photo.jpg"), RenderOptions(columns=100))
    print(to_ansi(canvas))

`render()` hands you a Canvas, which is a grid of Cell(char, rgb). The
four `to_*` functions turn that grid into output. If you want a format
that is not here, write one function against the grid and you are done.


THINGS THAT TRIP PEOPLE UP
--------------------------

Picture comes out squashed or stretched. Your font is not shaped the way
`--cell-aspect` says. 0.5 suits most terminals. Try 0.6 if it looks fat.

Everything is a solid block of `@`. The picture is dark. Try
`--autocontrast`, or `--brightness 0.2`.

You put it on a dark web page and it reads inside out. Add `--invert`.

HTML file is enormous. Use `--colors 32`. Identical neighbouring colours
get merged into one span, so cutting the palette cuts the file hard.

Unicode ramps print garbage on old Windows shells. Use `chcp 65001`, or
stick to the ASCII only sets.


TESTS
-----

    python -m unittest discover -s tests -v

48 of them. Colour maths, the ramps, rendering, all four output
formats, the multipart parser, and the web endpoints.


FILES
-----

    asciiforge/color.py       sRGB to linear, CIE L*, colour parsing
    asciiforge/charsets.py    the built in ramps
    asciiforge/render.py      picture in, grid of cells out
    asciiforge/emitters.py    grid in, html/svg/ansi/text out
    asciiforge/multipart.py   form parser
    asciiforge/web.py         WSGI app and the form
    asciiforge/cli.py         command line
    cgi-bin/asciiforge.cgi    CGI entry point


NOTES
-----

Uploads are capped at 16 MB and the grid is capped at 2 million cells.
Every value coming from the form is clamped or checked, and anything
that ends up in the output gets escaped. That said, this is a hobby
program and it has not been audited. Do not hang it off the open
internet without something in front of it.


CREDIT
------

The idea of building a picture out of coloured letters is an old one and
plenty of people have done it. None of that code is in here. This is
written from scratch: colours are averaged in linear light instead of
gamma space, characters are picked through CIE L* instead of raw bytes,
and the aspect ratio is a real number you control instead of a fudge
factor picked by sniffing the browser.


AUTHOR
------

Pablo Murad, 2026
<pablomurad@pm.me>
https://github.com/runawaydevil/ascii-forge
