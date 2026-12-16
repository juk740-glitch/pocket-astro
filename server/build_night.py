"""Draw the night-sky pictures for the Python app's first-run setup screens.

Usage:
    .venv/bin/python3 build_night.py

Writes ../device/img/night/ (git-ignored, rebuilt by this script):
    sky.png                    the starry background, 800x480
    type.png, type-small.png   the typewriter letters, light ink on the night sky
    title.png                  POCKET ASTROLOGER
    sun.png ... pluto.png      planet symbols
    ring-000.png ... ring-345.png
                               the empty zodiac wheel turned clockwise in 15-degree
                               steps (PyGTK can only turn pictures in quarter turns)
    galaxy-00.png ... galaxy-35.png
                               an ASCII spiral galaxy turning, for the loading screen
    globe-L-LLL.png            the Earth seen from above latitude (L: 0-6 for -60 to
                               60 in steps of 20) and longitude (LLL: 000-350 east)

The night look is the app's two colours swapped: paper-coloured ink on a dark
sky. The Earth comes from Natural Earth's 110m land outline
(../data/ne_110m_land.geojson), which is public domain.
"""

import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent
RETRO = ROOT / "device" / "img" / "retro"
OUTPUT = ROOT / "device" / "img" / "night"
LAND = ROOT / "data" / "ne_110m_land.geojson"
SKY, INK = (13, 15, 22), (237, 237, 237)      # paper and ink, swapped
PLANETS = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]
RING_STEP = 15
GLOBE_R = 150                                  # globe radius in pixels
GLOBE_LATS = range(-60, 61, 20)
GLOBE_LON_STEP = 10


def shades(picture, count=4):
    """Cut a picture down to a few shades between sky and ink, so files are small."""
    palette = Image.new("P", (1, 1))
    colours = []
    for i in range(count):
        colours += [SKY[c] + (INK[c] - SKY[c]) * i // (count - 1) for c in range(3)]
    palette.putpalette(colours + [0] * (768 - len(colours)))
    return picture.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE)


def night(picture):
    """Swap the paper-and-ink colours of a retro picture."""
    return shades(ImageOps.invert(picture.convert("RGB")))


# ---- letters, stars and wheel

def small_letters():
    return Image.open(RETRO / "type-small.png").convert("RGB")


def write(picture, strip, x, y, text):
    """Print text from the small paper-and-ink letter strip (8x15 cells)."""
    for i, char in enumerate(text):
        code = 95 if char == "°" else ord(char) - 32
        if 0 < code <= 95:
            picture.paste(strip.crop((code * 8, 0, code * 8 + 8, 15)), (x + i * 8, y))


def make_sky():
    """Scattered stars on paper, swapped to light-on-dark later."""
    picture = Image.new("RGB", (800, 480), (242, 240, 233))
    strip = small_letters()
    chance = random.Random(3)
    for _ in range(170):
        write(picture, strip, chance.randrange(4, 790), chance.randrange(4, 462),
              chance.choice("....''++*"))
    return night(picture)


def make_rings():
    wheel = Image.open(RETRO / "wheel.png").convert("RGB")
    mask = Image.new("L", wheel.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, wheel.width - 1, wheel.height - 1), fill=255)
    for degrees in range(0, 360, RING_STEP):
        turned = wheel.rotate(-degrees, resample=Image.BICUBIC, fillcolor=(242, 240, 233))
        plain = Image.new("RGB", wheel.size, (242, 240, 233))
        plain.paste(turned, (0, 0), mask)
        yield degrees, night(plain)


# ---- the galaxy

GALAXY_COLS, GALAXY_ROWS, GALAXY_FRAMES = 100, 24, 36
RAMP = " .,:;-=+*oO#%@"          # faint ink to dense ink


def hash2(i, j):
    n = (i * 374761393 + j * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n & 0xFFFF) / 65535.0


def noise(x, y):
    """Smooth value noise, two octaves, for clumps in the arms."""
    total = 0.0
    for scale, weight in ((0.35, 0.65), (0.9, 0.35)):
        fx, fy = x * scale, y * scale
        i, j = math.floor(fx), math.floor(fy)
        u, v = fx - i, fy - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        a, b, c, d = hash2(i, j), hash2(i + 1, j), hash2(i, j + 1), hash2(i + 1, j + 1)
        total += weight * (a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v)
    return total


def galaxy_rows(frame):
    """One frame of a two-armed spiral galaxy, tilted, turning once per 36 frames."""
    spin = 2 * math.pi * frame / GALAXY_FRAMES
    rows = []
    cx, cy = GALAXY_COLS / 2.0, GALAXY_ROWS / 2.0 - 0.5
    for row in range(GALAXY_ROWS):
        line = []
        for col in range(GALAXY_COLS):
            # screen -> galaxy plane: undo the tall letters, the tilt and the squash
            x, y = (col - cx) * 0.6, (row - cy) * 0.6 * 1.9
            xr = x * math.cos(0.35) + y * math.sin(0.35)
            yr = (-x * math.sin(0.35) + y * math.cos(0.35)) / 0.55
            r = math.hypot(xr, yr) + 1e-6
            theta = math.atan2(yr, xr) - spin
            phase = 2 * (theta - math.log(r) / 0.55)          # logarithmic spiral arms
            arm = ((1 + math.cos(phase)) / 2) ** 2.2
            dust = ((1 + math.cos(phase + 0.9)) / 2) ** 6
            clump = 0.7 + 0.6 * noise(r * math.cos(theta) + 40, r * math.sin(theta) + 40)
            level = 1.3 * math.exp(-r / 2.2) + 1.7 * math.exp(-r / 11.0) * arm * clump * (1 - 0.6 * dust)
            level *= max(0.0, 1 - (r / 19.0) ** 3)
            index = min(int(level * (len(RAMP) - 1) * 1.25), len(RAMP) - 1)
            line.append(RAMP[index])
        rows.append("".join(line))
    return rows


def make_galaxy(frame, strip):
    picture = Image.new("RGB", (800, GALAXY_ROWS * 15), (242, 240, 233))
    for y, line in enumerate(galaxy_rows(frame)):
        write(picture, strip, 0, y * 15, line)
    return night(picture)


# ---- the Earth

def land_map():
    """Land as white on a 720x360 map, two pixels per degree."""
    picture = Image.new("L", (720, 360), 0)
    pen = ImageDraw.Draw(picture)
    for feature in json.loads(LAND.read_text())["features"]:
        shape = feature["geometry"]
        polygons = shape["coordinates"] if shape["type"] == "MultiPolygon" else [shape["coordinates"]]
        for polygon in polygons:
            pen.polygon([((lon + 180) * 2, (90 - lat) * 2) for lon, lat in polygon[0]], fill=255)
    return picture


def make_globe(lands, lat0, lon0):
    """The Earth as dots, centred on lat0, lon0 (orthographic, like a photo from space)."""
    size = 2 * GLOBE_R + 12
    picture = Image.new("RGB", (size, size), (242, 240, 233))
    pen = ImageDraw.Draw(picture)
    middle = size // 2
    p0, l0 = math.radians(lat0), math.radians(lon0)
    for sy in range(-GLOBE_R, GLOBE_R + 1, 5):
        for sx in range(-GLOBE_R, GLOBE_R + 1, 5):
            x, y = sx / GLOBE_R, -sy / GLOBE_R
            rho = math.hypot(x, y)
            if rho > 1:
                continue
            c = math.asin(min(rho, 1.0))
            if rho < 1e-9:
                lat, lon = p0, l0
            else:
                lat = math.asin(math.cos(c) * math.sin(p0) + y * math.sin(c) * math.cos(p0) / rho)
                lon = l0 + math.atan2(x * math.sin(c),
                                      rho * math.cos(p0) * math.cos(c) - y * math.sin(p0) * math.sin(c))
            la, lo = math.degrees(lat), (math.degrees(lon) + 180) % 360 - 180
            px, py = middle + sx, middle + sy
            if lands.getpixel((min(int((lo + 180) * 2), 719), min(int((90 - la) * 2), 359))):
                pen.ellipse((px - 2, py - 2, px + 2, py + 2), fill=(18, 18, 18))
            elif (sx // 5 + sy // 5) % 2 == 0 and rho < 0.97:
                pen.point((px, py), fill=(18, 18, 18))
    pen.ellipse((middle - GLOBE_R - 3, middle - GLOBE_R - 3, middle + GLOBE_R + 3, middle + GLOBE_R + 3),
                outline=(18, 18, 18), width=2)
    return night(picture)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    make_sky().save(OUTPUT / "sky.png", optimize=True)
    night(Image.open(RETRO / "type.png")).save(OUTPUT / "type.png", optimize=True)
    night(Image.open(RETRO / "type-small.png")).save(OUTPUT / "type-small.png", optimize=True)
    night(Image.open(RETRO / "title.png")).save(OUTPUT / "title.png", optimize=True)
    for name in PLANETS:
        symbol = Image.open(RETRO / (name + ".png")).convert("RGBA")
        flat = Image.new("RGB", symbol.size, (242, 240, 233))
        flat.paste(symbol, (0, 0), symbol)
        night(flat).save(OUTPUT / (name + ".png"), optimize=True)
    for degrees, ring in make_rings():
        ring.save(OUTPUT / ("ring-%03d.png" % degrees), optimize=True)
    strip = small_letters()
    for frame in range(GALAXY_FRAMES):
        make_galaxy(frame, strip).save(OUTPUT / ("galaxy-%02d.png" % frame), optimize=True)
    lands = land_map()
    for i, lat in enumerate(GLOBE_LATS):
        for lon in range(0, 360, GLOBE_LON_STEP):
            make_globe(lands, lat, lon).save(OUTPUT / ("globe-%d-%03d.png" % (i, lon)), optimize=True)
    files = list(OUTPUT.glob("*.png"))
    print("Wrote %d pictures (%d KB) to %s" % (len(files), sum(f.stat().st_size for f in files) // 1024, OUTPUT))


if __name__ == "__main__":
    main()
