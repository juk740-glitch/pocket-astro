"""First-run setup for the Python app, and the chart wheel it draws.

The screens, in a starry-night look:
    loading  an ASCII galaxy turns while the app starts
    name     WHAT IS YOUR NAME?
    date     turn the dial to the birth year, then month, then day
    time     turn it to the hour, then the minute (5 at a time), or I DON'T KNOW
    place    type latitude and longitude; the Earth turns and a pin drops
    zone     turn the dial to the clock's offset from Greenwich at the birth
    check    everything once more, then OPEN MY CHART

Turning the dial: every 15 degrees of finger movement is one click.
Clockwise is earlier, anticlockwise is later. The arrow keys work too (Right
and Down are earlier) and Enter moves on.

Nothing leaves the N810. The chart is worked out here by sky_math.py, and
the details are kept only in ~/.pocket-astro/me.txt.

App (pocket_astro.py) mixes this class in; it uses App's drawing tools.
Python 2.5 rules, as in pocket_astro.py.
"""

import math
import os
import re
import time

import gobject
import gtk

import sky_math

SETUP_PAGES = ["loading", "name", "date", "time", "place", "zone", "check"]
NIGHT_INK, NIGHT_SKY = "#ededed", "#0d0f16"
GALAXY_FRAMES = 36
LOADING_MS = 2200        # the galaxy shows at least this long
CLICK = 15               # degrees of turning per click
RING = 344               # the night wheel picture's size
RING_X, RING_Y = 228, 76  # where it sits, so its middle is (400, 248)
GLOBE_R, GLOBE_SIZE = 150, 312
GLOBE_X, GLOBE_Y = 244, 54
GLOBE_LATS = [-60, -40, -20, 0, 20, 40, 60]
STEPS = {"date": ["year", "month", "day", "confirm"],
         "time": ["hour", "minute", "confirm"],
         "place": ["type", "confirm"],
         "zone": ["offset", "confirm"]}
PROMPTS = {"year": "TURN TO YOUR BIRTH YEAR", "month": "NOW THE MONTH",
           "day": "NOW THE DAY", "hour": "TURN TO THE HOUR YOU WERE BORN",
           "minute": "NOW THE MINUTE", "offset": "TURN TO YOUR BIRTH TIME ZONE"}
QUESTIONS = {"date": "IS THIS YOUR BIRTH DATE?", "time": "IS THIS YOUR BIRTH TIME?",
             "place": "IS THIS WHERE YOU WERE BORN?", "zone": "IS THIS THE TIME ZONE?"}
MAX_NAME = 20
MAX_PLACE = 30
WHEEL_C = 198            # middle of the chart wheel, in its own pixels
OUTER, INNER = 160, 50


def parse_place(text):
    """(latitude, longitude) from '40.71, -74.01' or '40.71 N 74.01 W', or None."""
    found = re.findall(r"([-+]?\d+(?:\.\d+)?)\s*([NnSsEeWw]?)", text)
    left = re.sub(r"[-+]?\d+(?:\.\d+)?\s*[NnSsEeWw]?", "", text)
    if len(found) != 2 or re.search(r"[^\s,;/]", left):
        return None
    values = []
    for number, letter in found:
        value = float(number)
        letter = letter.upper()
        if letter in ("S", "W"):
            if value < 0:
                return None
            value = -value
        values.append((value, letter))
    (lat, a), (lon, b) = values
    if a in ("E", "W") or b in ("N", "S"):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def place_words(lat, lon):
    ns, ew = "N", "E"
    if lat < 0:
        ns = "S"
    if lon < 0:
        ew = "W"
    return "%.2f %s  %.2f %s" % (abs(lat), ns, abs(lon), ew)


def zone_words(minutes):
    sign = "+"
    if minutes < 0:
        sign = "-"
    return "UTC%s%02d:%02d" % (sign, abs(minutes) // 60, abs(minutes) % 60)


def guess_zone(lon):
    """A first guess at the clock's offset: 15 degrees of longitude per hour."""
    return int(round(lon / 15.0)) * 60


class Setup:
    """Mixed into App. Keeps its own state in self.form and self.step."""

    # ---- starting up

    def setup_init(self):
        self.table = sky_math.Table(os.path.join(self.data_folder(), "sky-1950.bin"))
        self.setup_text = self.load("setup-data.js")
        self.me_path = os.path.join(self.store_folder(), "me.txt")
        self.live = False            # the chart was worked out here, from me.txt
        self.form = {}
        self.step = ""
        self.galaxy = 0
        self.started = time.time()
        self.ticker = None
        self.drag_click = None       # [last angle, leftover degrees] while turning
        self.ring_turn = 0
        self.globe_at = [3, 0]       # globe picture shown: latitude row, longitude
        self.pin = None
        self.setup_status = ""
        self.load_me()

    def load_me(self):
        """Work out the chart from me.txt, if setup was finished before."""
        me = sky_math.read_me(self.me_path)
        if me is None or not self.table.found() or "PA_TEXT" not in self.setup_text:
            return False
        placements, cusps = sky_math.build_chart(self.table, me)
        sky_math.add_spots(placements, cusps)
        self.birth = {"PA_CHART": {"name": me["name"], "placements": placements,
                                   "aspects": sky_math.closest_aspects(placements),
                                   "cusps": cusps},
                      "PA_TEXT": self.setup_text["PA_TEXT"]}
        self.months = sky_math.build_months(self.table, self.setup_text, self.today(),
                                            placements, cusps,
                                            self.setup_text["PA_MONTH_TEXT"])
        self.me = me
        self.live = True
        self.chosen = 0
        return True

    def start_loading(self):
        self.page = "loading"
        self.started = time.time()
        self.stop_ticker()
        self.ticker = gobject.timeout_add(100, self.guard(self.loading_tick))

    def loading_tick(self):
        self.galaxy = (self.galaxy + 1) % GALAXY_FRAMES
        if time.time() - self.started >= LOADING_MS / 1000.0:
            self.ticker = None
            if self.live:
                self.go("home")
            else:
                self.begin_setup()
            return False
        self.area.queue_draw()
        return True

    def stop_ticker(self):
        if self.ticker is not None:
            gobject.source_remove(self.ticker)
            self.ticker = None

    def reset_chart(self):
        """RESET on the Birth Chart screen: the first tap asks SURE?, the
        second erases the saved details and starts again with blank answers."""
        if not self.resetting:
            self.resetting = True
            self.area.queue_draw()
            return
        try:
            if os.path.exists(self.me_path):
                os.remove(self.me_path)
        except (IOError, OSError):
            pass
        self.birth, self.months, self.live, self.me = {}, [], False, None
        self.has_dial, self.chosen = False, 0
        self.begin_setup(blank=True)

    def begin_setup(self, blank=False):
        """Start the questions, from the saved details unless blank."""
        today = self.today()
        now = time.localtime()
        last = min(int(today[0:4]), sky_math.LAST_YEAR)
        form = {"name": "", "year": last, "month": int(today[5:7]), "day": int(today[8:10]),
                "hour": now[3], "minute": now[4] // 5 * 5, "lat": None, "lon": None,
                "place": "", "offset": 0, "zone_set": False, "last_year": last}
        me = None
        if not blank:
            me = sky_math.read_me(self.me_path)
        if me is not None:
            form.update({"name": me["name"], "year": int(me["date"][0:4]),
                         "month": int(me["date"][5:7]), "day": int(me["date"][8:10]),
                         "hour": int(me["time"][0:2]), "minute": int(me["time"][3:5]),
                         "lat": float(me["latitude"]), "lon": float(me["longitude"]),
                         "offset": int(me["offset"]), "zone_set": True})
            form["place"] = "%s, %s" % (me["latitude"], me["longitude"])
        self.form = form
        self.ring_turn = 0
        self.setup_go("name")

    def setup_go(self, page, step=None):
        self.stop_ticker()
        self.page = page
        self.step = step or STEPS.get(page, [""])[0]
        self.setup_status = ""
        self.drag_click = None
        self.area.queue_draw()

    # ---- night drawing tools: light ink on the night sky

    def night_colours(self):
        self.star = self.win.new_gc()
        self.star.set_rgb_fg_color(gtk.gdk.color_parse(NIGHT_INK))
        self.night = self.win.new_gc()
        self.night.set_rgb_fg_color(gtk.gdk.color_parse(NIGHT_SKY))

    def night_big(self, x, y, text):
        self.letters("night/type", 32, 64, 10, 18, x, y, text.upper())

    def night_small(self, x, y, text):
        self.letters("night/type-small", 32, 95, 8, 15, x, y, text)

    def night_centred(self, y, text, cx=400):
        self.night_big(cx - 5 * len(text), y, text)

    def night_link(self, x, y, text, action):
        self.night_big(x, y, text)
        self.box(self.star, x, y + 17, 10 * len(text), 2)
        self.tap(x - 8, y - 10, 10 * len(text) + 16, 38, action)

    def night_frame(self, x, y, width, height):
        for left, top, w, h in ((x, y, width, 2), (x, y + height - 2, width, 2),
                                (x, y, 2, height), (x + width - 2, y, 2, height)):
            self.box(self.star, left, top, w, h)

    def draw_night_sky(self):
        self.night_colours()
        self.put("night/sky", 0, 0)

    # ---- the screens

    def draw_loading(self):
        self.draw_night_sky()
        self.put("night/galaxy-%02d" % self.galaxy, 0, 60)
        self.night_centred(430, "LOADING THE SKY...")

    def draw_name(self):
        self.draw_night_sky()
        self.night_centred(186, "WHAT IS YOUR NAME?")
        self.box(self.night, 200, 214, 400, 44)
        self.night_frame(200, 214, 400, 44)
        self.night_big(214, 227, self.form["name"] + "_")
        if self.setup_status:
            self.night_centred(280, self.setup_status)

    def bracket(self, step, text):
        if self.step == step:
            return "[" + text + "]"
        return text

    def date_line(self):
        f = self.form
        return " ".join([self.bracket("year", "%04d" % f["year"]),
                         self.bracket("month", "%02d" % f["month"]),
                         self.bracket("day", "%02d" % f["day"])])

    def time_line(self):
        f = self.form
        return self.bracket("hour", "%02d" % f["hour"]) + ":" + self.bracket("minute", "%02d" % f["minute"])

    def draw_ring(self):
        """The night wheel, turned, with the planets where they were at the chosen moment."""
        self.put("night/ring-%03d" % (self.ring_turn % 360), RING_X, RING_Y)
        if not self.table.found():
            return
        f = self.form
        z = sky_math.days_from_civil(f["year"], f["month"], f["day"])
        moment = z + (f["hour"] * 60 + f["minute"] - f["offset"]) / 1440.0
        where = self.table.at(moment)
        cx, cy = RING_X + RING // 2, RING_Y + RING // 2
        placed = []
        for i in range(len(where)):
            angle = math.radians(180 + where[i][0] - self.ring_turn)
            for lane in (122, 98, 76):
                x, y = cx + lane * math.cos(angle), cy - lane * math.sin(angle)
                if not [1 for px, py in placed if abs(px - x) < 22 and abs(py - y) < 22]:
                    break
            placed.append((x, y))
            self.put("night/" + sky_math.PLANETS[i].lower(), int(round(x)) - 12, int(round(y)) - 12)

    def draw_dial_page(self, lines):
        self.draw_night_sky()
        self.draw_ring()
        cx, cy = RING_X + RING // 2, RING_Y + RING // 2
        top = cy - 9 * len(lines)
        for i in range(len(lines)):
            self.night_centred(top + 18 * i, lines[i], cx)
        if self.step == "confirm":
            self.night_big(24, 20, QUESTIONS[self.page])
            self.night_link(24, 440, "CHANGE", lambda: self.setup_go(self.page))
            self.night_link(720, 440, "YES", self.setup_next)
        else:
            self.night_big(24, 20, PROMPTS[self.step])
            if self.page != "zone":
                self.night_small(24, 44, "Turn the wheel: clockwise goes back, anticlockwise forward.")
            self.night_link(24, 440, "BACK", self.setup_back)
            self.night_link(720, 440, "NEXT", self.setup_next)
        if self.setup_status:
            self.night_centred(410, self.setup_status)

    def draw_date(self):
        self.draw_dial_page([self.date_line()])

    def draw_time(self):
        self.draw_dial_page([self.date_line(), self.time_line()])
        if self.step != "confirm":
            self.night_link(340, 440, "I DON'T KNOW", self.unknown_time)

    def draw_zone(self):
        f = self.form
        self.draw_dial_page([self.date_line(), self.time_line(),
                             self.bracket("offset", zone_words(f["offset"]))])
        if self.step != "confirm":
            self.night_small(24, 44, "Our guess from the map is %s." % zone_words(guess_zone(f["lon"])))
            self.night_small(24, 60, "Turn one click later if clocks were on summer time.")

    def draw_place(self):
        self.draw_night_sky()
        lat_row, lon = self.globe_at
        self.put("night/globe-%d-%03d" % (lat_row, lon), GLOBE_X, GLOBE_Y)
        if self.pin is not None:
            self.draw_pin()
        if self.step == "confirm":
            self.night_big(24, 20, QUESTIONS["place"])
            self.night_centred(386, place_words(self.form["lat"], self.form["lon"]))
            self.night_link(24, 440, "CHANGE", lambda: self.setup_go("place"))
            self.night_link(720, 440, "YES", self.setup_next)
            return
        self.night_big(24, 20, "WHERE WERE YOU BORN?")
        self.night_small(24, 44, "Type latitude and longitude, then press Enter.")
        self.night_small(24, 60, "For example: 40.71 N, 74.01 W  or  40.71, -74.01")
        self.box(self.night, 200, 376, 400, 44)
        self.night_frame(200, 376, 400, 44)
        self.night_big(214, 389, self.form["place"] + "_")
        self.night_link(24, 440, "BACK", self.setup_back)
        if self.setup_status:
            self.night_centred(430, self.setup_status)

    def draw_check(self):
        self.draw_night_sky()
        f = self.form
        self.night_big(24, 20, "IS THIS ALL RIGHT?")
        rows = [("NAME", f["name"]),
                ("BORN", "%04d %02d %02d  %02d:%02d" % (f["year"], f["month"], f["day"],
                                                         f["hour"], f["minute"])),
                ("TIME ZONE", zone_words(f["offset"])),
                ("PLACE", place_words(f["lat"], f["lon"]))]
        for i in range(len(rows)):
            self.night_big(120, 130 + 40 * i, rows[i][0])
            self.night_big(260, 130 + 40 * i, rows[i][1])
        self.night_small(120, 310, "Your chart is worked out on this N810. Nothing is sent anywhere.")
        self.night_link(24, 440, "CHANGE", lambda: self.setup_go("name"))
        self.night_link(630, 440, "OPEN MY CHART", self.finish_setup)
        if self.setup_status:
            self.night_centred(400, self.setup_status)

    # ---- moving through the questions

    def setup_next(self):
        if self.page == "check":            # Enter here means OPEN MY CHART
            self.finish_setup()
            return
        if self.page not in STEPS and self.page != "name":
            return                          # the galaxy finishes on its own
        f = self.form
        steps = STEPS[self.page] if self.page in STEPS else [""]
        if self.page == "name":
            if not f["name"].strip():
                self.setup_status = "TYPE A NAME FIRST"
                self.area.queue_draw()
                return
            f["name"] = f["name"].strip()
            self.setup_go("date")
            return
        if self.page == "date" and self.step == "day" and self.in_future():
            self.setup_status = "THAT DAY HASN'T HAPPENED YET"
            self.area.queue_draw()
            return
        if self.page == "place" and self.step == "type":
            self.enter_place()
            return
        at = steps.index(self.step)
        if at + 1 < len(steps):
            self.step = steps[at + 1]
            self.setup_status = ""
            self.area.queue_draw()
            return
        following = {"date": "time", "time": "place", "place": "zone", "zone": "check"}
        page = following.get(self.page)
        if page is None:
            return
        if page == "zone" and not f["zone_set"]:
            f["offset"] = guess_zone(f["lon"])
            f["zone_set"] = True
        self.setup_go(page)

    def setup_back(self):
        steps = STEPS.get(self.page, [""])
        at = steps.index(self.step)
        if at > 0:
            self.step = steps[at - 1]
            self.setup_status = ""
            self.area.queue_draw()
            return
        before = {"date": "name", "time": "date", "place": "time", "zone": "place"}
        page = before.get(self.page)
        if page is None:
            return
        last = STEPS.get(page, [""])
        self.setup_go(page, last[max(len(last) - 2, 0)])

    def unknown_time(self):
        self.form["hour"], self.form["minute"] = 12, 0
        self.step = "confirm"
        self.setup_status = ""
        self.area.queue_draw()

    def in_future(self):
        f = self.form
        return "%04d-%02d-%02d" % (f["year"], f["month"], f["day"]) > self.today()

    def turn_value(self, clicks):
        """One click per 15 degrees: negative clicks are earlier."""
        f = self.form
        step = self.step
        if step == "year":
            f["year"] = max(sky_math.FIRST_YEAR, min(f["last_year"], f["year"] + clicks))
        elif step == "month":
            f["month"] = (f["month"] - 1 + clicks) % 12 + 1
        elif step == "day":
            f["day"] = (f["day"] - 1 + clicks) % sky_math.month_length(f["year"], f["month"]) + 1
        elif step == "hour":
            f["hour"] = (f["hour"] + clicks) % 24
        elif step == "minute":
            f["minute"] = (f["minute"] + 5 * clicks) % 60
        elif step == "offset":
            f["offset"] = max(-12 * 60, min(14 * 60, f["offset"] + 30 * clicks))
        else:
            return
        f["day"] = min(f["day"], sky_math.month_length(f["year"], f["month"]))
        self.ring_turn = (self.ring_turn - CLICK * clicks) % 360
        self.setup_status = ""
        self.area.queue_draw()

    # ---- the place: the Earth turns to it and a pin drops

    def enter_place(self):
        found = parse_place(self.form["place"])
        if found is None:
            self.setup_status = "TRY LIKE THIS: 40.71 N, 74.01 W"
            self.area.queue_draw()
            return
        lat, lon = found
        if self.form["lat"] != lat or self.form["lon"] != lon:
            self.form["zone_set"] = False
        self.form["lat"], self.form["lon"] = lat, lon
        self.setup_status = ""
        self.pin = None
        target_row = min(range(len(GLOBE_LATS)), key=lambda i: abs(GLOBE_LATS[i] - lat))
        target_lon = int(round(lon / 10.0)) * 10 % 360

        def spin():
            row, at = self.globe_at
            if row != target_row:
                row = row + (target_row > row) - (target_row < row)
            gap = (target_lon - at + 180) % 360 - 180
            if gap:
                at = (at + 30 * (gap > 0) - 30 * (gap < 0)) % 360
                if abs(gap) < 30:
                    at = target_lon
            self.globe_at = [row, at]
            if row == target_row and at == target_lon:
                self.ticker = None
                self.pin = (lat, lon)
                self.step = "confirm"
                self.area.queue_draw()
                return False
            self.area.queue_draw()
            return True
        self.stop_ticker()
        self.ticker = gobject.timeout_add(60, self.guard(spin))

    def pin_spot(self, lat, lon):
        """Where a place shows on the globe picture now shown, or None if behind it."""
        row, at = self.globe_at
        p0, l0 = math.radians(GLOBE_LATS[row]), math.radians(at)
        p, l = math.radians(lat), math.radians(lon)
        if math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(l - l0) < 0:
            return None
        x = GLOBE_R * math.cos(p) * math.sin(l - l0)
        y = GLOBE_R * (math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(l - l0))
        middle = GLOBE_SIZE // 2
        return GLOBE_X + middle + x, GLOBE_Y + middle - y

    def draw_pin(self):
        spot = self.pin_spot(self.pin[0], self.pin[1])
        if spot is None:
            return
        x, y = int(round(spot[0])), int(round(spot[1]))
        self.box(self.night, x - 3, y - 27, 6, 26)          # a dark edge so it shows on land
        self.box(self.star, x - 1, y - 25, 2, 24)
        self.win.draw_arc(self.night, True, self.ox + x - 9, self.oy + y - 37, 18, 18, 0, 360 * 64)
        self.win.draw_arc(self.star, True, self.ox + x - 7, self.oy + y - 35, 14, 14, 0, 360 * 64)

    # ---- the end: work out the chart and keep the details

    def finish_setup(self):
        f = self.form
        me = {"name": f["name"], "date": "%04d-%02d-%02d" % (f["year"], f["month"], f["day"]),
              "time": "%02d:%02d" % (f["hour"], f["minute"]),
              "latitude": "%.4f" % f["lat"], "longitude": "%.4f" % f["lon"],
              "offset": str(f["offset"])}
        try:
            sky_math.write_me(self.me_path, me)
            saved = sky_math.read_me(self.me_path) == me
        except (IOError, OSError):
            saved = False
        if not saved or not self.load_me():
            self.setup_status = "COULDN'T SAVE. CHECK THE N810 ISN'T FULL."
            self.area.queue_draw()
            return
        self.has_dial = True
        self.go("home")

    # ---- taps, turns and keys on the setup screens

    def ring_middle(self):
        return RING_X + RING // 2, RING_Y + RING // 2

    def setup_press(self, x, y):
        if self.page in ("date", "time", "zone"):
            cx, cy = self.ring_middle()
            distance = math.hypot(x - cx, y - cy)
            if distance < 60:
                self.start_hold()
            if distance < RING // 2 and self.step != "confirm":
                self.drag_click = [math.degrees(math.atan2(y - cy, x - cx)), 0.0, x, y]
                return
        if self.page == "place":
            middle = GLOBE_SIZE // 2
            if math.hypot(x - GLOBE_X - middle, y - GLOBE_Y - middle) < 60:
                self.start_hold()
        for left, top, width, height, action in self.taps:
            if left <= x < left + width and top <= y < top + height and action is not None:
                action()
                return

    def setup_motion(self, x, y):
        if self.drag_click is None:
            return
        if max(abs(x - self.drag_click[2]), abs(y - self.drag_click[3])) > 6:
            self.cancel_hold()
        cx, cy = self.ring_middle()
        angle = math.degrees(math.atan2(y - cy, x - cx))
        self.drag_click[1] += (angle - self.drag_click[0] + 180) % 360 - 180
        self.drag_click[0] = angle
        clicks = 0
        while self.drag_click[1] >= CLICK:          # clockwise on screen: earlier
            self.drag_click[1] -= CLICK
            clicks -= 1
        while self.drag_click[1] <= -CLICK:
            self.drag_click[1] += CLICK
            clicks += 1
        if clicks:
            self.turn_value(clicks)

    def setup_release(self):
        self.drag_click = None

    def start_hold(self):
        self.cancel_hold()
        self.hold = gobject.timeout_add(self.hold_ms(), self.guard(self.held))

    def setup_key(self, name, string):
        f = self.form
        if name in ("Return", "KP_Enter"):
            self.setup_next()
            return True
        if self.page == "name" or (self.page == "place" and self.step == "type"):
            field, longest = "name", MAX_NAME
            if self.page == "place":
                field, longest = "place", MAX_PLACE
            if name == "BackSpace":
                f[field] = f[field][:-1]
            elif string and len(string) == 1 and 32 <= ord(string) <= 126 and len(f[field]) < longest:
                f[field] = f[field] + string
            else:
                return False
            self.setup_status = ""
            self.area.queue_draw()
            return True
        if name in ("Left", "Up"):
            self.turn_value(1)
            return True
        if name in ("Right", "Down"):
            self.turn_value(-1)
            return True
        return False

    # ---- the chart wheel, drawn here for a chart worked out on the N810

    def wheel_point(self, radius, angle):
        """A point on the turned chart wheel, in page pixels. angle: degrees
        anticlockwise from the left, as on a printed chart."""
        a = math.radians(-angle + self.dial_turn)
        return (WHEEL_C + radius * math.cos(a), self.wheel_top() + WHEEL_C + radius * math.sin(a))

    def scaled(self, name, size):
        key = name + "@" + str(size)
        if key not in self.images:
            picture = self.image(name)
            self.images[key] = None
            if picture is not None:
                self.images[key] = picture.scale_simple(size, size, gtk.gdk.INTERP_BILINEAR)
        return self.images[key]

    def put_middle(self, name, size, x, y):
        picture = self.scaled(name, size)
        if picture is not None:
            self.win.draw_pixbuf(self.ink, picture, 0, 0, self.ox + int(round(x)) - size // 2,
                                 self.oy + int(round(y)) - size // 2, size, size)

    def small_middle(self, x, y, text):
        self.small(int(round(x)) - 4 * len(text), int(round(y)) - 7, text)

    def draw_live_wheel(self, detail):
        chart = self.birth["PA_CHART"]
        top = self.wheel_top()
        thin, thick = self.win.new_gc(), self.win.new_gc()
        for gc, width in ((thin, 1), (thick, 3)):
            gc.set_rgb_fg_color(gtk.gdk.color_parse("#121212"))
            gc.set_line_attributes(width, gtk.gdk.LINE_SOLID, gtk.gdk.CAP_BUTT, gtk.gdk.JOIN_MITER)
        for radius, gc in ((OUTER, thick), (OUTER - 1, thin), (INNER, thick)):
            self.win.draw_arc(gc, False, self.ox + WHEEL_C - radius, self.oy + top + WHEEL_C - radius,
                              2 * radius, 2 * radius, 0, 360 * 64)
        for i in range(12):
            gc = thin
            if i % 3 == 0:
                gc = thick
            x1, y1 = self.wheel_point(INNER, 180 + 30 * i)
            x2, y2 = self.wheel_point(OUTER, 180 + 30 * i)
            self.win.draw_line(gc, self.ox + int(round(x1)), self.oy + int(round(y1)),
                               self.ox + int(round(x2)), self.oy + int(round(y2)))
        cusps = chart["cusps"]
        for i in range(12):
            angle = 180 + 30 * i
            if detail:
                x, y = self.wheel_point(OUTER + 20, angle)
                sign = sky_math.SIGNS[int(cusps[i] // 30) % 12]
                self.put_middle("retro/sign-" + sign.lower(), 17, x, y)
                x, y = self.wheel_point(OUTER + 20, angle - 7)
                self.small_middle(x, y, "%02d" % int(cusps[i] % 30))
            x, y = self.wheel_point(INNER + 9, angle + 15)
            self.small_middle(x, y, str(i + 1))
        for p in chart["placements"]:
            if p["name"] == "Rising":
                continue
            x, y = self.wheel_point(p["radius"], p["angle"])
            self.put_middle("retro/" + p["name"].lower(), 22, x, y)
            if detail and not p["crowded"]:
                x, y = self.wheel_point(120, p["angle"])
                self.small_middle(x, y, "%02d" % p["degree"])
                x, y = self.wheel_point(98, p["angle"])
                self.put_middle("retro/sign-" + p["sign"].lower(), 16, x, y)
                if p["rx"]:
                    x, y = self.wheel_point(80, p["angle"])
                    self.small_middle(x, y, "R")
        lines = [chart["name"].upper()[:9], "TROPICAL", "PLACIDUS"]
        for i in range(len(lines)):
            self.small_middle(WHEEL_C, top + WHEEL_C - 18 + 18 * i, lines[i])
