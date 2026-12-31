"""Draws the README's pictures as SVG: draw.py FOLDER. They're dark on purpose, so they look the same on GitHub's light and dark pages.
The letters of the name are drawn here. All other text is in whatever typewriter font the reader has, stretched to the same width."""
import math, random, sys
BACK, PANEL, RED, WHITE, GREY, DIM = "#0a0a0a", "#141311", "#d13a45", "#f2f2f2", "#9a9a9a", "#5e5e5e"
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono','Liberation Mono',monospace"
esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;")
def rough(points, step=5, by=0.7, rng=random):
    """A shape whose edges look cut by hand."""
    out = []
    for (x, y), (u, v) in zip(points, points[1:] + points[:1]):
        n = max(1, round(math.hypot(u - x, v - y) / step))
        for i in range(n): out.append((x + (u - x) * i / n + rng.uniform(-by, by), y + (v - y) * i / n + rng.uniform(-by, by)))
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in out) + "Z"
# Each letter is an outline and its holes, on a field 20 high.
LETTERS = {
    "H": (11, [[(0, 0), (4, 0), (4, 7.8), (7, 7.8), (7, 0), (11, 0), (11, 20), (7, 20), (7, 11.6), (4, 11.6), (4, 20), (0, 20)]]),
    "E": (9, [[(0, 0), (9, 0), (9, 3.6), (4, 3.6), (4, 8), (8.2, 8), (8.2, 11.4), (4, 11.4), (4, 16.4), (9, 16.4), (9, 20), (0, 20)]]),
    "P": (10.6, [[(0, 0), (8.6, 0), (10.6, 2), (10.6, 10), (8.6, 12), (4, 12), (4, 20), (0, 20)], [(4, 3.4), (4, 8.7), (6.7, 8.7), (6.7, 3.4)]]),
    "A": (11.4, [[(2.6, 0), (8.8, 0), (11.4, 20), (7.5, 20), (7.1, 15.8), (4.3, 15.8), (3.9, 20), (0, 20)], [(5.3, 4.2), (4.6, 12.4), (6.8, 12.4), (6.1, 4.2)]]),
    "R": (10.8, [[(0, 0), (8.6, 0), (10.6, 2), (10.6, 9), (9.2, 10.6), (10.8, 20), (6.9, 20), (5.6, 12), (4, 12), (4, 20), (0, 20)], [(4, 3.4), (4, 8.7), (6.7, 8.7), (6.7, 3.4)]]),
    "I": (4, [[(0, 0), (4, 0), (4, 20), (0, 20)]]),
    "N": (11.4, [[(0, 0), (4, 0), (7.6, 9.6), (7.6, 0), (11.4, 0), (11.4, 20), (7.6, 20), (3.8, 10.2), (3.8, 20), (0, 20)]]),
}
def name(word, x, y, high, rng):
    k, d = high / 20, ""
    for c in word:
        wide, parts = LETTERS[c]
        for part in parts: d += rough([(x + a * k, y + b * k) for a, b in part], 6, 0.75, rng)
        x += (wide + 1.5) * k
    return f'<path fill-rule="evenodd" fill="{RED}" d="{d}"/>', x
def drop(x, y, high):
    # Heparin's own sign: a drop with a play button in it.
    k = high / 717
    return (f'<g transform="translate({x - 256 * k:.2f} {y - 133 * k:.2f}) scale({k:.4f})"><path fill="{RED}" d="M512 133C592 300 768 430 768 594A256 256 0 0 1 256 594C256 430 432 300 512 133Z"/>'
            f'<path fill="{BACK}" stroke="{BACK}" stroke-width="40" stroke-linejoin="round" d="M430 460V727L656 594Z"/></g>')
def line(x, y, size, parts, rng):
    """Text in pieces of (kind, text): `w`hite, `g`rey, `d`im, `r`ed, or `m`arked, on a red strip."""
    cell, out = size * 0.6, ""
    for kind, t in parts:
        wide = len(t) * cell
        if kind == "m":
            t = t.upper(); out += f'<path fill="{RED}" d="{rough([(x + cell * 0.1, y - size * 0.92), (x + wide + cell * 0.9, y - size * 0.92), (x + wide + cell * 0.9, y + size * 0.32), (x + cell * 0.1, y + size * 0.32)], 7, 1.1, rng)}"/>'
            x += cell * 0.5
        color = {"w": WHITE, "g": GREY, "d": DIM, "r": RED, "m": BACK}[kind]
        if t.strip(): out += f'<text xml:space="preserve" x="{x:.1f}" y="{y}" font-size="{size}" textLength="{wide:.1f}" lengthAdjust="spacingAndGlyphs" fill="{color}"{" font-weight=" + chr(34) + "700" + chr(34) if kind == "m" else ""}>{esc(t)}</text>'
        x += wide + (cell * 0.5 if kind == "m" else 0)
    return out
def page(w, h, says, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(says)}" font-family="{FONT}"><defs>'
            f'<radialGradient id="glow" cx="0.08" cy="0.05" r="0.7"><stop offset="0" stop-color="#3a0d12"/><stop offset="1" stop-color="{BACK}" stop-opacity="0"/></radialGradient>'
            f'<pattern id="empty" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="1.3" height="5" fill="#333"/></pattern>'
            f'<pattern id="full" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(-38)"><rect width="4" height="4" fill="{RED}"/><rect width="4" height="0.9" fill="#7d1c24"/></pattern></defs>'
            f'<rect width="{w}" height="{h}" rx="10" fill="{BACK}"/><rect width="{w}" height="{h}" rx="10" fill="url(#glow)"/>{body}</svg>\n')
def grain(x, y, w, h, shade, dot=2.5):
    """A picture in dots of one size: `shade` says how light each place is, 0 to 1, and in which color."""
    grid = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]; paths = {}
    for j in range(int(h / dot)):
        i = 0
        while i < int(w / dot):
            light, color = shade((i + 0.5) * dot / w, (j + 0.5) * dot / h); n = 1 if light > (grid[j % 4][i % 4] + 0.5) / 16 else 0
            if n:
                while i + n < int(w / dot):
                    l, c = shade((i + n + 0.5) * dot / w, (j + 0.5) * dot / h)
                    if c != color or l <= (grid[j % 4][(i + n) % 4] + 0.5) / 16: break
                    n += 1
                paths.setdefault(color, []).append(f"M{x + i * dot:g} {y + j * dot:g}h{n * dot:g}v{dot:g}h-{n * dot:g}z")
            i += max(1, n)
    return "".join(f'<path fill="{c}" d="{"".join(p)}"/>' for c, p in paths.items())
def set_top(u, v):
    """An old TV set that shows a drop, with rabbit ears."""
    a, b = u * 1.25, v; none = (0, WHITE)
    def box(l, t, r, m, c):
        dx, dy = max(l + c - a, 0, a - (r - c)), max(t + c - b, 0, b - (m - c)); return math.hypot(dx, dy) <= c
    for l, r in ((0.60, 0.30), (0.62, 0.98)):
        if 0.02 < b < 0.25 and abs(a - (r + (l - r) * (b - 0.02) / 0.23)) < 0.011: return 0.95, WHITE
    if not box(0.04, 0.24, 1.21, 0.93, 0.07):
        return (0.7, WHITE) if 0.93 <= b < 0.99 and (0.18 < a < 0.25 or 1.0 < a < 1.07) else none
    if box(0.11, 0.31, 0.93, 0.86, 0.09):
        x, y = (a - 0.52) / 0.2, (b - 0.60) / 0.2; tall = (y + 1.05) / 1.05
        inside = math.hypot(x, y) < 0.72 if y > -0.1 else 0 < tall and abs(x) < 0.76 * tall ** 1.35
        play = -0.25 < x < 0.42 and abs(y - 0.02) < (0.42 - x) * 0.58
        if inside and not play: return 1.0, RED
        return max(0.03, 0.42 - 0.5 * math.hypot(a - 0.40, b - 0.45) + (0.10 if int(b * 60) % 2 else 0)), "#8a8a8a"
    if box(0.095, 0.29, 0.945, 0.88, 0.10): return 0.0, WHITE
    for t in (0.42, 0.57):
        if math.hypot(a - 1.075, b - t) < 0.05: return (0.0 if abs(a - 1.075) < 0.008 else 0.95), WHITE
    if 1.02 < a < 1.13 and 0.68 < b < 0.85: return (0.9 if int(b * 55) % 2 else 0.05), WHITE
    return 0.62 - 0.45 * (b - 0.24), WHITE
def hero():
    r = random.Random(7); word, end = name("HEPARIN", 104, 48, 72, r)
    b = drop(44, 45, 78) + word; y = 176
    for parts in ([("w", "a"), ("m", "stupidly fast"), ("w", "replacement for")], [("m", "ErsatzTV"), ("w", ","), ("m", "Threadfin"), ("w", "and"), ("m", "Channels DVR"), ("w", ".")],
                  [("w", "one program, made so that TV doesn't freeze.")]):
        spaced = []
        for i, (k, t) in enumerate(parts): spaced += ([] if i == 0 or t in ",." else [("w", " " if k != "m" and parts[i - 1][0] != "m" else " ")]) + [(k, t)]
        b += line(44, y, 20, spaced, r); y += 33
    b += line(44, y + 14, 16, [("r", "written in Blood. no FFmpeg needed."), ("g", " live TV, a DVR, and channels of your own.")], r) + grain(620, 40, 220, 176, set_top, 2)
    return page(880, 314, "Heparin: a stupidly fast replacement for ErsatzTV, Threadfin and Channels DVR, written in Blood", b)
def numbers():
    r = random.Random(3); b = ""
    tiles = [("12 ms", "to flip to a channel,", "if your provider", "sends it that fast"), ("0.2 s", "to start with a list", "of 20,000 channels", ""), ("10 %", "of one core for ten", "HD channels at once,", "passed on and kept"), ("7 MB", "is all of it. it needs", "11 MB of memory", "until someone watches")]
    for i, (big, *small) in enumerate(tiles):
        x = 36 + i * 208
        b += line(x, 72, 30, [("m", big)], r).replace(big.upper(), big)
        for k, t in enumerate(small): b += line(x + 3, 112 + k * 21, 14, [("g", t)], r) if t else ""
    return page(880, 184, "12 ms to flip to a channel if your provider sends it that fast, 0.2 s to start with a list of 20,000 channels, 10 % of one core for ten HD channels at once, 7 MB for all of it, and 11 MB of memory until someone watches", b)
if __name__ == "__main__":
    to = sys.argv[1] + "/"
    open(to + "heparin.svg", "w").write(hero()); open(to + "numbers.svg", "w").write(numbers())
