"""Calculate a birth chart and write it as a data file for the N810.

Usage:
    .venv/bin/python3 build_chart.py                      # the private demo chart
    .venv/bin/python3 build_chart.py input.txt output.js  # other files

Reads birth details from ../data/private/demo-chart.txt and descriptions from
../data/reference.json. Writes ../device/data/chart-data.js, which is
git-ignored because a birth date and time can be worked out from a chart.
Uses the tropical zodiac and Placidus houses. Prints no birth details.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import swisseph as swe

from positions import SIGNS, planet_positions

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "data" / "private" / "demo-chart.txt"
REFERENCE = ROOT / "data" / "reference.json"
OUTPUT = ROOT / "device" / "data" / "chart-data.js"


def read_details(path):
    """Read key=value lines, skipping blank lines and # comments."""
    details = {}
    for line in path.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            key, value = line.split("=", 1)
            details[key.strip()] = value.strip()
    return details


def house_of(longitude, cusps):
    """Return the house (1-12) whose section of the zodiac holds a longitude."""
    for i in range(12):
        width = (cusps[(i + 1) % 12] - cusps[i]) % 360
        if (longitude - cusps[i]) % 360 < width:
            return i + 1
    raise ValueError("no house found")


def placement(name, longitude, house, retrograde):
    degree = longitude % 30
    return {
        "name": name,
        "sign": SIGNS[int(longitude // 30)],
        "degree": int(degree),
        "minutes": int((degree % 1) * 60),
        "house": house,
        "rx": 1 if retrograde else 0,
    }


def build_chart(details):
    """Return placements in display order: Sun, Moon, Rising, then the rest."""
    local = datetime.fromisoformat(f"{details['date']}T{details['time']}")
    moment = local.replace(tzinfo=ZoneInfo(details["timezone"])).astimezone(timezone.utc)
    jd = swe.julday(moment.year, moment.month, moment.day,
                    moment.hour + moment.minute / 60 + moment.second / 3600)
    cusps, angles = swe.houses(
        jd, float(details["latitude"]), float(details["longitude"]), b"P")

    placements = [
        placement(p["name"], p["longitude"], house_of(p["longitude"], cusps), p["retrograde"])
        for p in planet_positions(moment)
    ]
    placements.insert(2, placement("Rising", angles[0], 1, False))
    return placements


def main():
    if len(sys.argv) not in (1, 3):
        sys.exit("Usage: build_chart.py [input.txt output.js]")
    source = Path(sys.argv[1]) if len(sys.argv) == 3 else INPUT
    output = Path(sys.argv[2]) if len(sys.argv) == 3 else OUTPUT

    details = read_details(source)
    chart = {"name": details["name"], "placements": build_chart(details)}
    reference = json.loads(REFERENCE.read_text())
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "// PRIVATE: made by server/build_chart.py from birth data. Never commit.\n"
        "var PA_CHART = " + json.dumps(chart) + ";\n"
        "var PA_TEXT = " + json.dumps(reference) + ";\n")
    print(f"Wrote a chart with {len(chart['placements'])} placements")


if __name__ == "__main__":
    main()
