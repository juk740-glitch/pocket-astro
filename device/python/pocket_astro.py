"""Pocket Astrologer as a full-screen Python app for the Nokia N810.

Run on the N810, in X Terminal:
    python2.5 /home/user/MyDocs/pa/python/pocket_astro.py

Uses the same data and images as the HTML pages (../data and ../img).
The journal is saved in ~/.pocket-astro/journal.txt.

On first start it asks for a name, birth date, time and place
(setup_flow.py) and works out the chart on the N810 itself (sky_math.py).
Those details stay in ~/.pocket-astro/me.txt; nothing is sent anywhere.
On the Birth Chart screen, EDIT asks again with the answers filled in, and
RESET (tapped twice) erases them and starts setup blank.

To leave, tap EXIT on the Home screen, then SURE?. Hidden ways back to the
desktop, also on the Home screen: hold the middle of the wheel for 3 seconds,
or press Esc 3 times within 2 seconds. If anything goes
wrong the app closes itself, so a bug can't trap you; the reason is written
to ~/.pocket-astro/error.txt.

Python 2.5 rules: no "except X as e", no print, no str.format, no json. This
file is also valid Python 3 so it can be tested on the server.
"""

import math
import os
import re
import sys
import time
import traceback

import gobject
import gtk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import setup_flow                       # noqa: E402  (needs HERE on the path)
IMAGES = os.path.join(HERE, "..", "img")
DATA = os.path.join(HERE, "..", "data")
STORE = os.path.join(os.path.expanduser("~"), ".pocket-astro")

INK, PAPER = "#121212", "#f2f0e9"
DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]   # time.localtime order
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
HOLD_MS = 3000          # how long to hold the wheel to leave
DIAL = "chart-dial/"    # turned chart wheels, drawn by server/build_dial.py
DIAL_STEP = 5           # degrees between those pictures
WHEEL_TOP = 42          # where the turning wheel sits on the chart screen
POINTER = 0             # where the pointer is: 0 = right of the wheel, by the reading
COLUMN = 428            # left edge of the chart screen's right-hand column
KEEP_FRAMES = 4         # turned wheels kept in memory at once
FRAMES = (DIAL, "night/galaxy-", "night/globe-", "night/ring-")   # big pictures shown in turn
MAX_LETTERS = 300       # longest journal entry
PER_PAGE = 3            # journal entries shown at once
MONTH_TALL = 466        # height of the This Month screen
MONTH_TOP, MONTH_END = 72, 430   # where This Month items may go


def load_data(name):
    """Read a data file made for the HTML pages. Its values are plain lists,
    dictionaries, numbers and text, which Python can read too."""
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return {}
    handle = open(path)
    text = handle.read()
    handle.close()
    values = {}
    for key, value in re.findall(r"(?ms)^var (\w+) = (.*?);\s*$", text):
        values[key] = eval(value, {"__builtins__": {}}, {})
    return values


def short_date(key):
    return MONTHS[int(key[5:7]) - 1] + " " + key[8:10]


def today_key():
    return time.strftime("%Y-%m-%d")


def shift_day(key, days):
    moment = time.mktime((int(key[0:4]), int(key[5:7]), int(key[8:10]) + days,
                          12, 0, 0, 0, 0, -1))
    return time.strftime("%Y-%m-%d", time.localtime(moment))


def long_date(key):
    moment = time.mktime((int(key[0:4]), int(key[5:7]), int(key[8:10]), 12, 0, 0, 0, 0, -1))
    return DAYS[time.localtime(moment)[6]] + " " + short_date(key)


def wrap(text, width):
    """Break text into lines, splitting words longer than a whole line."""
    lines = []
    for part in text.split("\n"):
        line = ""
        for word in part.split(" "):
            while len(word) > width:
                if line:
                    lines.append(line)
                    line = ""
                lines.append(word[:width])
                word = word[width:]
            if line and len(line) + 1 + len(word) > width:
                lines.append(line)
                line = word
            elif line:
                line = line + " " + word
            else:
                line = word
        lines.append(line)
    return lines


class Journal:
    """Entries in a text file, one per line: date|words, newest last."""

    def __init__(self, folder):
        self.folder = folder
        self.path = os.path.join(folder, "journal.txt")

    def read(self):
        entries = []
        if os.path.exists(self.path):
            handle = open(self.path)
            for line in handle.read().split("\n"):
                if "|" in line:
                    date, words = line.split("|", 1)
                    entries.append((date, re.sub(r"\\(.)", self.unescape, words)))
            handle.close()
        return entries

    def unescape(self, match):
        if match.group(1) == "n":
            return "\n"
        return match.group(1)

    def write(self, entries):
        """Write a new file, then swap it in, so a crash can't lose entries."""
        if not os.path.isdir(self.folder):
            os.makedirs(self.folder)
        handle = open(self.path + ".new", "w")
        for date, words in entries:
            handle.write(date + "|" + words.replace("\\", "\\\\").replace("\n", "\\n") + "\n")
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        os.rename(self.path + ".new", self.path)


class App(setup_flow.Setup):
    def __init__(self, start="home"):
        self.sky = load_data("positions-data.js")
        self.sky.update(load_data("events-data.js"))
        self.birth = load_data("chart-data.js")
        self.months = load_data("month-data.js").get("PA_MONTHS", [])
        self.days = {}
        for day in self.sky.get("PA_DAYS", []):
            self.days[day["date"]] = day
        self.journal = Journal(STORE)
        self.images = {}
        self.page = "home"
        self.key = today_key()
        self.chosen = 0          # placement shown on the chart
        self.words = ""          # what is being typed in the journal
        self.status = ""
        self.first = 0           # first journal entry shown
        self.deleting = None     # entry waiting for a second tap
        self.exiting = False     # EXIT was tapped once and asks SURE?
        self.resetting = False   # RESET was tapped once and asks SURE?
        self.taps = []           # (x, y, width, height, action)
        self.escapes = []        # times Esc was pressed
        self.hold = None
        self.dial_turn = 0.0          # how far the dial is turned, in degrees
        self.settled = True      # the dial is resting on self.chosen
        self.drag = None         # [x, y, angle, turn, moved] while the dial is held
        self.spin = None         # timer that turns the dial
        self.frames = []         # turned wheels in memory, oldest first
        self.setup_init()        # uses the chart from setup instead, if there is one
        self.has_dial = self.live or self.dial_files_found()

        self.window = gtk.Window()
        self.window.set_title("Pocket Astrologer")
        self.area = gtk.DrawingArea()
        self.area.add_events(gtk.gdk.BUTTON_PRESS_MASK | gtk.gdk.BUTTON_RELEASE_MASK |
                             gtk.gdk.BUTTON_MOTION_MASK)
        self.area.connect("expose-event", self.guard(self.on_expose))
        self.area.connect("button-press-event", self.guard(self.on_press))
        self.area.connect("button-release-event", self.guard(self.on_release))
        self.area.connect("motion-notify-event", self.guard(self.on_motion))
        self.window.connect("key-press-event", self.guard(self.on_key))
        self.window.connect("destroy", self.leave)
        self.window.add(self.area)
        self.window.show_all()
        self.window.fullscreen()
        if start == "loading":
            self.start_loading()

    # ---- settings setup_flow.py reads, looked up when needed so tests can change them

    def data_folder(self):
        return DATA

    def store_folder(self):
        return STORE

    def load(self, name):
        return load_data(name)

    def today(self):
        return today_key()

    def wheel_top(self):
        return WHEEL_TOP

    def hold_ms(self):
        return HOLD_MS

    # ---- staying safe

    def guard(self, action):
        """Wrap an event handler so that any error closes the app."""
        def guarded(*args):
            try:
                return action(*args)
            except Exception:
                report_error()
                self.leave()
                return True
        return guarded

    def leave(self, *args):
        gtk.main_quit()

    # ---- drawing tools. x and y are positions on the page.

    def image(self, name):
        if name.startswith(FRAMES) and name not in self.images:
            self.frames.append(name)            # frames are big: keep only a few
            if len(self.frames) > KEEP_FRAMES:
                del self.images[self.frames.pop(0)]
        if name not in self.images:
            path = os.path.join(IMAGES, name + ".png")
            self.images[name] = None
            if os.path.exists(path):
                self.images[name] = gtk.gdk.pixbuf_new_from_file(path)
        return self.images[name]

    def put(self, name, x, y):
        picture = self.image(name)
        if picture is not None:
            self.win.draw_pixbuf(self.ink, picture, 0, 0, self.ox + x, self.oy + y,
                                 picture.get_width(), picture.get_height())

    def box(self, gc, x, y, width, height):
        self.win.draw_rectangle(gc, True, self.ox + x, self.oy + y, width, height)

    def frame(self, x, y, width, height):
        self.box(self.ink, x, y, width, 2)
        self.box(self.ink, x, y + height - 2, width, 2)
        self.box(self.ink, x, y, 2, height)
        self.box(self.ink, x + width - 2, y, 2, height)

    def letters(self, strip, first, count, cell, height, x, y, text):
        """Print text from a strip of letter images. The degree sign is last."""
        picture = self.image(strip)
        for i in range(len(text)):
            code = ord(text[i])
            if code == 176:
                code = count
            else:
                code = code - first
            if picture is not None and 0 < code <= count:
                self.win.draw_pixbuf(self.ink, picture, code * cell, 0,
                                     self.ox + x + i * cell, self.oy + y, cell, height)

    def big(self, x, y, text):
        self.letters("retro/type", 32, 64, 10, 18, x, y, text.upper())

    def small(self, x, y, text):
        self.letters("retro/type-small", 32, 95, 8, 15, x, y, text)

    def link(self, x, y, text, action):
        """An underlined word to tap, with room around it for a finger."""
        self.big(x, y, text)
        self.box(self.ink, x, y + 17, 10 * len(text), 2)
        self.tap(x - 8, y - 10, 10 * len(text) + 16, 38, action)

    def tap(self, x, y, width, height, action):
        self.taps.append((x, y, width, height, action))

    def moon(self, cx, cy, r, angle):
        """0 = New, 90 = First Quarter, 180 = Full."""
        x, y = self.ox + cx - r, self.oy + cy - r
        wide = int(round(abs(math.cos(math.radians(angle))) * r))
        self.win.draw_arc(self.ink, True, x, y, 2 * r, 2 * r, 0, 360 * 64)
        if angle < 180:
            start = 270
        else:
            start = 90
        inner = r - 3
        self.win.draw_arc(self.paper, True, x + 3, y + 3, 2 * inner, 2 * inner,
                          start * 64, 180 * 64)
        if wide > 3:
            if 90 < angle < 270:
                gc, wide = self.paper, wide - 3
            else:
                gc = self.ink
            self.win.draw_arc(gc, True, self.ox + cx - wide, y + 3, 2 * wide, 2 * inner,
                              0, 360 * 64)

    # ---- screens

    def on_expose(self, area, event):
        self.win = area.window
        self.ink = self.win.new_gc()
        self.ink.set_rgb_fg_color(gtk.gdk.color_parse(INK))
        self.paper = self.win.new_gc()
        self.paper.set_rgb_fg_color(gtk.gdk.color_parse(PAPER))
        width, height = self.win.get_size()
        tall = 396
        if self.page == "chart":
            tall = WHEEL_TOP + 398
        elif self.page == "month":
            tall = MONTH_TALL
        self.ox = max((width - 700) // 2, 0)
        self.oy = max((height - tall) // 2, 0)
        background = self.paper
        if self.page in setup_flow.SETUP_PAGES:      # the night screens use all 800x480
            self.ox, self.oy = max((width - 800) // 2, 0), max((height - 480) // 2, 0)
            self.night_colours()
            background = self.night
        self.win.draw_rectangle(background, True, 0, 0, width, height)
        self.taps = []
        getattr(self, "draw_" + self.page)()
        return True

    def go(self, page):
        self.page = page
        self.key = today_key()
        self.status = ""
        self.deleting = None
        self.exiting = False
        self.resetting = False
        self.first = 0
        self.stop_spin()
        self.stop_ticker()
        self.drag = None
        if page == "chart" and self.has_dial:
            self.dial_turn, self.settled = self.rest_turn(self.chosen), True
        self.area.queue_draw()

    def to(self, page):
        return lambda: self.go(page)

    def draw_home(self):
        self.key = today_key()
        day = self.days.get(self.key)
        self.put("retro/wheel", 0, 26)
        self.put("retro/title", 356, 4)
        for page, y in (("today", 262), ("chart", 296), ("month", 330), ("journal", 364)):
            self.put("retro/menu-" + page, 356, y)
            self.tap(350, y - 1, 300, 34, self.to(page))
        label = "EXIT"
        if self.exiting:
            label = "SURE?"
        self.link(8, 372, label, self.ask_exit)
        lines = [long_date(self.key), self.key[:4]]
        if day:
            phase = day["moon"]["phase"]
            for old, new in (("Quarter", "QTR"), ("Waxing", "WAX"), ("Waning", "WAN"),
                             ("Crescent", "CRES"), ("Gibbous", "GIB")):
                phase = phase.replace(old, new)
            lines.append(phase)
        for i in range(len(lines)):
            self.big(172 - 5 * len(lines[i]), 171 + 18 * i, lines[i])
        if not day:
            self.big(356, 98, "NO SKY DATA FOR THIS DATE.")
            self.big(356, 116, "CHECK THE N810'S CLOCK.")
            return
        self.draw_planets(day)
        news = self.news(day)
        for i in range(len(news)):
            self.big(356, 98 + 18 * i, news[i])

    def ask_exit(self):
        """EXIT on the Home screen: the first tap asks SURE?, the second leaves."""
        if self.exiting:
            self.leave()
        else:
            self.exiting = True
            self.area.queue_draw()

    def draw_planets(self, day):
        """Place planets on the wheel. If one would overlap, step inward, then
        sideways, but never into a different sign."""
        placed = []
        for index in range(len(day["planets"])):
            sign, degree, minutes, rx = day["planets"][index]
            spot = None
            for nudge in (0, 5, -5, 10, -10, 15, -15, 20, -20, 25, -25):
                for lane in (122, 98, 76):
                    at = degree + minutes / 60.0 + nudge
                    if nudge and not 2 <= at <= 28:
                        continue
                    angle = math.radians(180 + 30 * sign + at)
                    x, y = 172 + lane * math.cos(angle), 198 - lane * math.sin(angle)
                    spot = spot or (x, y)
                    if not [1 for px, py in placed if abs(px - x) < 22 and abs(py - y) < 22]:
                        spot = (x, y)
                        break
                else:
                    continue
                break
            placed.append(spot)
            self.put("retro/" + self.sky["PA_PLANET_NAMES"][index].lower(),
                     int(round(spot[0])) - 12, int(round(spot[1])) - 12)

    def news(self, day):
        lines = []
        for date, sign, degree in self.sky.get("PA_FULL_MOONS", []):
            if date >= self.key:
                lines = ["NEXT FULL MOON",
                         "  " + short_date(date) + " IN " + self.sky["PA_SIGN_NAMES"][sign], ""]
                break
        lines.append("IN RETROGRADE")
        found = False
        for index in range(len(day["planets"])):
            if day["planets"][index][3] == 1:
                found = True
                begin, end = "", ""
                for date, planet, rx in self.sky.get("PA_STATIONS", []):
                    if planet == index and rx == 1 and date <= self.key:
                        begin = short_date(date)
                    if planet == index and rx == 0 and date >= self.key and not end:
                        end = short_date(date)
                name = self.sky["PA_PLANET_NAMES"][index]
                lines.append("  " + name.ljust(9) + begin + " - " + end)
        if not found:
            lines.append("  NONE TODAY")
        return lines

    def day_by(self, days):
        def move():
            if days:
                self.key = shift_day(self.key, days)
            else:
                self.key = today_key()
            self.area.queue_draw()
        return move

    def draw_today(self):
        self.put("retro/head-today", 0, 0)
        self.big(536, 10, long_date(self.key) + " " + self.key[:4])
        self.link(8, 370, "HOME", self.to("home"))
        self.link(100, 370, "PREVIOUS DAY", self.day_by(-1))
        self.link(270, 370, "TODAY", self.day_by(0))
        self.link(370, 370, "NEXT DAY", self.day_by(1))
        day = self.days.get(self.key)
        if not day:
            self.big(230, 80, "NO PLANET DATA FOR THIS DATE.")
            return
        self.moon(97, 139, 71, day["moon"]["angle"])
        for text, y in ((day["moon"]["phase"], 226), (str(day["moon"]["lit"]) + "% LIT", 246)):
            self.big(97 - 5 * len(text), y, text)
        retro = False
        for i in range(len(day["planets"])):
            sign, degree, minutes, rx = day["planets"][i]
            name, sign = self.sky["PA_PLANET_NAMES"][i], self.sky["PA_SIGN_NAMES"][sign]
            y = 50 + 31 * i
            self.put("retro/" + name.lower(), 230, y)
            self.big(266, y + 3, name)
            self.big(356, y + 3, "%02d%s%02d'" % (degree, chr(176), minutes))
            self.put("retro/sign-" + sign.lower(), 430, y)
            self.big(466, y + 3, sign)
            if rx == 1:
                self.big(600, y + 3, "RX")
                retro = True
        if retro:
            for i, text in ((0, "RX = RETROGRADE:"), (1, "SEEMS TO MOVE"), (2, "BACKWARD")):
                self.big(8, 290 + 18 * i, text)

    def choose(self, index):
        self.chosen = index % len(self.birth["PA_CHART"]["placements"])
        self.area.queue_draw()

    def draw_chart(self):
        self.put("retro/head-chart", 0, 0)
        self.link(636, 10, "HOME", self.to("home"))
        if "PA_CHART" not in self.birth:
            self.big(10, 60, "NO CHART YET.")
            self.link(10, 96, "SET UP MY CHART", lambda: self.begin_setup(blank=True))
            return
        label = "RESET"
        if self.resetting:
            label = "SURE?"
        self.link(440, 10, label, self.reset_chart)
        self.link(540, 10, "EDIT", self.begin_setup)
        chart, text = self.birth["PA_CHART"], self.birth["PA_TEXT"]
        if self.has_dial:
            self.draw_dial()
        else:
            self.put("chart-wheel", 0, 42)
        self.big(COLUMN, 46, "CLOSEST ASPECTS")
        for i in range(len(chart["aspects"])):
            a, kind, b, degrees, minutes = chart["aspects"][i]
            x, y = COLUMN + 146 * (i // 3), 64 + 23 * (i % 3)
            self.put("retro/" + a.lower(), x, y)
            self.put("retro/aspect-" + kind, x + 24, y)
            self.put("retro/" + b.lower(), x + 48, y)
            self.big(x + 78, y + 3, "%d%s%02d" % (degrees, chr(176), minutes))
        p = chart["placements"][self.chosen]
        if self.has_dial:
            self.link(COLUMN, 142, "PREVIOUS", lambda: self.spin_to(self.chosen - 1))
            self.link(COLUMN + 110, 142, "NEXT", lambda: self.spin_to(self.chosen + 1))
        else:
            self.frame(p["x"] - 14, 42 + p["y"] - 14, 28, 28)
            self.tap(0, 42, 396, 396, None)      # the wheel: nearest symbol wins
            self.link(COLUMN, 142, "PREVIOUS", lambda: self.choose(self.chosen - 1))
            self.link(COLUMN + 110, 142, "NEXT", lambda: self.choose(self.chosen + 1))
        self.big(COLUMN, 172, p["name"] + " IN " + p["sign"])
        line = "%02d%s%02d'" % (p["degree"], chr(176), p["minutes"])
        house = "The Rising sign marks where the 1st house begins."
        if p["name"] != "Rising":
            line = line + "  HOUSE " + str(p["house"])
            house = text["houses"][str(p["house"])]
        paragraphs = [text["planets"][p["name"]], text["signs"][p["sign"]], house]
        if p["rx"] == 1:
            line = line + "  RX"
            paragraphs.append("Retrograde at birth: you may notice this energy turning inward.")
        self.big(COLUMN, 190, line)
        y = 214
        for paragraph in paragraphs:
            for part in wrap(paragraph, 34):
                self.small(COLUMN, y, part)
                y = y + 15
            y = y + 6
        self.bottom = y

    # ---- the dial: the chart wheel turns, and the placement under the pointer is read

    def dial_files_found(self):
        if "PA_CHART" not in self.birth:
            return False
        last = len(self.birth["PA_CHART"]["placements"]) - 1
        for name in ("planet-%d" % last, "turn-%03d" % (360 - DIAL_STEP)):
            if not os.path.exists(os.path.join(IMAGES, DIAL + name + ".png")):
                return False
        return True

    def angle_of(self, index):
        p = self.birth["PA_CHART"]["placements"][index]
        return math.degrees(math.atan2(p["y"] - 198, p["x"] - 198))

    def rest_turn(self, index):
        """The turn that puts a placement at the pointer, right of the wheel."""
        return (POINTER - self.angle_of(index)) % 360

    def spot(self, index):
        """Where a placement's symbol is now, on the turned wheel."""
        p = self.birth["PA_CHART"]["placements"][index]
        r = math.hypot(p["x"] - 198, p["y"] - 198)
        a = math.radians(self.angle_of(index) + self.dial_turn)
        return 198 + r * math.cos(a), WHEEL_TOP + 198 + r * math.sin(a)

    def draw_dial(self):
        if self.live:                           # worked out here: drawn, not pictures
            self.draw_live_wheel(self.settled)
            if self.settled:
                x, y = self.spot(self.chosen)
                self.frame(int(round(x)) - 14, int(round(y)) - 14, 28, 28)
        elif self.settled:
            self.put(DIAL + "planet-%d" % self.chosen, 0, WHEEL_TOP)
            x, y = self.spot(self.chosen)
            self.frame(int(round(x)) - 14, int(round(y)) - 14, 28, 28)
        else:
            step = int(round(self.dial_turn / DIAL_STEP)) * DIAL_STEP % 360
            self.put(DIAL + "turn-%03d" % step, 0, WHEEL_TOP)
        middle = self.oy + WHEEL_TOP + 198          # the pointer, aimed left at the wheel
        self.win.draw_polygon(self.ink, True, [(self.ox + 408, middle - 10),
                                               (self.ox + 408, middle + 10),
                                               (self.ox + 396, middle)])

    def nearest_to_pointer(self):
        best, found = 999, 0
        for i in range(len(self.birth["PA_CHART"]["placements"])):
            gap = abs((self.angle_of(i) + self.dial_turn - POINTER + 180) % 360 - 180)
            if gap < best:
                best, found = gap, i
        return found

    def tapped(self, x, y):
        best, found = 22, None
        for i in range(len(self.birth["PA_CHART"]["placements"])):
            sx, sy = self.spot(i)
            gap = max(abs(sx - x), abs(sy - y))
            if gap < best:
                best, found = gap, i
        return found

    def stop_spin(self):
        if self.spin is not None:
            gobject.source_remove(self.spin)
            self.spin = None

    def spin_to(self, index):
        """Turn the dial the short way round until a placement is at the pointer."""
        index = index % len(self.birth["PA_CHART"]["placements"])
        self.stop_spin()
        start, end = self.dial_turn, self.rest_turn(index)
        change = (end - start + 180) % 360 - 180
        state = {"step": 0}
        self.settled = False

        def step():
            state["step"] = state["step"] + 1
            if state["step"] >= 8:
                self.spin = None
                self.dial_turn, self.chosen, self.settled = end, index, True
                self.area.queue_draw()
                return False
            k = state["step"] / 8.0
            self.dial_turn = (start + change * (1 - (1 - k) * (1 - k))) % 360   # slows at the end
            self.area.queue_draw()
            return True
        self.spin = gobject.timeout_add(40, self.guard(step))

    def nearest_symbol(self, x, y):
        best, found = 22 * 22, None
        placements = self.birth["PA_CHART"]["placements"]
        for i in range(len(placements)):
            dx, dy = x - placements[i]["x"], y - 42 - placements[i]["y"]
            if dx * dx + dy * dy <= best:
                best, found = dx * dx + dy * dy, i
        return found

    # ---- This Month: the month's sky read against the birth chart

    def month_item_height(self, item):
        return 40 + 15 * len(wrap(item["text"], 84))

    def month_pages(self, items):
        """Where each page of items starts. The screen can't scroll, so the
        items are split into pages that fit, the same way every time."""
        starts, y = [0], MONTH_TOP
        for i in range(len(items)):
            height = self.month_item_height(items[i])
            if y + height > MONTH_END and i > starts[-1]:
                starts.append(i)
                y = MONTH_TOP
            y = y + height
        return starts

    def month_page(self, page):
        def move():
            self.first = page
            self.area.queue_draw()
        return move

    def draw_month(self):
        self.put("retro/head-month", 0, 0)
        self.link(636, 10, "HOME", self.to("home"))
        if not self.months:
            self.big(10, 51, "THE MONTH DATA FILE IS MISSING.")
            return
        month = None
        for m in self.months:
            if m["month"] == self.key[:7]:
                month = m
        if month is None:
            self.big(10, 51, "NO DATA FOR THIS MONTH.")
            self.big(10, 77, "IT COVERS " + self.months[0]["label"] + " TO " +
                     self.months[-1]["label"] + ".")
            self.big(10, 103, "CHECK THE N810'S CLOCK.")
            return
        items = month["items"]
        starts = self.month_pages(items)
        page = max(0, min(self.first, len(starts) - 1))
        end = len(items)
        if page + 1 < len(starts):
            end = starts[page + 1]
        self.big(10, 51, month["label"])
        if len(starts) > 1:
            self.big(560, 51, "PAGE %d OF %d" % (page + 1, len(starts)))
        y = MONTH_TOP
        for item in items[starts[page]:end]:
            self.box(self.ink, 10, y, 680, 1)
            for i in range(len(item["icons"])):
                self.put("retro/" + item["icons"][i], 10 + 26 * i, y + 6)
            x = 96
            if item["date"]:
                self.big(96, y + 9, short_date(item["date"]))
                x = 170
            self.big(x, y + 9, item["title"])
            line_y = y + 34
            for part in wrap(item["text"], 84):
                self.small(10, line_y, part)
                line_y = line_y + 15
            y = y + self.month_item_height(item)
        self.shown = (starts[page], end)
        if page > 0:
            self.link(10, 440, "BACK", self.month_page(page - 1))
        if page + 1 < len(starts):
            self.link(110, 440, "MORE", self.month_page(page + 1))

    def draw_journal(self):
        self.put("retro/head-journal", 0, 0)
        self.link(636, 10, "HOME", self.to("home"))
        prompt = "What are you noticing today?"
        day = self.days.get(today_key())
        if day:
            prompt = "The Moon is in %s (%s). %s" % (
                self.sky["PA_SIGN_NAMES"][day["planets"][1][0]], day["moon"]["phase"], prompt)
        self.small(10, 46, prompt)
        self.frame(8, 66, 684, 92)
        lines = wrap(self.words + "_", 82)[-5:]
        for i in range(len(lines)):
            self.small(18, 74 + 16 * i, lines[i])
        self.link(10, 166, "SAVE", self.save)
        self.small(80, 168, self.status)
        entries = self.journal.read()
        entries.reverse()
        if not self.status:
            self.small(80, 168, "Type on the keyboard. %d letters left." % (MAX_LETTERS - len(self.words)))
        for i in range(PER_PAGE):
            at = self.first + i
            if at < len(entries):
                y = 198 + 58 * i
                self.box(self.ink, 8, y - 4, 684, 1)
                self.big(10, y, entries[at][0])
                label = "DELETE"
                if self.deleting == at:
                    label = "SURE?"
                self.link(630, y, label, self.delete(at))
                parts = wrap(entries[at][1], 84)
                if len(parts) > 2:
                    parts = [parts[0], parts[1][:80] + "..."]
                for j in range(len(parts)):
                    self.small(10, y + 20 + 15 * j, parts[j])
        if self.first > 0:
            self.link(10, 374, "NEWER", self.turn(-PER_PAGE))
        if self.first + PER_PAGE < len(entries):
            self.link(110, 374, "OLDER", self.turn(PER_PAGE))

    def turn(self, step):
        def move():
            self.first = max(self.first + step, 0)
            self.deleting = None
            self.area.queue_draw()
        return move

    def save(self):
        words = self.words.strip()
        if not words:
            self.status = "Write something first."
        else:
            try:
                before = self.journal.read()
                self.journal.write(before + [(today_key(), words)])
                saved = self.journal.read() == before + [(today_key(), words)]
            except (IOError, OSError):
                saved = False
            if saved:
                self.words = ""
                self.first = 0
                self.status = "Saved."
            else:
                self.status = "Couldn't save. Your words are still in the box."
        self.deleting = None
        self.area.queue_draw()

    def delete(self, at):
        def confirm():
            if self.deleting != at:
                self.deleting = at
            else:
                entries = self.journal.read()
                del entries[len(entries) - 1 - at]
                self.deleting = None
                try:
                    self.journal.write(entries)
                    self.status = "Deleted."
                except (IOError, OSError):
                    self.status = "Couldn't delete."
                if self.first >= len(entries):
                    self.first = max(self.first - PER_PAGE, 0)
            self.area.queue_draw()
        return confirm

    # ---- taps and keys

    def on_press(self, area, event):
        if event.type != gtk.gdk.BUTTON_PRESS:      # ignore double-click repeats
            return True
        x, y = event.x - self.ox, event.y - self.oy
        if self.page in setup_flow.SETUP_PAGES:
            self.setup_press(x, y)
            return True
        if self.page == "home" and (x - 172) ** 2 + (y - 198) ** 2 < 60 ** 2:
            self.cancel_hold()
            self.hold = gobject.timeout_add(HOLD_MS, self.guard(self.held))
            return True
        if (self.page == "chart" and self.has_dial and
                (x - 198) ** 2 + (y - WHEEL_TOP - 198) ** 2 < 198 ** 2):
            self.stop_spin()
            self.drag = [x, y, math.degrees(math.atan2(y - WHEEL_TOP - 198, x - 198)), self.dial_turn, 0]
            return True
        for left, top, width, height, action in self.taps:
            if left <= x < left + width and top <= y < top + height:
                if action is not None:
                    action()
                    return True
                found = self.nearest_symbol(x, y)
                if found is not None:
                    self.choose(found)
                    return True
        return True

    def held(self):
        self.hold = None
        self.leave()
        return False

    def cancel_hold(self):
        if self.hold is not None:
            gobject.source_remove(self.hold)
            self.hold = None

    def on_motion(self, area, event):
        if self.page in setup_flow.SETUP_PAGES:
            self.setup_motion(event.x - self.ox, event.y - self.oy)
            return True
        if self.drag is None:
            return True
        x, y = event.x - self.ox, event.y - self.oy
        self.drag[4] = max(self.drag[4], abs(x - self.drag[0]), abs(y - self.drag[1]))
        if self.drag[4] > 6:
            angle = math.degrees(math.atan2(y - WHEEL_TOP - 198, x - 198))
            self.dial_turn = (self.drag[3] + angle - self.drag[2]) % 360
            self.settled = False
            self.area.queue_draw()
        return True

    def on_release(self, area, event):
        self.cancel_hold()
        if self.page in setup_flow.SETUP_PAGES:
            self.setup_release()
            return True
        if self.drag is not None:
            drag, self.drag = self.drag, None
            if drag[4] <= 6:                     # a tap: turn to the symbol tapped
                found = self.tapped(drag[0], drag[1])
                if found is not None:
                    self.spin_to(found)
            else:                                # a turn: settle on the nearest
                self.spin_to(self.nearest_to_pointer())
        return True

    def on_key(self, window, event):
        name = gtk.gdk.keyval_name(event.keyval)
        if name == "Escape":
            if self.page != "home":
                self.escapes = []
                self.go("home")
                return True
            now = time.time()
            self.escapes = [t for t in self.escapes if 0 <= now - t < 2] + [now]
            if len(self.escapes) >= 3:
                self.leave()
            return True
        if self.page in setup_flow.SETUP_PAGES:
            return self.setup_key(name, event.string)
        if self.page != "journal":
            return False
        if name == "BackSpace":
            self.words = self.words[:-1]
        elif len(self.words) >= MAX_LETTERS:
            self.status = "That's as long as an entry can be."
            self.area.queue_draw()
            return True
        elif name in ("Return", "KP_Enter"):
            self.words = self.words + "\n"
        elif event.string and len(event.string) == 1 and 32 <= ord(event.string) <= 126:
            self.words = self.words + event.string
        else:
            return False
        self.status = ""
        self.area.queue_draw()
        return True


def report_error():
    """Keep the reason for a crash where it can be read later."""
    try:
        if not os.path.isdir(STORE):
            os.makedirs(STORE)
        handle = open(os.path.join(STORE, "error.txt"), "w")
        traceback.print_exc(None, handle)
        handle.close()
    except (IOError, OSError):
        pass
    traceback.print_exc()


def main():
    try:
        App("loading")
    except Exception:
        report_error()
        sys.exit(1)
    gtk.main()


if __name__ == "__main__":
    main()
