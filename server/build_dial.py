"""Pre-draw the birth chart wheel turned to many angles, for the Python app's dial.

Usage:
    .venv/bin/python3 build_dial.py                              # the demo chart
    .venv/bin/python3 build_dial.py chart.js wheel.png out-folder  # other files

PyGTK on the N810 can only turn images in quarter turns, so the server draws
the turned wheels instead. Writes to ../device/img/chart-dial/:
    turn-000.png ... turn-355.png   the wheel turned clockwise every 5 degrees
    planet-0.png ... planet-N.png   exactly turned so placement N is at the pointer
The middle (name, TROPICAL, PLACIDUS) stays upright in every picture.

Run it after build_chart.py. The pictures are made from the private chart, so
the folder is git-ignored. Prints no birth details.
"""

import json
import math
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
CHART = ROOT / "device" / "data" / "chart-data.js"
WHEEL = ROOT / "device" / "img" / "chart-wheel.png"
OUTPUT = ROOT / "device" / "img" / "chart-dial"
PAPER = (242, 240, 233)
C = 198            # middle of the wheel picture
MIDDLE = 48        # radius of the part that stays upright
STEP = 5           # degrees between the drag pictures
POINTER = 0        # where the app's pointer is: 0 = right of the wheel (must match the app)


def turn_for(placement):
    """Clockwise turn, in degrees 0-360, that puts a placement at the pointer."""
    angle = math.degrees(math.atan2(placement["y"] - C, placement["x"] - C))
    return (POINTER - angle) % 360


def turned(wheel, middle, mask, degrees):
    """Turned wheel, cut down to 4 shades of ink so the file is small and
    the N810 can open it quickly."""
    picture = wheel.rotate(-degrees, resample=Image.BICUBIC, fillcolor=PAPER)
    picture.paste(middle, (0, 0), mask)
    return picture.quantize(palette=SHADES, dither=Image.Dither.NONE)


def shades():
    """Paper, ink, and two greys between them for smooth edges."""
    ink = (18, 18, 18)
    colours = []
    for k in (0, 1 / 3, 2 / 3, 1):
        colours += [round(p + (i - p) * k) for p, i in zip(PAPER, ink)]
    palette = Image.new("P", (1, 1))
    palette.putpalette(colours + colours[-3:] * 252)
    return palette


SHADES = shades()


def main():
    if len(sys.argv) not in (1, 4):
        sys.exit("Usage: build_dial.py [chart.js wheel.png out-folder]")
    chart_file, wheel_file, output = (Path(a) for a in (sys.argv[1:] or (CHART, WHEEL, OUTPUT)))
    text = chart_file.read_text()
    chart = json.loads(re.search(r"(?ms)^var PA_CHART = (.*?);\s*$", text).group(1))
    wheel = Image.open(wheel_file).convert("RGB")
    mask = Image.new("L", wheel.size, 0)
    ImageDraw.Draw(mask).ellipse((C - MIDDLE, C - MIDDLE, C + MIDDLE, C + MIDDLE), fill=255)

    output.mkdir(parents=True, exist_ok=True)
    for degrees in range(0, 360, STEP):
        turned(wheel, wheel, mask, degrees).save(output / ("turn-%03d.png" % degrees), optimize=True)
    for index, placement in enumerate(chart["placements"]):
        turned(wheel, wheel, mask, turn_for(placement)).save(output / ("planet-%d.png" % index),
                                                               optimize=True)
    size = sum(f.stat().st_size for f in output.glob("*.png"))
    print("Wrote %d pictures (%d KB) to %s" % (360 // STEP + len(chart["placements"]),
                                                 size // 1024, output))


if __name__ == "__main__":
    main()
