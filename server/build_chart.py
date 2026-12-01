"""Calculate a birth chart and write it as a data file for the N810.

Usage:
    .venv/bin/python3 build_chart.py                      # the private demo chart
    .venv/bin/python3 build_chart.py input.txt output.js wheel.png  # other files

Reads birth details from ../data/private/demo-chart.txt and descriptions from
../data/reference.json. Writes ../device/data/chart-data.js and the wheel
../device/img/chart-wheel.png. Both are git-ignored because a birth date and
time can be worked out from a chart.
Uses the tropical zodiac and Placidus houses. Prints no birth details.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import swisseph as swe

from draw_chart import draw_wheel
from positions import SIGNS, planet_positions

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "data" / "private" / "demo-chart.txt"
REFERENCE = ROOT / "data" / "reference.json"
OUTPUT = ROOT / "device" / "data" / "chart-data.js"
WHEEL = ROOT / "device" / "img" / "chart-wheel.png"
ASPECTS = {"conjunction": 0, "sextile": 60, "square": 90, "trine": 120, "opposition": 180}
MAX_ORB = 6      # degrees away from exact that still counts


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
        "longitude": longitude,
        "sign": SIGNS[int(longitude // 30)],
        "degree": int(degree),
        "minutes": int((degree % 1) * 60),
        "house": house,
        "rx": 1 if retrograde else 0,
    }


def closest_aspects(placements, count=6):
    """Return [planet, aspect, planet, orb degrees, orb minutes], closest first."""
    planets = [p for p in placements if p["name"] != "Rising"]
    found = []
    for i, a in enumerate(planets):
        for b in planets[i + 1:]:
            apart = abs((a["longitude"] - b["longitude"] + 180) % 360 - 180)
            for aspect, exact in ASPECTS.items():
                orb = abs(apart - exact)
                if orb <= MAX_ORB:
                    found.append((orb, a["name"], aspect, b["name"]))
    return [[a, aspect, b, int(orb), int(orb % 1 * 60)]
            for orb, a, aspect, b in sorted(found)[:count]]


def build_chart(details):
    """Return (placements, cusps). Placements: Sun, Moon, Rising, then the rest."""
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
    return placements, cusps


def main():
    if len(sys.argv) not in (1, 4):
        sys.exit("Usage: build_chart.py [input.txt output.js wheel.png]")
    source, output, wheel = (Path(a) for a in (sys.argv[1:] or (INPUT, OUTPUT, WHEEL)))

    details = read_details(source)
    placements, cusps = build_chart(details)
    image, spots = draw_wheel(details["name"], placements, cusps)
    aspects = closest_aspects(placements)
    for p in placements:
        p["x"], p["y"] = spots[p["name"]]
        del p["longitude"]       # the page doesn't need it
    chart = {"name": details["name"], "placements": placements, "aspects": aspects}
    reference = json.loads(REFERENCE.read_text())
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(wheel)
    output.write_text(
        "// PRIVATE: made by server/build_chart.py from birth data. Never commit.\n"
        "var PA_CHART = " + json.dumps(chart) + ";\n"
        "var PA_TEXT = " + json.dumps(reference) + ";\n")
    print(f"Wrote a chart with {len(chart['placements'])} placements")


if __name__ == "__main__":
    main()
