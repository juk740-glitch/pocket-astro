# How AI was used: milestone log

Pocket Astrologer was built with **Claude Opus 5.5** (Anthropic) running as Claude Code in a terminal on the project's cloud server. This page records the key milestones and decisions: what the AI did, and what the human (juk740-glitch) did and decided.

## Who did what

- **The student** chose the project and every direction it took:
  - the routes: browser first, then the Python app, then working out charts on the device
  - which mockups to build
  - approving each plan, commit and push
  - all the testing on the real N810: copying files over, running it, and reporting what broke
- **Claude** wrote most of the code and documentation under those decisions. It also built a simulator, so the N810 app could be tested on the server, and checked the device's astronomy against Swiss Ephemeris.
- **The rules Claude worked under** are in [`CLAUDE.md`](../CLAUDE.md) and [`AGENTS.md`](../AGENTS.md):
  - ask before commits, installs and anything touching the N810
  - never commit real birth data
  - name the model in every commit

Every commit Claude helped write ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. The commits without that line are the student's own edits made on GitHub (7 October) and GitHub's merge commits. You can list them with:

```bash
git log --format='%h %ad %s%n    %(trailers:key=Co-Authored-By,valueonly)' --date=short
```

The full session transcripts aren't published, because they contain a real person's birth details, which this project keeps private (see [Privacy](../README.md#privacy)). This log is the summary instead.

## Milestones

| Date | Milestone | Decided by the student | Commits |
|---|---|---|---|
| 2026-10-07 | Repo set up with rules for AI assistants | Project idea; folders; what the AI may do without asking | `e6536bd`, `dacaa7e`, PR #1 |
| 2026-10-21 | First birth-chart calculator, using Swiss Ephemeris | **AGPL-3.0 license**, because Swiss Ephemeris is offered under AGPL or a paid license | `90a91d7`, `6a93ed3`, `3aa8dd9` |
| 2026-11-18 | Tested what the N810's browser can do, and printed planet positions on the server | **Offline HTML pages in the N810's browser.** The device had no Python then. | `46f906f`, `2a9326d`, `1cca42d`, PR #4 |
| 2026-12-01 | Home, Today's Sky, Birth Chart and Journal as offline pages, then restyled as a 1980s printed chart | The printed-chart look | `0cf7a2e` – `ae46cf4` |
| 2026-12-01 | Python 2.5 with GTK got working on the N810 | Install it; plan a full-screen app *after* the demo, with a tested way back to the desktop first | `3d7baca` |
| 2026-12-02 | README overview for the demo | | `f784ecb` |
| 2026-12-09 | This Month: the month's sky events read against your chart, as questions rather than predictions | Reflective wording, not fortune-telling | `a934ec6` |
| 2026-12-09 | Full-screen Python app with hidden exits, and a turning chart dial | Tested both hidden exits on the N810 before anything else | `2190461`, `b33176f` |
| 2026-12-09 | First-start setup: galaxy, date and time dials, globe with pin, time zone. The chart is worked out **on the N810.** | Approved the mockups. **Turned down** a version that asked the server for the chart, which needed a cloud port opened. | `5cee2c1` |
| 2026-12-16 | RESET and EDIT on the Birth Chart screen | Asked for a way to start over | `d1c8bd4` |
| 2026-12-16 | **Fixed:** pressing Enter during setup closed the app | **Found the bug on the N810.** Claude reproduced it in the simulator, fixed it and added a test that fails without the fix. | `41d4768` |
| 2026-12-16 | README rewrite, LICENSE, code of conduct, this log, and release v1.0.0 | What to release, and installing `gh` to publish it | see the v1.0.0 release |

## How the AI's work was checked

- **Simulator:** the device code runs on the server with a stand-in for GTK. Test scripts tap, drag and type through every screen. As of v1.0.0 that's about 2,950 checks.
- **Deliberate breaks:** each test was run against a broken copy of the code, such as a dial turning the wrong way or a pin placed mirror-image, to prove it catches the mistake.
- **Astronomy:** the N810's chart maths was compared with Swiss Ephemeris on 3,000 made-up charts (see the [README](../README.md#how-a-400-mhz-handheld-works-out-a-chart)).
- **On the real N810:** done by the student, who found the problems the simulator missed. The Enter crash is one of them.
