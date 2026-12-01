"""Draw the planet and zodiac symbols as small PNG images for the N810.

Usage:
    .venv/bin/python3 make_symbols.py

The N810's fonts only have the Sun, Mars and Venus symbols, so the pages use
these images instead. Writes ../device/img/planet-<name>.png and
sign-<name>.png, sized to match how today.html shows them.

Needs Pillow (in requirements.txt) and the DejaVu Sans font
(Ubuntu: sudo apt install fonts-dejavu-core). DejaVu fonts are free to use
and redistribute.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from positions import PLANETS, SIGNS

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
OUTPUT = Path(__file__).resolve().parent.parent / "device" / "img"
SIZE = 26           # final image size in pixels (today.html shows them at 26x26)
SCALE = 4           # draw 4x bigger, then shrink, for smooth edges
PLANET_COLOUR = (243, 234, 211)   # cream, matches the page text
SIGN_COLOUR = (212, 160, 23)      # gold, matches the page headings

PLANET_SYMBOLS = {
    "Sun": "☉", "Moon": "☽", "Mercury": "☿", "Venus": "♀",
    "Mars": "♂", "Jupiter": "♃", "Saturn": "♄", "Uranus": "♅",
    "Neptune": "♆", "Pluto": "♇",
}
# Aries is U+2648 and the other signs follow in order.
SIGN_SYMBOLS = {name: chr(0x2648 + i) for i, name in enumerate(SIGNS)}


def draw_symbol(char, colour, path):
    """Draw one symbol, centred, on a transparent square, and save it."""
    big = SIZE * SCALE
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT, int(big * 0.85))
    left, top, right, bottom = draw.textbbox((0, 0), char, font=font)
    x = (big - (right - left)) / 2 - left
    y = (big - (bottom - top)) / 2 - top
    draw.text((x, y), char, font=font, fill=colour + (255,))
    image.resize((SIZE, SIZE), Image.LANCZOS).save(path)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for name, _ in PLANETS:
        draw_symbol(PLANET_SYMBOLS[name], PLANET_COLOUR, OUTPUT / f"planet-{name.lower()}.png")
        count += 1
    for name in SIGNS:
        draw_symbol(SIGN_SYMBOLS[name], SIGN_COLOUR, OUTPUT / f"sign-{name.lower()}.png")
        count += 1
    print(f"Wrote {count} symbol images to {OUTPUT}")


if __name__ == "__main__":
    main()
