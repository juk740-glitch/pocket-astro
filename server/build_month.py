"""Write the This Month page's data: sky events this month and next, read
against a birth chart.

Usage:
    .venv/bin/python3 build_month.py                     # the private demo chart, from this month
    .venv/bin/python3 build_month.py input.txt output.js  # other files
    add a month at the end to start from it, for example 2026-12

Reads birth details from ../data/private/demo-chart.txt and sentence pieces
from ../data/month-text.json. Writes ../device/data/month-data.js, which is
git-ignored: it holds no birth date, time or place, but it does reveal the
chart. Also draws the page's two images (menu link and heading).

For each month it finds: which of your houses the Sun passes through, the New
and Full Moons and the house each falls in, the planets that line up most
closely with your chart, and any Mercury, Venus or Mars stations. The wording
invites reflection; it never says what will happen. Prints no birth details.
"""

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import swisseph as swe

from build_chart import ASPECTS, INPUT, build_chart, house_of, read_details
from build_events import HOME_ZONE, body, find_change, local_date
from make_retro import OUTPUT as IMAGES, make_heading, make_link
from make_symbols import PLANET_SYMBOLS

ROOT = Path(__file__).resolve().parent.parent
TEXT = ROOT / "data" / "month-text.json"
DEFAULT_OUTPUT = ROOT / "device" / "data" / "month-data.js"
MONTH_NAMES = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY",
               "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
SHORT_MONTHS = [m[:3] for m in MONTH_NAMES]
MOVING = {"Sun": swe.SUN, "Mercury": swe.MERCURY, "Venus": swe.VENUS,
          "Mars": swe.MARS, "Jupiter": swe.JUPITER, "Saturn": swe.SATURN}
NATAL = ["Sun", "Moon", "Rising", "Mercury", "Venus", "Mars"]
STATIONING = ["Mercury", "Venus", "Mars"]
# How much each kind of event matters when choosing the four to show.
PLANET_WEIGHT = {"Saturn": 6, "Jupiter": 5, "Mars": 4, "Venus": 3, "Mercury": 2, "Sun": 2}
ASPECT_WEIGHT = {"conjunction": 3, "opposition": 2, "square": 2, "trine": 1, "sextile": 1}
NATAL_BONUS = {"Sun": 1, "Moon": 1, "Rising": 1}
MAX_ORB = 1.0         # degrees from exact that still counts as "this month"
SHOWN = 4


def noon_jd(day):
    """Julian day for noon New York time on a date."""
    moment = datetime(day.year, day.month, day.day, 12, tzinfo=HOME_ZONE).astimezone(timezone.utc)
    return swe.julday(moment.year, moment.month, moment.day, moment.hour + moment.minute / 60)


def month_days(year, month):
    day = date(year, month, 1)
    days = []
    while day.month == month:
        days.append(day)
        day += timedelta(days=1)
    return days


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def short(key):
    """'2026-12-09' -> 'DEC 09', like shortDate() on the device."""
    return f"{SHORT_MONTHS[int(key[5:7]) - 1]} {key[8:10]}"


def fill(frame, **values):
    return re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)], frame)


def focus(days, cusps, text):
    """Which of the chart's houses the Sun is in this month, and when it moves on."""
    houses = [house_of(body(noon_jd(d), swe.SUN)[0], cusps) for d in days]
    first, last = houses[0], houses[-1]
    words = fill(text["focus"], theme=text["houses"][str(first)])
    if first == last:
        title = f"THE SUN IN YOUR {ordinal(first).upper()} HOUSE"
    else:
        change = days[houses.index(last)].isoformat()
        title = f"SUN: {ordinal(first).upper()} HOUSE, THEN {ordinal(last).upper()}"
        words += " " + fill(text["focus_then"], date=short(change).title(),
                            theme=text["houses"][str(last)])
    return {"date": "", "icons": ["sun"], "title": title, "text": words}


def moons(days, cusps, text):
    """New and Full Moons whose New York date falls in this month."""
    found = []
    start, end = noon_jd(days[0]) - 1, noon_jd(days[-1]) + 1
    for target, kind in ((0, "NEW"), (180, "FULL")):
        def past(jd, target=target):
            return (body(jd, swe.MOON)[0] - body(jd, swe.SUN)[0] - target) % 360 < 180
        jd = start
        while jd < end:
            if not past(jd) and past(jd + 1):
                exact = find_change(past, jd, jd + 1)
                key = local_date(exact)
                if days[0].isoformat() <= key <= days[-1].isoformat():
                    longitude = body(exact, swe.MOON)[0]
                    house = house_of(longitude, cusps)
                    sign = ["ARIES", "TAURUS", "GEMINI", "CANCER", "LEO", "VIRGO", "LIBRA",
                            "SCORPIO", "SAGITTARIUS", "CAPRICORN", "AQUARIUS",
                            "PISCES"][int(longitude // 30)]
                    frame = text["new_moon" if kind == "NEW" else "full_moon"]
                    found.append({"date": key, "icons": ["moon"],
                                  "title": f"{kind} MOON IN {sign}, YOUR {ordinal(house).upper()}",
                                  "text": fill(frame, theme=text["houses"][str(house)])})
            jd += 1
    return found


def orb(moving, natal, exact):
    apart = abs((moving - natal + 180) % 360 - 180)
    return abs(apart - exact)


def transits(days, placements, text):
    """The closest line-ups between moving planets and the chart, most important first."""
    natal = {p["name"]: p["longitude"] for p in placements if p["name"] in NATAL}
    # One extra day each side, so a closest day on the 1st or the last day counts.
    span = [days[0] - timedelta(days=1)] + days + [days[-1] + timedelta(days=1)]
    found = []
    for planet, number in MOVING.items():
        where = [body(noon_jd(d), number)[0] for d in span]
        for target, at in natal.items():
            for aspect, exact in ASPECTS.items():
                orbs = [orb(w, at, exact) for w in where]
                for i in range(1, len(span) - 1):
                    if orbs[i] < MAX_ORB and orbs[i] <= orbs[i - 1] and orbs[i] < orbs[i + 1]:
                        weight = (PLANET_WEIGHT[planet] + ASPECT_WEIGHT[aspect]
                                  + NATAL_BONUS.get(target, 0))
                        found.append((-weight, orbs[i], span[i].isoformat(), planet, aspect, target))
    found.sort()
    items = []
    for _, _, key, planet, aspect, target in found[:SHOWN]:
        name = "The Sun" if planet == "Sun" else planet
        words = fill(text["transit"], planet=name, brings=text["planets"][planet],
                     natal=target, means=text["natal"][target])
        icons = [planet.lower(), "aspect-" + aspect]
        if target != "Rising":
            icons.append(target.lower())
        items.append({"date": key, "icons": icons,
                      "title": f"{planet} {text['aspects'][aspect]['word']} your {target}".upper(),
                      "text": words + " " + text["aspects"][aspect]["question"]})
    return sorted(items, key=lambda item: item["date"])


def stations(days, text):
    """Days Mercury, Venus or Mars turns retrograde or direct this month."""
    found = []
    for planet in STATIONING:
        number = MOVING[planet]

        def backward(jd, number=number):
            return body(jd, number)[1] < 0
        for d in days + [days[-1] + timedelta(days=1)]:
            jd = noon_jd(d)
            if backward(jd - 1) != backward(jd):
                key = local_date(find_change(backward, jd - 1, jd))
                if days[0].isoformat() <= key <= days[-1].isoformat():
                    rx = backward(jd)
                    found.append({"date": key, "icons": [planet.lower()],
                                  "title": f"{planet} TURNS {'RETROGRADE' if rx else 'DIRECT'}".upper(),
                                  "text": fill(text["station_rx" if rx else "station_direct"],
                                               planet=planet)})
    return found


def build_month(year, month, placements, cusps, text):
    days = month_days(year, month)
    items = [focus(days, cusps, text)]
    items += sorted(moons(days, cusps, text) + stations(days, text) + transits(days, placements, text),
                    key=lambda item: item["date"])
    return {"month": f"{year}-{month:02d}", "label": f"{MONTH_NAMES[month - 1]} {year}",
            "items": items}


def draw_images():
    make_link(PLANET_SYMBOLS["Saturn"], "THIS MONTH").save(IMAGES / "menu-month.png")
    make_heading("THIS MONTH").save(IMAGES / "head-month.png")


def main():
    args = sys.argv[1:]
    today = datetime.now(HOME_ZONE).date()
    year, month = today.year, today.month
    if args and re.fullmatch(r"\d{4}-\d{2}", args[-1]):
        year, month = (int(x) for x in args.pop().split("-"))
    if len(args) not in (0, 2):
        sys.exit("Usage: build_month.py [input.txt output.js] [YYYY-MM]")
    source, output = (Path(a) for a in (args or (INPUT, DEFAULT_OUTPUT)))

    placements, cusps = build_chart(read_details(source))
    text = json.loads(TEXT.read_text())
    months = []
    for _ in range(2):
        months.append(build_month(year, month, placements, cusps, text))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    draw_images()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "// PRIVATE: made by server/build_month.py from birth data. Never commit.\n"
        "var PA_MONTHS = " + json.dumps(months) + ";\n")
    print(f"Wrote {len(months)} months: " +
          ", ".join(f"{m['label']} ({len(m['items'])} items)" for m in months))


if __name__ == "__main__":
    main()
