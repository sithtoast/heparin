"""Makes a font of the guide channel's letters in `src/letters.blood`, for the Amiga look over the picture: `letters.ttf` here, and
the same for the app. `pack.py` runs this. A dot is a sixteenth of the font's size, so sizes that are a multiple of 16 are sharp."""
import os, re, struct
here = os.path.dirname(os.path.abspath(__file__))
DOT, CELL, BASE, ROWS = 100, 8, 10, 12  # A row is two dots high. Letters stand on the tenth.

def drawn():
    """Each letter's rows, as `letters.blood` puts them together: three for marks, seven for a capital, two for tails."""
    text = open(os.path.join(here, "..", "src", "letters.blood"), encoding="utf-8").read()
    shapes, thick = (re.search(rf'const {n}: str = r##"(.*?)"##', text, re.S)[1] for n in ("SHAPES", "THICK"))
    marked, marks = (re.search(rf'const {n}: str = "((?:[^"\\]|\\.)*)"', text)[1].replace('\\"', '"').replace("\\n", "\n") for n in ("MARKED", "MARKS"))
    def read(parts, thick):
        out = [0, 0, 0]
        for p in parts:
            wide = len(p) + (not thick); bits = int(p.replace("#", "1").replace(".", "0"), 2)
            if not thick: bits = bits << 1 | bits
            out.append(bits << (CELL - wide - (CELL - wide) // 2))
        return out + [0] * (ROWS - len(out))
    all = {}
    for t, th in ((shapes, False), (thick, True)):
        for l in t.split("\n"): c, *rows = l.split(" "); all[c] = read(rows, th)
    over = {l.split(" ")[0]: read(l.split(" ")[1:], False)[3:5] for l in marks.split("\n")}
    for new, of, mark in marked.split(" "):
        rows = list(all[of]); top = 10 if mark == "," else 2 if of >= "a" and of not in "bdklt" else 0
        for r in (0, 1): rows[top + r] |= over[mark][r]
        all[new] = rows
    all[" "] = [0] * ROWS
    for new, of in ("\u2019'", "\u2018'", "\u201a,", '\u201c"', '\u201d"', '\u201e"', "\u2013-", "\u2014-", "\u2010-", "\u2011-", "\u2212-", "\u2022\xb7", "\xa0 "): all[new] = all[of]
    all["\u2026"] = [0] * 9 + [0b10010010] + [0] * 2
    return all

def outline(rows):
    """Boxes for the dots, as a glyph: how many contours, and what the format has for them."""
    boxes, open_ = [], {}
    for r in range(ROWS + 1):
        runs = set()
        if r < ROWS:
            x = 0
            while x < CELL:
                if rows[r] >> (CELL - 1 - x) & 1:
                    a = x
                    while x < CELL and rows[r] >> (CELL - 1 - x) & 1: x += 1
                    runs.add((a, x))
                else: x += 1
        for k in [k for k in open_ if k not in runs]: boxes.append((k[0], open_.pop(k), k[1], r))
        for k in runs: open_.setdefault(k, r)
    if not boxes: return b"", 0, (0, 0, 0, 0)
    points = []
    for a, t, b, u in sorted(boxes):
        l, r, top, low = a * DOT, b * DOT, (BASE - t) * 2 * DOT, (BASE - u) * 2 * DOT
        points += [(l, low), (l, top), (r, top), (r, low)]
    xs, ys = [p[0] for p in points], [p[1] for p in points]; box = (min(xs), min(ys), max(xs), max(ys))
    d = struct.pack(">h4h", len(boxes), *box) + b"".join(struct.pack(">H", i * 4 + 3) for i in range(len(boxes))) + b"\0\0" + b"\1" * len(points)
    for v in (xs, ys): d += b"".join(struct.pack(">h", b - a) for a, b in zip([0] + v, v))
    return d + b"\0" * (-len(d) % 4), len(boxes), box

def font():
    all = drawn(); signs = sorted(all); other = [0, 0, 0] + [0b11111100, 0b11001100, 0b11001100, 0b11001100, 0b11001100, 0b11001100, 0b11111100, 0, 0]
    shapes = [outline(r) for r in [other] + [all[c] for c in signs]]
    glyf, loca = b"", [0]
    for d, _, _ in shapes: glyf += d; loca.append(len(glyf))
    n, em, up, down = len(shapes), 16 * DOT, 1600, 400
    box = (min(s[2][0] for s in shapes), min(s[2][1] for s in shapes), max(s[2][2] for s in shapes), max(s[2][3] for s in shapes))
    ends = [(ord(c), i + 1) for i, c in enumerate(signs)] + [(0xffff, 0)]; k = len(ends); p = 1 << (k.bit_length() - 1)
    seg = b"".join(struct.pack(f">{k}H", *v) + (b"\0\0" if i == 0 else b"") for i, v in enumerate(([c for c, _ in ends], [c for c, _ in ends], [(g - c) & 0xffff for c, g in ends], [0] * k)))
    sub = struct.pack(">7H", 4, 14 + len(seg), 0, k * 2, p * 2, p.bit_length() - 1, (k - p) * 2) + seg
    names = {1: "Heparin Letters", 2: "Regular", 3: "Heparin Letters 1", 4: "Heparin Letters", 5: "Version 1.0", 6: "HeparinLetters"}; text, rows = b"", b""
    for i, v in names.items(): v = v.encode("utf-16-be"); rows += struct.pack(">6H", 3, 1, 0x409, i, len(v), len(text)); text += v
    wide = CELL * DOT
    tables = {
        "OS/2": struct.pack(">HhHHH", 4, wide, 400, 5, 0) + struct.pack(">11h", 1000, 1000, 0, 200, 1000, 1000, 0, 700, 100, 500, 0) + bytes([2, 0, 5, 9, 0, 0, 0, 0, 0, 0]) + struct.pack(">4I", 7, 0, 0, 0) + b"HEPA" + struct.pack(">3H", 0x40, 32, ord(signs[-1])) + struct.pack(">3h2H", up, -down, 0, 2000, 400) + struct.pack(">2I", 1, 0) + struct.pack(">2h3H", 1000, 1400, 0, 32, 0),
        "cmap": struct.pack(">HHHHI", 0, 1, 3, 1, 12) + sub, "glyf": glyf,
        "head": struct.pack(">IIIIHHqqhhhhHHhhh", 0x10000, 0x10000, 0, 0x5f0f3cf5, 3, em, 0, 0, *box, 0, 16, 2, 1, 0),
        "hhea": struct.pack(">IhhhHhhhhhhhhhhhH", 0x10000, up, -down, 0, wide, 0, 0, box[2], 1, 0, 0, 0, 0, 0, 0, 0, n),
        "hmtx": b"".join(struct.pack(">Hh", wide, s[2][0]) for s in shapes), "loca": struct.pack(f">{n + 1}I", *loca),
        "maxp": struct.pack(">I14H", 0x10000, n, max(s[1] for s in shapes) * 4, max(s[1] for s in shapes), 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0),
        "name": struct.pack(">3H", 0, len(names), 6 + len(rows)) + rows + text, "post": struct.pack(">IIhhIIIII", 0x30000, 0, -200, 100, 1, 0, 0, 0, 0)}
    def total(d): d += b"\0" * (-len(d) % 4); return sum(struct.unpack(f">{len(d) // 4}I", d)) & 0xffffffff
    m = len(tables); p = 1 << (m.bit_length() - 1); head, body, at = struct.pack(">I4H", 0x10000, m, p * 16, p.bit_length() - 1, (m - p) * 16), b"", 12 + 16 * m
    for name, d in tables.items():
        if name == "head": where = at + len(body) + 8
        head += struct.pack(">4s3I", name.encode(), total(d), at + len(body), len(d)); body += d + b"\0" * (-len(d) % 4)
    out = bytearray(head + body); struct.pack_into(">I", out, where, (0xb1b0afba - total(bytes(out))) & 0xffffffff)
    return bytes(out)

def make():
    d = font()
    for place in (os.path.join(here, "letters.ttf"), os.path.join(here, "..", "apple", "Heparin", "letters.ttf")): open(place, "wb").write(d)
    return d
if __name__ == "__main__": print(len(make()), "bytes")
