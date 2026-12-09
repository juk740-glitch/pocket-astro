"""Write the planet table the N810 uses while you turn the birth-date dial.

Usage:
    .venv/bin/python3 build_preview.py

Writes ../device/data/sky-1950.bin: for every day from 1950-01-01 to
2027-12-31, where the 10 planets were at 12:00 UTC (same order as
positions.py: Sun, Moon, Mercury ... Pluto). Each position is a 2-byte
big-endian number of hundredths of a degree (0-35999), so one day is 20 bytes
and day N starts at byte 20 * N. The N810 reads two days at a time and blends
them for the hour, which is close enough for a preview; the exact chart comes
from the server (chart_service.py).

Also writes ../device/data/setup-data.js: the descriptions
(../data/reference.json), the This Month sentence pieces
(../data/month-text.json), and every New Moon, Full Moon and Mercury, Venus
or Mars station from 2024 to 2027 (New York dates, like build_month.py), so
the N810 can make This Month for any chart (device/python/sky_math.py).

Both files are public sky data, not personal. They are git-ignored because
they can be rebuilt in a few seconds.
"""

import json
import struct
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import swisseph as swe

from build_events import HOME_ZONE, body, find_change, local_date
from positions import planet_positions

FIRST, LAST = date(1950, 1, 1), date(2027, 12, 31)
ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "device" / "data" / "sky-1950.bin"
SETUP = ROOT / "device" / "data" / "setup-data.js"
EVENTS_FROM = date(2024, 1, 1)
STATIONING = {"Mercury": swe.MERCURY, "Venus": swe.VENUS, "Mars": swe.MARS}


def noon_jd(day):
    moment = datetime(day.year, day.month, day.day, 12, tzinfo=HOME_ZONE).astimezone(timezone.utc)
    return swe.julday(moment.year, moment.month, moment.day, moment.hour + moment.minute / 60)


def sky_events():
    """[date, NEW/FULL, Moon longitude] and [date, planet, 1 if retrograde]."""
    lunations, turns = [], []
    day = EVENTS_FROM
    while day <= LAST:
        jd = noon_jd(day)
        for target, kind in ((0, "NEW"), (180, "FULL")):
            def past(t, target=target):
                return (body(t, swe.MOON)[0] - body(t, swe.SUN)[0] - target) % 360 < 180
            if not past(jd - 1) and past(jd):
                exact = find_change(past, jd - 1, jd)
                lunations.append([local_date(exact), kind, round(body(exact, swe.MOON)[0], 3)])
        for planet, number in STATIONING.items():
            def backward(t, number=number):
                return body(t, number)[1] < 0
            if backward(jd - 1) != backward(jd):
                turns.append([local_date(find_change(backward, jd - 1, jd)), planet,
                              1 if backward(jd) else 0])
        day += timedelta(days=1)
    return sorted(lunations), sorted(turns)


def main():
    days = (LAST - FIRST).days + 1
    with open(OUTPUT, "wb") as out:
        for n in range(days):
            day = FIRST + timedelta(days=n)
            moment = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)
            out.write(struct.pack(">10H", *(int(round(p["longitude"] * 100)) % 36000
                                            for p in planet_positions(moment))))
    print("Wrote %d days (%d KB) to %s" % (days, OUTPUT.stat().st_size // 1024, OUTPUT))

    lunations, turns = sky_events()
    reference = json.loads((ROOT / "data" / "reference.json").read_text())
    month_text = json.loads((ROOT / "data" / "month-text.json").read_text())
    SETUP.write_text(
        "// Made by server/build_preview.py. Public: no birth data.\n"
        "var PA_TEXT = " + json.dumps(reference) + ";\n"
        "var PA_MONTH_TEXT = " + json.dumps(month_text) + ";\n"
        "var PA_LUNATIONS = " + json.dumps(lunations) + ";\n"
        "var PA_TURNS = " + json.dumps(turns) + ";\n")
    print("Wrote %d New and Full Moons and %d stations to %s" % (len(lunations), len(turns), SETUP))


if __name__ == "__main__":
    main()
