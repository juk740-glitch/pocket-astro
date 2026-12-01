"""Draw a birth chart wheel in the printed-chart style.

Used by build_chart.py. Returns the image and where each symbol landed, so
the page knows where taps count. The middle shows the name only, never the
birth date, time or place.
"""

from make_retro import canvas, point, symbol, type_text, INK
from make_symbols import PLANET_SYMBOLS, SIGN_SYMBOLS
from positions import SIGNS

SIZE, C, OUTER, INNER = 396, 198, 160, 50


def centred(draw, x, y, text, size, pitch):
    type_text(draw, round(x - len(text) * pitch / 2), round(y), text, size, pitch)


def spread(wanted, gap, low, high):
    """Space sorted positions at least gap apart, staying between low and high."""
    if not wanted:
        return []
    gap = min(gap, (high - low) / max(len(wanted) - 1, 1))
    out = []
    for value in wanted:
        out.append(max(value, out[-1] + gap if out else low))
    limit = high
    for i in range(len(out) - 1, -1, -1):
        out[i] = min(out[i], limit)
        limit = out[i] - gap
    return out


def draw_wheel(name, placements, cusps):
    """placements need name, longitude, house and rx. Returns (image, spots)."""
    image, draw = canvas(SIZE, SIZE)
    for i in range(12):
        angle = 180 + 30 * i
        draw.line([point(C, C, INNER, angle), point(C, C, OUTER, angle)],
                  fill=INK, width=3 if i % 3 == 0 else 1)
    for radius, width in ((OUTER, 4), (INNER, 3)):
        draw.ellipse((C - radius, C - radius, C + radius, C + radius), outline=INK, width=width)

    for i, cusp in enumerate(cusps):
        angle = 180 + 30 * i
        x, y = point(C, C, OUTER + 20, angle)
        degree, minute = f"{int(cusp % 30):02d}", f"{int(cusp % 1 * 60):02d}"
        char = SIGN_SYMBOLS[SIGNS[int(cusp // 30)]]
        if i in (3, 9):      # top and bottom: printed across
            for dx, text in ((-20, degree), (20, minute)):
                centred(draw, x + dx, y, text, 12, 10)
        else:
            for dy, text in ((-15, degree), (15, minute)):
                centred(draw, x, y + dy, text, 12, 10)
        symbol(draw, x, y, char, 17)
        centred(draw, *point(C, C, INNER + 9, angle + 15), str(i + 1), 11, 8)

    spots = {"Rising": (14, C)}
    for house in range(1, 13):
        start = cusps[house - 1]
        width = (cusps[house % 12] - start) % 360

        def across(p):       # 0-30: how far through the house's slice
            return 30 * ((p["longitude"] - start) % 360) / width

        inside = sorted((p for p in placements if p["house"] == house and p["name"] != "Rising"),
                        key=across)
        crowded = len(inside) > 3
        angles = spread([across(p) for p in inside], 10, 5, 25)
        for i, (p, offset) in enumerate(zip(inside, angles)):
            angle = 180 + 30 * (house - 1) + offset
            # In a crowded house, alternate two rings of bare symbols.
            radius = (144, 118, 92)[i % 3] if crowded else 143
            x, y = point(C, C, radius, angle)
            symbol(draw, x, y, PLANET_SYMBOLS[p["name"]], 22)
            spots[p["name"]] = (round(x), round(y))
            if crowded:
                continue
            centred(draw, *point(C, C, 120, angle), f"{int(p['longitude'] % 30):02d}", 12, 9)
            symbol(draw, *point(C, C, 98, angle), SIGN_SYMBOLS[SIGNS[int(p["longitude"] // 30)]], 16)
            if p["rx"]:
                centred(draw, *point(C, C, 80, angle), "R", 11, 9)

    lines = [name.upper()[:9], "TROPICAL", "PLACIDUS"]
    for i, text in enumerate(lines):
        centred(draw, C, C - 18 + 18 * i, text, 12, 9)
    return image, spots
