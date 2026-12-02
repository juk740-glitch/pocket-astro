# Pocket Astrologer

**Your portable astrologer, on a 2007 Nokia N810.**

Pocket Astrologer shows your birth chart alongside where the planets are right now, on a handheld that came out the same year as the first iPhone. It works with no network. Everything it needs is computed ahead of time and copied onto the device. Open it and ask: how do you fit into the cosmos?

<!-- PHOTO: the N810 showing the Home screen -->

```
POCKET ASTROLOGER
WED DEC 02 2026                 WANING CRESCENT

NEXT FULL MOON
  DEC 23 IN CANCER

IN RETROGRADE
  SATURN   JUL 26 - DEC 10
  URANUS   SEP 10 - FEB 08
  NEPTUNE  JUL 07 - DEC 12

  Today's Sky
  Birth Chart
  Journal
```

That is the Home screen's text column for the day of the demo, with real positions. Beside it sits a wheel of the zodiac with each planet in its place.

## It looks like a 1980s chart printout

Astrology charts used to come off dot-matrix printers: black ink, a typewriter face, a wheel ruled by hand. Pocket Astrologer uses that look instead of a glossy app style, and it reads clearly on the N810's small screen.

The N810's fonts only have three astrology symbols (☉ ♂ ♀), so every letter and symbol is a small image drawn on the server. Pages "print" text one letter at a time from a strip of typewriter characters, so the typeface is the same on any device.

There are four screens:

- **Home:** today's sky wheel, the next full moon, which planets are retrograde, and the menu.
- **Today's Sky:** each planet's sign and degree, the Moon's phase, and Previous and Next to step through the days.
- **Birth Chart:** a wheel you can tap. Tap a planet to read what its sign and house might mean, and see the closest aspects.
- **Journal:** short reflections saved on the device, with a prompt that names where the Moon is today.

<!-- PHOTO: the Birth Chart wheel next to a vintage printed chart -->

## The server does the astronomy, the N810 just shows it

The N810 has a 400 MHz processor and 128 MB of memory. **Planet positions, moon phases and birth charts are all calculated on a cloud server** with Swiss Ephemeris. The server writes them out as small data files and images, and those get copied to the device.

So the N810 never waits on a network or does heavy maths. Its data covers about eight weeks at a time, and refreshing it is one server command and one copy.

## The words invite reflection

Placement descriptions use phrases like "you may notice…" and never "you will…". A chart here is a prompt for thinking about yourself, not a forecast. The journal picks up the same thread: it asks what you're noticing today, not what the stars have decided.

Uses the tropical zodiac and Placidus houses.

## Running it

On the server (Ubuntu 24.04, arm64), install once:

```bash
sudo apt install build-essential python3.12-dev python3.12-venv fonts-dejavu-core
cd server
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Build the data and images:

```bash
.venv/bin/python3 build_device_data.py   # planet positions, 8 weeks from today
.venv/bin/python3 build_events.py        # full moons and retrograde dates
.venv/bin/python3 make_symbols.py        # planet and sign symbols
.venv/bin/python3 make_retro.py          # the printed-chart images and type
.venv/bin/python3 build_chart.py         # the birth chart (needs data/private/demo-chart.txt)
```

The birth chart reads `key=value` lines from `data/private/demo-chart.txt`, which never leaves the server's private folder:

| Key | Example (made up) |
|---|---|
| `name` | `Example Person` |
| `date` | `1999-04-01` |
| `time` | `08:15` |
| `timezone` | `America/New_York` |
| `latitude` | `40.71` |
| `longitude` | `-74.01` |

## On the N810

The cloud server can't reach the N810, so files go server → laptop → N810:

```bash
scp -O -r -o HostKeyAlgorithms=+ssh-rsa -o KexAlgorithms=+diffie-hellman-group14-sha1 device root@<n810-address>:/home/user/MyDocs/pocket-astro
```

Then open `file:///home/user/MyDocs/pocket-astro/index.html` in the built-in browser.

The browser is a pre-release Gecko 1.9 from 2008, tested in [`device/feature-test.html`](device/feature-test.html). It has no JSON reader, no SVG, no text on canvas and no localStorage. **So the data files are plain JavaScript that sets one variable each, and journal entries are saved in cookies.** The N810's SSH dates from 2007, which is why `scp` needs `-O` and the two `-o` options. All the results are in [`docs/device-test-results.md`](docs/device-test-results.md).

## How it is put together

| File | What it does |
|---|---|
| [`server/positions.py`](server/positions.py) | Where each planet is at a moment, and whether it's retrograde |
| [`server/build_device_data.py`](server/build_device_data.py) | Writes daily positions and moon phases for the device |
| [`server/build_events.py`](server/build_events.py) | Writes upcoming full moons and retrograde dates |
| [`server/build_chart.py`](server/build_chart.py) | Calculates a birth chart: signs, houses, closest aspects |
| [`server/draw_chart.py`](server/draw_chart.py) | Draws the birth chart wheel |
| [`server/make_retro.py`](server/make_retro.py) | Draws the black-ink images and the typewriter type |
| [`device/index.html`](device/index.html) | Home |
| [`device/today.html`](device/today.html) | Today's Sky |
| [`device/chart.html`](device/chart.html) | Birth Chart |
| [`device/journal.html`](device/journal.html) | Journal |
| [`device/retro.js`](device/retro.js) | Shared code that "prints" text and finds today's data |
| [`data/reference.json`](data/reference.json) | Descriptions of signs, planets, houses and aspects |

Built in plain HTML and 2007-era JavaScript (`var` and `function` only), with no frameworks and no build step.

## Status

- [x] 1. Test what the N810's browser can do
- [x] 2. Calculate planet positions and birth charts on the server
- [x] 3. Today's Sky, with the Moon's phase and retrogrades
- [x] 4. Birth Chart, with a tappable wheel and aspects
- [x] 5. Journal
- [x] 6. The printed-chart redesign
- [ ] 7. Demo on the N810 (December 2, 2026)
- [ ] 8. A native Python app that the N810 starts into, with a hidden way back to the Nokia desktop
- [ ] 9. A resource hub explaining houses and aspects
- [ ] 10. Enter birth details on the device itself

Python 2.5 with GTK arrived on the N810 the night before the demo, so the demo runs in the browser and the Python app comes next. Known gaps: the data covers about eight weeks and needs refreshing, and the browser journal holds about 15 entries before cookies run out.

## License

Pocket Astrologer uses [Swiss Ephemeris](https://www.astro.com/swisseph/) through pyswisseph to calculate planet positions. Swiss Ephemeris is offered under the AGPL or a paid license, so this project is under the **GNU Affero General Public License v3.0**. Anyone can use, change and share it, and anyone who builds on it must share their changes the same way.

Birth details are personal: a chart can reveal someone's birthday, birth time and birthplace. Real ones stay in `data/private/` and never enter the repo. Every example and test uses made-up people.

## More

[`docs/device-test-results.md`](docs/device-test-results.md) — what the N810 can do · [`AGENTS.md`](AGENTS.md) — rules for AI assistants working on the project

---

Made by **juk740-glitch** for PSAM 5600, Parsons School of Design, Fall 2026.
Built with help from **Claude Opus 5.5** (Anthropic), credited in each commit it helped write.
