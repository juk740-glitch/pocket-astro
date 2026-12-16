# Pocket Astrologer

**An offline astrologer for the 2007 Nokia N810. It works out your birth chart on the device itself.**

Pocket Astrologer is a full-screen app for a handheld from the same year as the first iPhone. It has a 400 MHz processor and 128 MB of memory. Tell it your name, birth date, time and place, and it works out your chart right there: planets, signs, houses and aspects. Then it shows where the sky is today and what this month's movements might stir up for you. It never goes online, and your birth details never leave the device.

| | |
|---|---|
| ![The Home screen: today's sky wheel, the next full moon, planets in retrograde, and the menu](docs/img/home.png) | ![The Birth Chart screen: a printed-style wheel with the closest aspects and a reading for the Sun](docs/img/birth-chart.png) |
| **Home:** today's sky, the next full moon, what's retrograde | **Birth Chart:** turn the wheel like a dial to read each placement |

<!-- PHOTO: the N810 in hand, showing the Birth Chart -->

*The screens shown here come from the app's simulator, for a made-up person born in New York in 1998. On the N810 they look the same.*

**[Download the latest release](https://github.com/juk740-glitch/pocket-astro/releases/latest)**: what's in it, what's known to be broken, and how to install it.

## What it does

### First start: tell it when and where you were born

The setup screens are a starry night. The rest of the app is a printed chart.

| | | |
|---|---|---|
| ![An ASCII galaxy turning while the app loads](docs/img/setup-galaxy.png) | ![A zodiac ring with the planets in place, turned like a dial to choose a birth year](docs/img/setup-date-dial.png) | ![A turning globe with a pin on New York](docs/img/setup-globe.png) |
| A turning galaxy while it loads | Turn the ring to pick your birth year, month and day. The planets slide to where they were. | Type a latitude and longitude. The globe turns and drops a pin. |

The steps, in order:
1. **Your name.** Type it on the N810's keyboard.
2. **Birth date.** Drag a finger around the ring, or use the arrow keys. Each click of the dial is 15°. Clockwise goes back in time.
3. **Birth time.** Hour, then minute, in 5-minute steps. **I DON'T KNOW** uses noon.
4. **Birthplace.** Type it as `40.71 N 74.01 W` or `40.71, -74.01`.
5. **Time zone.** The app guesses one from the longitude. Turn one click later if clocks were on summer time.
6. **Check.** Look over the answers, then **OPEN MY CHART**.

Enter moves to the next step on every screen. The answers are saved in `~/.pocket-astro/me.txt` on the N810 and nowhere else.

### Every day after that

| | |
|---|---|
| ![Today's Sky: each planet's sign and degree, retrogrades marked RX, and the Moon's phase](docs/img/todays-sky.png) | ![This Month: dated sky events read against the birth chart, with reflective prompts](docs/img/this-month.png) |
| **Today's Sky:** each planet's sign and degree, the Moon's phase, retrogrades, and Previous and Next to step through the days | **This Month:** the month's biggest sky events, read against your chart |

- **Home:** today's sky wheel, the next full moon, which planets are retrograde, and the menu.
- **Birth Chart:** your wheel, which you turn like a dial. Whatever sits under the pointer gets a reading for its sign and house. The closest aspects are listed beside it.
  - **EDIT** asks the setup questions again with your answers filled in.
  - **RESET**, tapped twice, erases them and starts over.
- **This Month:** this month and next. New and full moons, planets turning retrograde or direct, and planets lining up with your chart, each with a question to think about.
- **Journal:** short reflections, saved on the device, with a prompt that names where the Moon is today.

**To leave:**
- tap **EXIT** on Home, then **SURE?**
- or hold the middle of the Home wheel for 3 seconds
- or press Esc three times quickly

If anything goes wrong, the app closes itself instead of trapping you, and writes the reason to `~/.pocket-astro/error.txt`.

## How a 400 MHz handheld works out a chart

Astrology software usually leans on a big ephemeris library. The N810 can't run one, so the work is split in two:

1. **Once, on a server:** [Swiss Ephemeris](https://www.astro.com/swisseph/) writes down where the 10 planets were at noon (UTC) on every day from 1950 to 2027. That's a 556 KB table of 2-byte numbers.
2. **On the N810, at setup:** the app reads the 4 noons around your birth from that table and draws a smooth curve through them to place each planet at your exact minute. Then it works out sidereal time, the Ascendant and Midheaven, and the 12 Placidus houses.

That's a few hundred lines of plain Python 2.5 in [`device/python/sky_math.py`](device/python/sky_math.py).

Compared against Swiss Ephemeris on 3,000 made-up birth charts:
- planets land within 0.006°
- 99.96% of signs match
- 99.78% of house placements match

The mismatches are planets sitting right on a sign or house edge. While you turn the date dial, the planets move with it.

## The look

Astrology charts used to come off dot-matrix printers: black ink, a typewriter face, a wheel ruled by hand. Pocket Astrologer copies that look, and it reads clearly on the N810's small screen. Setup flips the ink to light on a night sky.

The N810's fonts have only three astrology symbols (☉ ♂ ♀), so every letter and symbol is a small picture drawn on the server. Text is "printed" one letter at a time from a strip of typewriter characters. PyGTK on the N810 can only turn pictures in quarter turns, so the server also draws the setup ring at 24 angles and the globe at 252 views.

## The words invite reflection

Readings say "you may notice…", never "you will…". A chart here is a prompt for thinking about yourself, not a forecast. This Month and the Journal ask what you're noticing, not what the stars have decided.

Tropical zodiac, Placidus houses.

## Install it on an N810

You need:
- an N810 with **Python 2.5 and PyGTK** (from the Maemo Diablo extras repository)
- **OpenSSH**, to copy files over
- a Mac or PC on the same Wi-Fi. A phone hotspot works well, because campus networks often keep devices apart.

The [release notes](docs/releases/v1.0.0.md) walk through it step by step. In short:

```bash
N810=192.168.1.50        # the N810's address: run /sbin/ifconfig wlan0 on it to find it
scp -O -o HostKeyAlgorithms=+ssh-rsa -o KexAlgorithms=+diffie-hellman-group14-sha1 pocket-astro-v1.0.0-n810.tar root@$N810:/home/user/MyDocs/
```

```bash
ssh -o HostKeyAlgorithms=+ssh-rsa -o KexAlgorithms=+diffie-hellman-group14-sha1 root@$N810 "cd /home/user/MyDocs && tar -xf pocket-astro-v1.0.0-n810.tar"
```

Then, in the N810's X Terminal:

```bash
python2.5 /home/user/MyDocs/pa/python/pocket_astro.py
```

The N810's SSH dates from 2007, which is why `scp` needs `-O` and both commands need the two `-o` options.

## Build it from source

The server side runs on Ubuntu 24.04 (arm64 or x86). Install once:

```bash
sudo apt install build-essential python3.12-dev python3.12-venv fonts-dejavu-core
cd server
python3 -m venv .venv && .venv/bin/python3 -m pip install -r requirements.txt
```

Build everything the app needs (each script writes into `device/`):

```bash
.venv/bin/python3 build_device_data.py   # Today's Sky: daily positions, 8 weeks from today
.venv/bin/python3 build_events.py        # full moons and retrograde dates
.venv/bin/python3 make_retro.py          # the printed-chart pictures and typewriter type
.venv/bin/python3 build_preview.py       # the 1950-2027 sky table and This Month's text
.venv/bin/python3 build_night.py         # the night-sky setup pictures (after make_retro)
```

Then copy `device/python`, `device/data` and `device/img/retro` + `device/img/night` to `/home/user/MyDocs/pa/` on the N810.

Today's Sky only covers 8 weeks at a time, so run `build_device_data.py` again and recopy `data/positions-data.js` to keep it current.

## How it is put together

| File | What it does |
|---|---|
| [`device/python/pocket_astro.py`](device/python/pocket_astro.py) | The app: Home, Today's Sky, Birth Chart dial, This Month, Journal, and the ways out |
| [`device/python/setup_flow.py`](device/python/setup_flow.py) | The first-start screens: galaxy, dials, globe, check |
| [`device/python/sky_math.py`](device/python/sky_math.py) | The chart maths on the N810: planets, houses, aspects, This Month |
| [`server/build_preview.py`](server/build_preview.py) | Writes the 1950–2027 sky table and This Month's sky events |
| [`server/build_night.py`](server/build_night.py) | Draws the night-sky pictures: ring, galaxy, globe |
| [`server/build_device_data.py`](server/build_device_data.py) | Writes Today's Sky: daily positions and moon phases |
| [`server/build_events.py`](server/build_events.py) | Writes upcoming full moons and retrograde dates |
| [`server/make_retro.py`](server/make_retro.py) | Draws the black-ink pictures and the typewriter type |
| [`server/positions.py`](server/positions.py) | Where each planet is at a moment, using Swiss Ephemeris |
| [`data/reference.json`](data/reference.json) | Readings for signs, planets, houses and aspects |
| [`data/month-text.json`](data/month-text.json) | Sentence pieces for This Month |
| [`data/ne_110m_land.geojson`](data/ne_110m_land.geojson) | Coastlines for the globe ([Natural Earth](https://www.naturalearthdata.com/), public domain) |

Python 2.5 means no `with`, no `except X as e`, no `print()`, no `str.format` and no JSON reader. The device code keeps to that, and it also runs under Python 3, so it can be tested on the server with a stand-in for GTK.

### The earlier browser version

The first demo ran as offline HTML pages in the N810's built-in browser, a pre-release Gecko from 2008. Those pages are still in [`device/`](device/) (`index.html`, `today.html`, `chart.html`, `month.html`, `journal.html`). They show a chart built on the server from a private details file, so they need [`server/build_chart.py`](server/build_chart.py). What the browser can and can't do is in [`docs/device-test-results.md`](docs/device-test-results.md).

## Status

- [x] Test what the N810 can do
- [x] Planet positions and charts on a server
- [x] Today's Sky, Birth Chart and Journal in the browser
- [x] The printed-chart redesign
- [x] Demo on the N810 (December 2026)
- [x] This Month
- [x] A full-screen Python app with hidden ways back to the Nokia desktop
- [x] Enter birth details on the device, and work out the chart there
- [ ] Start into the app when the N810 turns on (needs a tested way back first)
- [ ] Today's Sky worked out on the device too, so it never runs out
- [ ] Sky data past 2027
- [ ] A guide explaining houses and aspects

What's known to be broken or limited is listed in the [release notes](docs/releases/v1.0.0.md#known-broken-or-limited).

## Privacy

A chart can reveal someone's birthday, birth time and birthplace. On the N810, those stay in `~/.pocket-astro/me.txt`, and the app never connects to anything. In this repo, real birth details stay in `data/private/` and never get committed. Every example, test and picture uses made-up people.

## Built with AI

Pocket Astrologer was built with **Claude Opus 5.5** (Anthropic), working as Claude Code under the rules in [`CLAUDE.md`](CLAUDE.md).
- **The student** made every decision and did all the testing on the real N810.
- **Claude** wrote most of the code and documentation, and the simulator used to test it.

Every commit Claude helped write says so in a `Co-Authored-By: Claude Opus 5.5` line. The ones without that line are hand edits and GitHub merges.

[`docs/ai-log.md`](docs/ai-log.md) lists each milestone: what was decided, by whom, and in which commits.

## License

The code is under the **[GNU Affero General Public License v3.0](LICENSE)**. That was chosen on purpose: the sky tables are built with [Swiss Ephemeris](https://www.astro.com/swisseph/), through pyswisseph, which is offered under the AGPL or a paid license. Anyone can use, change and share Pocket Astrologer, and anyone who builds on it must share their changes the same way. The globe's coastlines are from Natural Earth (public domain).

## Contributing

Issues and pull requests are welcome. Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md) (Contributor Covenant 2.1). Use made-up birth details in anything you share.

## More

[Release notes](docs/releases/v1.0.0.md) · [AI milestone log](docs/ai-log.md) · [`docs/device-test-results.md`](docs/device-test-results.md): what the N810 can do · [`AGENTS.md`](AGENTS.md): rules for AI assistants working on the project

---

Made by **juk740-glitch** for PSAM 5600, Parsons School of Design, Fall 2026.
Built with help from **Claude Opus 5.5** (Anthropic), credited in each commit it helped write.
