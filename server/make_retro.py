"""Draw the black-ink images for the printed-chart look.

Usage:
    .venv/bin/python3 make_retro.py

Writes ../device/img/retro/: the home wheel, titles, menu links, planet
symbols, signs, aspects, and type.png, a strip of typewriter letters that pages use to
"print" text in the same typeface on any device.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from make_symbols import FONT, PLANET_SYMBOLS, SIGN_SYMBOLS
from positions import PLANETS, SIGNS

SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
OUTPUT = Path(__file__).resolve().parent.parent / "device" / "img" / "retro"
PAPER, INK = (242, 240, 233), (18, 18, 18)
CELL_W, CELL_H = 10, 18      # must match index.html
ASPECT_SYMBOLS = {"conjunction": "\u260c", "trine": "\u25b3", "opposition": "\u260d"}
FIRST, LAST = 32, 95         # space to underscore; the degree sign is added last


def canvas(width, height):
    image = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(image)
    draw.fontmode = "1"      # no smoothing: crisp, printed edges
    return image, draw


def type_text(draw, x, y, text, size, pitch):
    """Serif letters in fixed-width cells look like a typewriter."""
    font = ImageFont.truetype(SERIF, size)
    for i, char in enumerate(text):
        draw.text((x + i * pitch + pitch // 2, y), char, font=font, fill=INK, anchor="mm")


def symbol(draw, x, y, char, size):
    font = ImageFont.truetype(FONT, size)
    for nudge in (0, 1):     # printed twice, one pixel apart, for weight
        draw.text((round(x) + nudge, round(y)), char, font=font, fill=INK, anchor="mm")


def point(cx, cy, radius, angle):
    return (cx + radius * math.cos(math.radians(angle)),
            cy - radius * math.sin(math.radians(angle)))


def make_wheel():
    image, draw = canvas(344, 344)
    c, outer, inner = 172, 140, 60
    for i in range(12):
        draw.line([point(c, c, inner, 180 + 30 * i), point(c, c, outer, 180 + 30 * i)],
                  fill=INK, width=3 if i % 3 == 0 else 1)
    for radius, width in ((outer, 4), (inner, 3)):
        draw.ellipse((c - radius, c - radius, c + radius, c + radius), outline=INK, width=width)
    for i, name in enumerate(SIGNS):   # Aries starts at the left, counterclockwise
        symbol(draw, *point(c, c, 157, 195 + 30 * i), SIGN_SYMBOLS[name], 22)
    return image


def make_title():
    image, draw = canvas(336, 78)
    type_text(draw, 0, 18, "POCKET", 36, 33)
    type_text(draw, 0, 55, "ASTROLOGER", 36, 33)
    draw.rectangle((0, 74, 335, 77), fill=INK)
    return image


def make_link(char, label):
    """A small symbol and an underlined word."""
    image, draw = canvas(44 + 14 * len(label), 32)
    symbol(draw, 12, 14, char, 22)
    type_text(draw, 38, 14, label, 16, 14)
    draw.rectangle((38, 26, 38 + 14 * len(label), 27), fill=INK)
    return image


def make_heading(label):
    image, draw = canvas(700, 40)
    type_text(draw, 8, 18, label, 24, 22)
    draw.rectangle((8, 36, 691, 38), fill=INK)
    return image


def make_square():
    """The square aspect, drawn by hand so it reads as a square."""
    image, draw = canvas(24, 24)
    draw.rectangle((5, 5, 18, 18), fill=INK)
    draw.rectangle((7, 7, 16, 16), fill=PAPER)
    return image


def make_planet(char):
    image = Image.new("1", (24, 24), 0)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT, 24)
    for nudge in (0, 1):
        draw.text((12 + nudge, 12), char, font=font, fill=1, anchor="mm")
    # A paper-coloured edge keeps symbols readable where they cross a line.
    out = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            out.paste(PAPER + (255,), (dx, dy), image)
    out.paste(INK + (255,), (0, 0), image)
    return out


def make_sextile():
    """The sextile aspect, a six-armed star. The font doesn't have it."""
    image, draw = canvas(24, 24)
    for angle in (0, 60, 120):
        draw.line([point(12, 12, 8, angle), point(12, 12, 8, angle + 180)], fill=INK, width=2)
    return image


def make_type():
    chars = [chr(code) for code in range(FIRST, LAST + 1)] + ["°"]
    image, draw = canvas(len(chars) * CELL_W, CELL_H)
    for i, char in enumerate(chars):
        # Each letter is drawn alone so it can't spill into its neighbour.
        cell, pen = canvas(CELL_W, CELL_H)
        type_text(pen, 0, CELL_H // 2, char, 12, CELL_W)
        image.paste(cell, (i * CELL_W, 0))
    return image


def make_small_type():
    """Upper and lower case for reading text in the Python app: 8x15 cells."""
    font = ImageFont.truetype(MONO, 13)
    chars = [chr(code) for code in range(32, 127)] + ["\u00b0"]
    image = Image.new("RGB", (len(chars) * 8, 15), PAPER)
    for i, char in enumerate(chars):
        cell = Image.new("RGB", (8, 15), PAPER)
        pen = ImageDraw.Draw(cell)
        pen.fontmode = "1"
        pen.text((0, 11), char, font=font, fill=INK, anchor="ls")
        image.paste(cell, (i * 8, 0))
    return image


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    make_wheel().save(OUTPUT / "wheel.png")
    make_title().save(OUTPUT / "title.png")
    make_type().save(OUTPUT / "type.png")
    make_small_type().save(OUTPUT / "type-small.png")
    make_link(PLANET_SYMBOLS["Moon"], "TODAY'S SKY").save(OUTPUT / "menu-today.png")
    make_link(PLANET_SYMBOLS["Sun"], "BIRTH CHART").save(OUTPUT / "menu-chart.png")
    make_link(PLANET_SYMBOLS["Mercury"], "JOURNAL").save(OUTPUT / "menu-journal.png")
    for page, label in (("today", "TODAY'S SKY"), ("chart", "BIRTH CHART"), ("journal", "JOURNAL")):
        make_heading(label).save(OUTPUT / f"head-{page}.png")
    for name in SIGNS:
        make_planet(SIGN_SYMBOLS[name]).save(OUTPUT / f"sign-{name.lower()}.png")
    for name, char in ASPECT_SYMBOLS.items():
        make_planet(char).save(OUTPUT / f"aspect-{name}.png")
    Image.new("RGBA", (24, 24), (0, 0, 0, 0)).save(OUTPUT / "blank.png")
    make_sextile().save(OUTPUT / "aspect-sextile.png")
    make_square().save(OUTPUT / "aspect-square.png")
    for name, _ in PLANETS:
        make_planet(PLANET_SYMBOLS[name]).save(OUTPUT / f"{name.lower()}.png")
    print(f"Wrote {len(list(OUTPUT.glob('*.png')))} images to {OUTPUT}")


if __name__ == "__main__":
    main()
