"""Work out a birth chart on the N810 itself, with no network.

Planet positions come from ../data/sky-1950.bin (made by
server/build_preview.py): where each planet was at 12:00 UTC on every day from
1950 to 2027. Between two noons the position is blended by the hour, which
puts the fast Moon within about a tenth of a degree and the others far closer.
The Rising sign and the houses (Placidus, as on the server) are worked out
here with the standard formulas, and fall back to Porphyry houses near the
poles, where Placidus can't be drawn.

This Month is made the same way as server/build_month.py, from the same
table and from ../data/setup-data.js (the month's New and Full Moons,
stations, and the sentence pieces).

Python 2.5 rules: no "except X as e", no print, no str.format, no json. The
file is also valid Python 3 so it can be tested on the server.
"""

import math
import os
import re
import struct

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
PLANETS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
           "Uranus", "Neptune", "Pluto"]
FIRST_YEAR, LAST_YEAR = 1950, 2027
DAY_BYTES = 2 * len(PLANETS)
ASPECTS = [("conjunction", 0), ("sextile", 60), ("square", 90), ("trine", 120),
           ("opposition", 180)]
MAX_ORB = 6


# ---- dates

def days_from_civil(year, month, day):
    """Days since 1970-01-01 for a date (any year, no time zones)."""
    if month <= 2:
        year = year - 1
    era = year // 400
    yoe = year - era * 400
    doy = (153 * ((month + 9) % 12) + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z):
    """(year, month, day) for days since 1970-01-01."""
    z = z + 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + 3
    if month > 12:
        month = month - 12
    year = yoe + era * 400
    if month <= 2:
        year = year + 1
    return year, month, day


def month_length(year, month):
    if month == 12:
        return days_from_civil(year + 1, 1, 1) - days_from_civil(year, 12, 1)
    return days_from_civil(year, month + 1, 1) - days_from_civil(year, month, 1)


def date_key(z):
    return "%04d-%02d-%02d" % civil_from_days(z)


def key_days(key):
    return days_from_civil(int(key[0:4]), int(key[5:7]), int(key[8:10]))


EPOCH = days_from_civil(FIRST_YEAR, 1, 1)
LAST_DAY = days_from_civil(LAST_YEAR, 12, 31)


# ---- the planet table

def unwrap(a, b):
    """b moved so it is within 180 degrees of a."""
    return a + (b - a + 180.0) % 360.0 - 180.0


class Table:
    """Reads planet positions from sky-1950.bin a few bytes at a time."""

    def __init__(self, path):
        self.path = path
        self.handle = None

    def found(self):
        return os.path.exists(self.path)

    def noon(self, z):
        """The 10 longitudes at 12:00 UTC on day z (days since 1970)."""
        z = max(EPOCH, min(LAST_DAY, z))
        if self.handle is None:
            self.handle = open(self.path, "rb")
        self.handle.seek((z - EPOCH) * DAY_BYTES)
        values = struct.unpack(">10H", self.handle.read(DAY_BYTES))
        return [v / 100.0 for v in values]

    def at(self, moment):
        """[(longitude, daily motion)] for a moment in days since 1970, UTC
        (so 0.5 is noon on 1970-01-01)."""
        base = int(math.floor(moment - 0.5))
        k = moment - 0.5 - base
        before, now, after, later = (self.noon(base - 1), self.noon(base),
                                     self.noon(base + 1), self.noon(base + 2))
        out = []
        for i in range(len(PLANETS)):
            p0 = unwrap(now[i], before[i])
            p2 = unwrap(now[i], after[i])
            p3 = unwrap(p2, later[i])
            # A curve through the four noons: steadier than a straight line for the Moon.
            a = -p0 / 6.0 + now[i] / 2.0 - p2 / 2.0 + p3 / 6.0
            b = p0 / 2.0 - now[i] + p2 / 2.0
            c = -p0 / 3.0 - now[i] / 2.0 + p2 - p3 / 6.0
            value = ((a * k + b) * k + c) * k + now[i]
            speed = (3 * a * k + 2 * b) * k + c
            out.append((value % 360.0, speed))
        return out


# ---- the Rising sign and the houses

def obliquity(t):
    return 23.4392911 - 0.0130042 * t - 1.64e-7 * t * t + 5.04e-7 * t * t * t


def sidereal_degrees(jd):
    t = (jd - 2451545.0) / 36525.0
    return (280.46061837 + 360.98564736629 * (jd - 2451545.0) +
            0.000387933 * t * t - t * t * t / 38710000.0) % 360.0


def sin_d(x):
    return math.sin(math.radians(x))


def cos_d(x):
    return math.cos(math.radians(x))


def ecliptic_of(ra, eps):
    """Ecliptic longitude of the point on the ecliptic with this right ascension."""
    return math.degrees(math.atan2(sin_d(ra), cos_d(ra) * cos_d(eps))) % 360.0


def houses(moment, latitude, longitude):
    """(cusps 1-12, as a list from index 0) for a moment in days since 1970, UTC."""
    jd = moment + 2440587.5
    t = (jd - 2451545.0) / 36525.0
    eps = obliquity(t)
    ramc = (sidereal_degrees(jd) + longitude) % 360.0
    mc = ecliptic_of(ramc, eps)
    asc = math.degrees(math.atan2(cos_d(ramc), -(sin_d(eps) * math.tan(math.radians(latitude)) +
                                                  cos_d(eps) * sin_d(ramc)))) % 360.0
    cusps = [0.0] * 12
    cusps[0], cusps[9] = asc, mc
    placidus = abs(latitude) < 66.0
    tan_lat = math.tan(math.radians(latitude))
    for house, part, above in ((11, 1, True), (12, 2, True), (2, 2, False), (3, 1, False)):
        value = None
        if placidus:
            # Start from equal parts of the RAMC and settle on the semi-arc split.
            if above:
                ra = ramc + 30.0 * part
            else:
                ra = ramc + 180.0 - 30.0 * part
            for _ in range(30):
                lam = ecliptic_of(ra, eps)
                decl = math.degrees(math.asin(sin_d(eps) * sin_d(lam)))
                x = -tan_lat * math.tan(math.radians(decl))
                if abs(x) > 1:
                    placidus = False
                    break
                arc = math.degrees(math.acos(x))          # semi-diurnal arc
                if above:
                    new = ramc + arc * part / 3.0
                else:
                    new = ramc + 180.0 - (180.0 - arc) * part / 3.0
                if abs((new - ra + 180.0) % 360.0 - 180.0) < 1e-7:
                    ra = new
                    break
                ra = new
            if placidus:
                value = ecliptic_of(ra, eps)
        cusps[house - 1] = value
    if not placidus:
        # Porphyry: each quarter between the angles split in three.
        east = (asc - mc) % 360.0
        west = (mc + 180.0 - asc) % 360.0
        cusps[10], cusps[11] = (mc + east / 3.0) % 360.0, (mc + 2 * east / 3.0) % 360.0
        cusps[1], cusps[2] = (asc + west / 3.0) % 360.0, (asc + 2 * west / 3.0) % 360.0
    for house in (4, 5, 6):          # opposite the houses above the horizon
        cusps[house - 1] = (cusps[house + 5] + 180.0) % 360.0
    for house in (7, 8, 9):          # opposite the 1st, 2nd and 3rd
        cusps[house - 1] = (cusps[house - 7] + 180.0) % 360.0
    return cusps


def house_of(longitude, cusps):
    for i in range(12):
        width = (cusps[(i + 1) % 12] - cusps[i]) % 360.0
        if (longitude - cusps[i]) % 360.0 < width:
            return i + 1
    return 1


# ---- the chart

def placement(name, longitude, house, rx):
    degree = longitude % 30.0
    return {"name": name, "longitude": longitude, "sign": SIGNS[int(longitude // 30) % 12],
            "degree": int(degree), "minutes": int((degree % 1) * 60), "house": house,
            "rx": rx}


def birth_moment(me):
    """Days since 1970, UTC, from the details in me.txt."""
    z = key_days(me["date"])
    hour, minute = int(me["time"][0:2]), int(me["time"][3:5])
    return z + (hour * 60 + minute - int(me["offset"])) / 1440.0


# Days either side used to tell which way a planet is moving. The table keeps
# hundredths of a degree, and Pluto moves about that much in a day, so slow
# planets are measured over a longer stretch.
DIRECTION_DAYS = [0.5, 0.5, 0.5, 0.5, 1, 3, 4, 6, 8, 8]


def moving_backward(table, moment, index):
    k = DIRECTION_DAYS[index]
    before = table.at(moment - k)[index][0]
    after = table.at(moment + k)[index][0]
    return (after - before + 180.0) % 360.0 - 180.0 < 0


def build_chart(table, me):
    """(placements, cusps), like server/build_chart.py: Sun, Moon, Rising, then the rest."""
    moment = birth_moment(me)
    cusps = houses(moment, float(me["latitude"]), float(me["longitude"]))
    placements = []
    where = table.at(moment)
    for i in range(len(PLANETS)):
        longitude = where[i][0]
        rx = 0
        if moving_backward(table, moment, i):
            rx = 1
        placements.append(placement(PLANETS[i], longitude, house_of(longitude, cusps), rx))
    placements.insert(2, placement("Rising", cusps[0], 1, 0))
    return placements, cusps


def closest_aspects(placements, count=6):
    planets = [p for p in placements if p["name"] != "Rising"]
    found = []
    for i in range(len(planets)):
        for b in planets[i + 1:]:
            a = planets[i]
            apart = abs((a["longitude"] - b["longitude"] + 180.0) % 360.0 - 180.0)
            for aspect, exact in ASPECTS:
                orb = abs(apart - exact)
                if orb <= MAX_ORB:
                    found.append((orb, a["name"], aspect, b["name"]))
    found.sort()
    return [[a, aspect, b, int(orb), int(orb % 1 * 60)] for orb, a, aspect, b in found[:count]]


# ---- where things go on the wheel (same layout as server/draw_chart.py)

C = 198


def point(radius, angle):
    return (C + radius * math.cos(math.radians(angle)), C - radius * math.sin(math.radians(angle)))


def spread(wanted, gap, low, high):
    if not wanted:
        return []
    gap = min(gap, (high - low) / float(max(len(wanted) - 1, 1)))
    out = []
    for value in wanted:
        if out:
            out.append(max(value, out[-1] + gap))
        else:
            out.append(max(value, low))
    limit = high
    for i in range(len(out) - 1, -1, -1):
        out[i] = min(out[i], limit)
        limit = out[i] - gap
    return out


def wheel_layout(placements, cusps):
    """Where each planet goes on the 396-pixel wheel, as (radius, angle) with
    angles counter-clockwise from the left, plus whether its house is crowded."""
    spots = {"Rising": (184.0, 180.0, False)}
    for house in range(1, 13):
        start = cusps[house - 1]
        width = (cusps[house % 12] - start) % 360.0 or 30.0

        def across(p, start=start, width=width):
            return 30.0 * ((p["longitude"] - start) % 360.0) / width

        inside = [(across(p), p["name"], p) for p in placements
                  if p["house"] == house and p["name"] != "Rising"]
        inside.sort()
        crowded = len(inside) > 3
        angles = spread([a for a, _, _ in inside], 10, 5, 25)
        for i in range(len(inside)):
            angle = 180 + 30 * (house - 1) + angles[i]
            radius = 143
            if crowded:
                radius = (144, 118, 92)[i % 3]
            spots[inside[i][1]] = (float(radius), angle, crowded)
    return spots


def add_spots(placements, cusps):
    """Give each placement the x and y the app's dial expects (pixels on the wheel)."""
    layout = wheel_layout(placements, cusps)
    for p in placements:
        radius, angle, crowded = layout[p["name"]]
        x, y = point(radius, angle)
        p["x"], p["y"] = int(round(x)), int(round(y))
        p["radius"], p["angle"], p["crowded"] = radius, angle, crowded
    return placements


# ---- This Month

MONTH_NAMES = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY",
               "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
MOVING = ["Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"]
NATAL = ["Sun", "Moon", "Rising", "Mercury", "Venus", "Mars"]
PLANET_WEIGHT = {"Saturn": 6, "Jupiter": 5, "Mars": 4, "Venus": 3, "Mercury": 2, "Sun": 2}
ASPECT_WEIGHT = {"conjunction": 3, "opposition": 2, "square": 2, "trine": 1, "sextile": 1}
NATAL_BONUS = {"Sun": 1, "Moon": 1, "Rising": 1}
MONTH_ORB = 1.0
SHOWN = 4


def nth_sunday(year, month, n):
    """Days since 1970 of the nth Sunday of a month (1970-01-04 was a Sunday)."""
    first = days_from_civil(year, month, 1)
    return first + (3 - first) % 7 + 7 * (n - 1)


def noon_new_york(z):
    """Noon in New York on day z, as days since 1970 UTC (US rules since 2007,
    which cover the years This Month is made for)."""
    year = civil_from_days(z)[0]
    if nth_sunday(year, 3, 2) <= z < nth_sunday(year, 11, 1):
        return z + 16.0 / 24
    return z + 17.0 / 24


def ordinal(n):
    if 10 <= n % 100 <= 20:
        end = "th"
    else:
        end = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return str(n) + end


def short(key):
    return MONTH_NAMES[int(key[5:7]) - 1][:3] + " " + key[8:10]


def fill(frame, values):
    return re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)], frame)


def build_month(table, events, year, month, placements, cusps, text):
    """One month for the This Month page, like server/build_month.py."""
    first = days_from_civil(year, month, 1)
    days = range(first, first + month_length(year, month))
    first_key, last_key = date_key(days[0]), date_key(days[-1])

    suns = [house_of(table.at(noon_new_york(z))[0][0], cusps) for z in days]
    start, end = suns[0], suns[-1]
    words = fill(text["focus"], {"theme": text["houses"][str(start)]})
    if start == end:
        title = "THE SUN IN YOUR " + ordinal(start).upper() + " HOUSE"
    else:
        change = date_key(days[suns.index(end)])
        title = "SUN: " + ordinal(start).upper() + " HOUSE, THEN " + ordinal(end).upper()
        words = words + " " + fill(text["focus_then"], {"date": short(change).title(),
                                                        "theme": text["houses"][str(end)]})
    items = [{"date": "", "icons": ["sun"], "title": title, "text": words}]

    dated = []
    for key, kind, longitude in events.get("PA_LUNATIONS", []):
        if first_key <= key <= last_key:
            house = house_of(longitude, cusps)
            frame = text["full_moon"]
            if kind == "NEW":
                frame = text["new_moon"]
            dated.append({"date": key, "icons": ["moon"],
                          "title": kind + " MOON IN " + SIGNS[int(longitude // 30) % 12].upper() +
                          ", YOUR " + ordinal(house).upper(),
                          "text": fill(frame, {"theme": text["houses"][str(house)]})})
    for key, planet, rx in events.get("PA_TURNS", []):
        if first_key <= key <= last_key:
            word, frame = "DIRECT", text["station_direct"]
            if rx:
                word, frame = "RETROGRADE", text["station_rx"]
            dated.append({"date": key, "icons": [planet.lower()],
                          "title": planet.upper() + " TURNS " + word,
                          "text": fill(frame, {"planet": planet})})

    natal = [(p["name"], p["longitude"]) for p in placements if p["name"] in NATAL]
    span = [days[0] - 1] + list(days) + [days[-1] + 1]
    where = [table.at(noon_new_york(z)) for z in span]
    found = []
    for planet in MOVING:
        column = PLANETS.index(planet)
        for target, at in natal:
            for aspect, exact in ASPECTS:
                orbs = [abs(abs((w[column][0] - at + 180.0) % 360.0 - 180.0) - exact) for w in where]
                best = None      # one day per line-up: a slow planet can seem to touch twice
                for i in range(1, len(span) - 1):
                    if orbs[i] < MONTH_ORB and orbs[i] <= orbs[i - 1] and orbs[i] < orbs[i + 1]:
                        if best is None or orbs[i] < orbs[best]:
                            best = i
                if best is not None:
                    weight = (PLANET_WEIGHT[planet] + ASPECT_WEIGHT[aspect] +
                              NATAL_BONUS.get(target, 0))
                    found.append((-weight, orbs[best], date_key(span[best]), planet, aspect, target))
    found.sort()
    for _, _, key, planet, aspect, target in found[:SHOWN]:
        name = planet
        if planet == "Sun":
            name = "The Sun"
        words = fill(text["transit"], {"planet": name, "brings": text["planets"][planet],
                                       "natal": target, "means": text["natal"][target]})
        icons = [planet.lower(), "aspect-" + aspect]
        if target != "Rising":
            icons.append(target.lower())
        dated.append({"date": key, "icons": icons,
                      "title": (planet + " " + text["aspects"][aspect]["word"] + " your " +
                                target).upper(),
                      "text": words + " " + text["aspects"][aspect]["question"]})
    dated = [(item["date"], i, item) for i, item in zip(range(len(dated)), dated)]
    dated.sort()
    items = items + [item for _, _, item in dated]
    return {"month": "%04d-%02d" % (year, month),
            "label": MONTH_NAMES[month - 1] + " " + str(year), "items": items}


def build_months(table, events, today, placements, cusps, text, count=2):
    """This month and the next, starting from a 'YYYY-MM-DD' key."""
    year, month = int(today[0:4]), int(today[5:7])
    months = []
    for _ in range(count):
        if year > LAST_YEAR:
            break
        months.append(build_month(table, events, year, month, placements, cusps, text))
        year, month = year + month // 12, month % 12 + 1
    return months


# ---- me.txt: the details from setup, kept only on the N810

ME_KEYS = ["name", "date", "time", "latitude", "longitude", "offset"]


def read_me(path):
    """The saved details, or None if setup hasn't been finished."""
    if not os.path.exists(path):
        return None
    me = {}
    handle = open(path)
    for line in handle.read().split("\n"):
        if "=" in line:
            key, value = line.split("=", 1)
            me[key.strip()] = value.strip()
    handle.close()
    for key in ME_KEYS:
        if key not in me:
            return None
    try:
        birth_moment(me)
        float(me["latitude"])
        float(me["longitude"])
    except (ValueError, IndexError):
        return None
    return me


def write_me(path, me):
    """Write a new file, then swap it in, so a crash can't leave half a file."""
    folder = os.path.dirname(path)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    handle = open(path + ".new", "w")
    for key in ME_KEYS:
        handle.write(key + "=" + str(me[key]).replace("\n", " ") + "\n")
    handle.flush()
    os.fsync(handle.fileno())
    handle.close()
    os.rename(path + ".new", path)
